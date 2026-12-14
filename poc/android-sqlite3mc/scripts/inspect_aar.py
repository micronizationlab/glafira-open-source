#!/usr/bin/env python3
"""Inspect the pinned SQLite3MC Android AAR and enforce its Android ABI contract."""
import argparse
import io
import json
import pathlib
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile

EXPECTED_ABIS = {"arm64-v8a", "armeabi-v7a", "x86", "x86_64"}
REQUIRED_CLASSES = {
    "org/sqlite/database/SQLException.class",
    "org/sqlite/database/sqlite/SQLiteOpenHelper.class",
    "org/sqlite/database/sqlite/SQLiteDatabase.class",
    "org/sqlite/database/sqlite/SQLiteException.class",
}
ANDROID_NS = "{http://schemas.android.com/apk/res/android}"
SIXTEEN_KB_ABIS = {"arm64-v8a", "x86_64"}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--aar", required=True, type=pathlib.Path)
    parser.add_argument("--llvm-readelf", required=True)
    parser.add_argument("--project-min-sdk", type=int, default=26)
    args = parser.parse_args()

    with zipfile.ZipFile(args.aar) as aar:
        names = set(aar.namelist())
        if "AndroidManifest.xml" not in names or "classes.jar" not in names:
            raise SystemExit("AAR must contain AndroidManifest.xml and classes.jar")

        manifest = ET.fromstring(aar.read("AndroidManifest.xml"))
        package_name = manifest.attrib.get("package")
        uses_sdk = manifest.find("uses-sdk")
        aar_min_sdk = int(uses_sdk.attrib.get(ANDROID_NS + "minSdkVersion", "1")) if uses_sdk is not None else 1
        if package_name != "org.sqlite.database":
            raise SystemExit(f"Unexpected Android Bindings manifest package: {package_name}")
        if args.project_min_sdk < aar_min_sdk:
            raise SystemExit(f"Project minSdk {args.project_min_sdk} is below AAR minSdk {aar_min_sdk}")

        with zipfile.ZipFile(io.BytesIO(aar.read("classes.jar"))) as classes:
            missing = REQUIRED_CLASSES - set(classes.namelist())
        if missing:
            raise SystemExit("Missing Android Bindings classes: " + ", ".join(sorted(missing)))

        libraries = {}
        for name in names:
            match = re.fullmatch(r"jni/([^/]+)/libsqliteX\\.so", name)
            if match:
                libraries[match.group(1)] = aar.read(name)
        if set(libraries) != EXPECTED_ABIS:
            raise SystemExit(f"Unexpected native ABI set: {sorted(libraries)}")

        results = {}
        failures = []
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            for abi, content in sorted(libraries.items()):
                library = root / f"{abi}.so"
                library.write_bytes(content)
                output = subprocess.check_output([args.llvm_readelf, "-lW", str(library)], text=True)
                alignments = []
                for line in output.splitlines():
                    fields = line.split()
                    if fields and fields[0] == "LOAD":
                        alignments.append(int(fields[-1], 16))
                if not alignments:
                    failures.append(f"{abi}: no ELF LOAD segments found")
                    continue
                requires_16kb = abi in SIXTEEN_KB_ABIS
                aligned_16kb = min(alignments) >= 16384
                if requires_16kb and not aligned_16kb:
                    failures.append(f"{abi}: 64-bit ELF LOAD alignment below 16 KB: {alignments}")
                results[abi] = {
                    "load_alignment_bytes": alignments,
                    "requires_16kb_alignment_for_16kb_devices": requires_16kb,
                    "supports_16kb_alignment": aligned_16kb,
                }

    report = {
        "aar": str(args.aar),
        "manifest_package": package_name,
        "aar_min_sdk": aar_min_sdk,
        "poc_project_min_sdk": args.project_min_sdk,
        "required_classes": sorted(REQUIRED_CLASSES),
        "native_library": "libsqliteX.so",
        "abis": results,
        "16kb_policy": "arm64-v8a and x86_64 must have 16 KB ELF LOAD alignment; 32-bit ABIs are recorded for legacy 4 KB devices",
    }
    print(json.dumps(report, indent=2))
    if failures:
        raise SystemExit("; ".join(failures))

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Inspect the pinned SQLite3MC Android AAR and enforce its native ABI contract."""
import argparse
import json
import pathlib
import re
import subprocess
import tempfile
import zipfile

EXPECTED_ABIS = {"arm64-v8a", "armeabi-v7a", "x86", "x86_64"}
REQUIRED_CLASSES = {
    "org/sqlite/database/sqlite/SQLiteOpenHelper.class",
    "org/sqlite/database/sqlite/SQLiteDatabase.class",
}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--aar", required=True, type=pathlib.Path)
    parser.add_argument("--llvm-readelf", required=True)
    args = parser.parse_args()
    with zipfile.ZipFile(args.aar) as aar:
        names = set(aar.namelist())
        if "classes.jar" not in names:
            raise SystemExit("AAR has no classes.jar")
        import io
        with zipfile.ZipFile(io.BytesIO(aar.read("classes.jar"))) as classes:
            missing = REQUIRED_CLASSES - set(classes.namelist())
        if missing:
            raise SystemExit("Missing Android Bindings classes: " + ", ".join(sorted(missing)))
        libs = {}
        for name in names:
            match = re.fullmatch(r"jni/([^/]+)/libsqliteX\.so", name)
            if match:
                libs[match.group(1)] = aar.read(name)
        if set(libs) != EXPECTED_ABIS:
            raise SystemExit(f"Unexpected native ABI set: {sorted(libs)}")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            results = {}
            for abi, content in sorted(libs.items()):
                library = root / f"{abi}.so"
                library.write_bytes(content)
                output = subprocess.check_output([args.llvm_readelf, "-lW", str(library)], text=True)
                alignments = []
                for line in output.splitlines():
                    fields = line.split()
                    if fields and fields[0] == "LOAD":
                        alignments.append(int(fields[-1], 16))
                if not alignments or min(alignments) < 16384:
                    raise SystemExit(f"{abi}: ELF LOAD alignment below 16 KB: {alignments}")
                results[abi] = {"load_alignment_bytes": alignments}
    print(json.dumps({
        "aar": str(args.aar),
        "required_classes": sorted(REQUIRED_CLASSES),
        "native_library": "libsqliteX.so",
        "abis": results,
        "elf_load_alignment": "all LOAD segments >= 16384 bytes",
        "aar_min_sdk_metadata": "not inferred; exercised separately on API 35 emulator and project minSdk 26"
    }, indent=2))

if __name__ == "__main__":
    main()

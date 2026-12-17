#!/usr/bin/env python3
"""Acquire Tauri community plugin sources without executing downloaded code."""
import argparse, hashlib, json, re, subprocess
from pathlib import Path

def run(args, cwd=None):
    return subprocess.run(args, cwd=cwd, check=True, text=True, capture_output=True).stdout.strip()

def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024), b""): h.update(chunk)
    return h.hexdigest()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    m=json.loads(a.manifest.read_text(encoding="utf-8"))
    entries=m.get("entries",[])
    if m.get("entry_count")!=51 or len(entries)!=51: raise SystemExit("expected exactly 51 catalog entries")
    if len({e["entry_id"] for e in entries})!=51: raise SystemExit("duplicate entry_id")
    for e in entries:
        if not re.match(r"^https://[^\\s]+\\.git$",e["source_url"]) or e.get("runtime_adoption_approved") is not False:
            raise SystemExit("invalid source URL or runtime-adoption flag: "+e["entry_id"])
    out=a.output.resolve(); repos={}; (out/"archives").mkdir(parents=True,exist_ok=True); (out/"checkouts").mkdir(exist_ok=True)
    for e in entries:
        rid=e["repository_id"]
        if rid in repos: continue
        slug=re.sub(r"[^A-Za-z0-9._-]","_",rid); checkout=out/"checkouts"/slug
        run(["git","clone","--depth","1","--no-tags",e["source_url"],str(checkout)])
        sha=run(["git","rev-parse","HEAD"],checkout)
        branch=run(["git","branch","--show-current"],checkout) or "provider-default-detached"
        archive=out/"archives"/(slug+".tar.gz")
        run(["git","archive","--format=tar.gz","--output="+str(archive),"HEAD"],checkout)
        files=run(["git","ls-tree","-r","--name-only","HEAD"],checkout).splitlines()
        licenses=[x for x in files if Path(x).name.lower().startswith(("license","licence","copying","copyright"))]
        notices=[x for x in files if Path(x).name.lower().startswith(("notice","copying","copyright"))]
        manifests=[x for x in files if Path(x).name.lower() in {"cargo.toml","cargo.lock","package.json","package-lock.json","pnpm-lock.yaml","yarn.lock","pyproject.toml","requirements.txt","build.gradle","build.gradle.kts","settings.gradle","settings.gradle.kts","package.swift","go.mod","deno.json","deno.jsonc"}]
        repos[rid]={"repository_id":rid,"source_url":e["source_url"],"branch":branch,"commit_sha":sha,"archive":str(archive.relative_to(out)),"archive_sha256":digest(archive),"archive_bytes":archive.stat().st_size,"license_files":licenses,"notice_files":notices,"build_manifests":manifests,"license_status":"files_found" if licenses else "UNKNOWN"}
    rows_out=[]
    for e in entries:
        repo=repos[e["repository_id"]]; sub=e.get("source_subpath")
        files=run(["git","ls-tree","-r","--name-only","HEAD"],out/"checkouts"/re.sub(r"[^A-Za-z0-9._-]","_",e["repository_id"])).splitlines()
        ok=None if not sub else any(x==sub or x.startswith(sub.rstrip("/")+"/") for x in files)
        if sub and not ok: raise SystemExit("missing declared subpath: "+e["entry_id"]+" -> "+sub)
        rows_out.append({"entry_id":e["entry_id"],"plugin_name":e["plugin_name"],"repository_id":e["repository_id"],"source_subpath":sub,"subpath_verified":ok,"commit_sha":repo["commit_sha"],"archive_sha256":repo["archive_sha256"],"runtime_adoption_approved":False})
    inv={"schema_version":1,"catalog_source":m["source"],"snapshot_date":m["snapshot_date"],"plugin_entries":len(rows_out),"unique_repositories":len(repos),"entries":rows_out,"repositories":list(repos.values()),"execution_policy":{"source_only":True,"install_scripts":False,"builds":False,"containers":False,"binaries":False,"runtime_adoption_approved":False},"license_policy":"Missing license evidence is UNKNOWN; no license is inferred."}
    (out/"inventory.json").write_text(json.dumps(inv,indent=2,sort_keys=True)+"\\n",encoding="utf-8")
    (out/"manifest.json").write_text(json.dumps(m,indent=2,sort_keys=True)+"\\n",encoding="utf-8")
    print(f"PASS: {len(rows_out)} entries, {len(repos)} unique repositories; no downloaded code executed.")
if __name__=="__main__": main()

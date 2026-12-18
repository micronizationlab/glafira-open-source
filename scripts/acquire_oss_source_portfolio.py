#!/usr/bin/env python3
"""Download pinned, source-only GitHub OSS snapshots into an isolated artifact."""
import argparse, concurrent.futures, gzip, hashlib, json, os, re, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

UA="GLAFIRA-OSS-Source-Portfolio/1.0"
OWNER_RE=re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
SHA_RE=re.compile(r"^[0-9a-f]{40}$")

def get_json(url, token):
    req=urllib.request.Request(url,headers={"Accept":"application/vnd.github+json","Authorization":"Bearer "+token,"User-Agent":UA})
    with urllib.request.urlopen(req,timeout=45) as r: raw=r.read(2*1024*1024+1)
    if len(raw)>2*1024*1024: raise ValueError("GitHub API response too large")
    return json.loads(raw)

def acquire(item,out,token,per_cap):
    repo=item["repository"]
    if not OWNER_RE.fullmatch(repo): raise ValueError("invalid repository name")
    meta=get_json("https://api.github.com/repos/"+repo,token)
    branch=meta.get("default_branch")
    if not isinstance(branch,str) or not branch or branch.startswith("-"): raise ValueError("missing default branch")
    commit=get_json("https://api.github.com/repos/"+repo+"/commits/"+urllib.parse.quote(branch,safe=""),token)
    sha=commit.get("sha")
    if not isinstance(sha,str) or not SHA_RE.fullmatch(sha): raise ValueError("missing exact commit SHA")
    url=f"https://codeload.github.com/{repo}/tar.gz/{sha}"
    req=urllib.request.Request(url,headers={"User-Agent":UA})
    target=out/"sources"/(repo.replace("/","__")+"-"+sha[:12]+".tar.gz")
    target.parent.mkdir(parents=True,exist_ok=True)
    digest=hashlib.sha256(); size=0
    try:
        with urllib.request.urlopen(req,timeout=900) as response, target.open("wb") as f:
            while True:
                chunk=response.read(1024*1024)
                if not chunk: break
                size+=len(chunk)
                if size>per_cap: raise ValueError("archive exceeds per-source cap")
                digest.update(chunk); f.write(chunk)
        with gzip.open(target,"rb") as z:
            while z.read(1024*1024): pass
        return {"repository":repo,"category":item["category"],"default_branch":branch,"commit":sha,"archive":str(target.relative_to(out)),"bytes":size,"sha256":digest.hexdigest(),"license_spdx":meta.get("license",{}).get("spdx_id") if meta.get("license") else None,"license_status":"metadata_only_unreviewed","status":"downloaded"}
    except Exception:
        target.unlink(missing_ok=True)
        raise

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--catalog",required=True); p.add_argument("--output",required=True)
    p.add_argument("--workers",type=int,default=3); p.add_argument("--per-archive-bytes",type=int,default=536870912)
    p.add_argument("--total-bytes",type=int,default=8589934592)
    a=p.parse_args()
    token=os.environ.get("GITHUB_TOKEN")
    if not token: raise SystemExit("GITHUB_TOKEN is required for API rate limits")
    catalog=json.loads(Path(a.catalog).read_text(encoding="utf-8"))
    out=Path(a.output); out.mkdir(parents=True,exist_ok=True)
    items=catalog["sources"]; results=[]; used=0
    # Resolve/download in deterministic catalog order; stop when aggregate cap is reached.
    for item in items:
        try:
            row=acquire(item,out,token,a.per_archive_bytes)
            if used+row["bytes"]>a.total_bytes:
                (out/row["archive"]).unlink(missing_ok=True)
                row.update(status="skipped_total_cap",archive=None)
            else: used+=row["bytes"]
        except Exception as e:
            row={"repository":item["repository"],"category":item["category"],"status":"failed_or_oversize","error":str(e)[:500]}
        results.append(row)
    report={"schema_version":1,"source_count":len(items),"downloaded_count":sum(x["status"]=="downloaded" for x in results),"total_downloaded_bytes":used,"sources":results}
    (out/"inventory.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    not_downloaded=[{"repository":x["repository"],"status":x["status"],"error":x.get("error")} for x in results if x["status"]!="downloaded"]
    print(json.dumps({"source_count":report["source_count"],"downloaded_count":report["downloaded_count"],"total_downloaded_bytes":report["total_downloaded_bytes"],"not_downloaded":not_downloaded},sort_keys=True),flush=True)
if __name__=="__main__": main()

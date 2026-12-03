import json
import os

from common.report import ensure_dir, write_text


def main():
    path = ".ai/test-report/summary.json"
    summary = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as stream:
            summary = json.load(stream)
    lines = ["# AI Tester Report", ""]
    for key in ("unit", "lint", "contract", "security", "overall"):
        lines.append(f"- {key}: {summary.get(key, 'unknown')}")
    lines += ["", "Skipped checks are not passed. See workflow logs for command output."]
    ensure_dir(".ai/test-report")
    write_text(".ai/test-report/report.md", "\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()

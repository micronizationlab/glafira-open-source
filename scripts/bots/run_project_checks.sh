#!/usr/bin/env bash
set -uo pipefail

mkdir -p .ai/test-report
unit="skipped"
lint="skipped"
contract="skipped"
security="skipped"

if command -v pytest >/dev/null 2>&1; then
  pytest -q
  rc=$?
  if [ "$rc" -eq 0 ]; then unit="passed"; else unit="failed"; fi
else
  python -m unittest discover -s scripts/bots/tests -v
  rc=$?
  if [ "$rc" -eq 0 ]; then unit="passed"; else unit="failed"; fi
fi

if command -v ruff >/dev/null 2>&1; then
  ruff check scripts/bots
  rc=$?
  if [ "$rc" -eq 0 ]; then lint="passed"; else lint="failed"; fi
fi

# The current repository contract script is a placeholder. Do not treat it as
# a passing contract test until a real validator is configured.
if [ -f scripts/validate_contracts.py ] && ! grep -q "No contract validation configured" scripts/validate_contracts.py; then
  python scripts/validate_contracts.py
  rc=$?
  if [ "$rc" -eq 0 ]; then contract="passed"; else contract="failed"; fi
fi

if command -v bandit >/dev/null 2>&1; then
  bandit -r scripts/bots -q
  rc=$?
  if [ "$rc" -eq 0 ]; then security="passed"; else security="failed"; fi
fi

ran=false
failed=false
skipped=false
for status in "$unit" "$lint" "$contract" "$security"; do
  [ "$status" != "skipped" ] && ran=true
  [ "$status" = "failed" ] && failed=true
  [ "$status" = "skipped" ] && skipped=true
done

if [ "$failed" = true ]; then
  overall="failed"
elif [ "$ran" = false ]; then
  overall="skipped"
elif [ "$skipped" = true ]; then
  overall="partial"
else
  overall="passed"
fi

printf '{\n  "unit": "%s",\n  "lint": "%s",\n  "contract": "%s",\n  "security": "%s",\n  "overall": "%s"\n}\n' \
  "$unit" "$lint" "$contract" "$security" "$overall" > .ai/test-report/summary.json

[ "$failed" = false ]

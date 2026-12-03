import copy
import fnmatch
import os

import yaml

DEFAULT_POLICY = {
    "version": 1,
    "allowed_trigger_labels": ["ai-plan", "ai-worker"],
    "allowed_commands": ["/plan", "/worker", "/cancel", "/status"],
    "allowed_actor_associations": ["OWNER", "MEMBER", "COLLABORATOR"],
    "forbidden_actors": ["github-actions[bot]", "dependabot[bot]"],
    "budgets": {
        "max_timeout_minutes": 30,
        "max_retries": 2,
        "max_files_changed": 20,
        "max_patch_lines": 800,
    },
    "paths": {"forbidden": [], "high_risk": [], "low_risk_auto_merge": []},
    "review": {
        "require_human_for_high_risk": True,
        "require_human_for_contract_changes": True,
        "require_human_for_tokenomics_changes": True,
        "require_human_for_vpn_entitlement_changes": True,
        "require_human_for_security_changes": True,
    },
    "pr": {"draft_by_default": True, "branch_prefix": "ai/", "auto_merge_enabled": False},
}


def _deep_update(base, override):
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _deep_update(base[key], value)
        else:
            base[key] = value
    return base


def load_policy(path):
    policy = copy.deepcopy(DEFAULT_POLICY)
    if not path or not os.path.exists(path):
        return policy
    with open(path, encoding="utf-8") as stream:
        data = yaml.safe_load(stream) or {}
    if not isinstance(data, dict):
        raise ValueError("AI policy must be a YAML mapping")
    _deep_update(policy, data)
    return policy


def matches_pattern(path, pattern):
    path = path.replace(os.sep, "/")
    if path.startswith("./"):
        path = path[2:]
    pattern = pattern.replace(os.sep, "/")
    if pattern.startswith("**/"):
        # Match both repository-root files and files in nested directories.
        return fnmatch.fnmatchcase(path, pattern) or fnmatch.fnmatchcase(path, pattern[3:])
    if pattern.endswith("/**"):
        prefix = pattern[:-3].rstrip("/")
        return path == prefix or path.startswith(prefix + "/")
    return fnmatch.fnmatchcase(path, pattern)


def any_match(paths, patterns):
    return any(matches_pattern(path, pattern) for path in paths for pattern in (patterns or []))


def classify_risk(policy, paths):
    if not paths:
        return "low"
    rules = policy.get("paths", {})
    if any_match(paths, rules.get("forbidden", [])):
        return "forbidden"
    if any_match(paths, rules.get("high_risk", [])):
        return "high"
    low_patterns = rules.get("low_risk_auto_merge", [])
    if all(any(matches_pattern(path, pattern) for pattern in low_patterns) for path in paths):
        return "low"
    return "medium"


def validate_changed_files(policy, changed_files, patch_lines=0):
    risk = classify_risk(policy, changed_files)
    if risk == "forbidden":
        return False, "Forbidden path touched", risk
    budgets = policy.get("budgets", {})
    if len(changed_files) > int(budgets.get("max_files_changed", 20)):
        return False, "Too many files changed", risk
    if patch_lines > int(budgets.get("max_patch_lines", 800)):
        return False, "Patch line budget exceeded", risk
    return True, "ok", risk

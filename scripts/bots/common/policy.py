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
        "owner_approved_prs": [],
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
    if not path or not os.path.isfile(path):
        raise FileNotFoundError(f"Required policy file is missing: {path!r}")
    with open(path, encoding="utf-8") as stream:
        data = yaml.safe_load(stream)
    if not isinstance(data, dict):
        raise ValueError("AI policy must be a YAML mapping")
    required = {"version", "paths", "review", "budgets"}
    missing = sorted(required - data.keys())
    if missing:
        raise ValueError(f"AI policy is missing required sections: {', '.join(missing)}")
    policy = _deep_update(copy.deepcopy(DEFAULT_POLICY), data)
    if policy["version"] != 1:
        raise ValueError(f"Unsupported AI policy version: {policy['version']!r}")
    for section in ("forbidden", "high_risk", "low_risk_auto_merge"):
        patterns = policy["paths"].get(section)
        if not isinstance(patterns, list) or any(not isinstance(item, str) or not item for item in patterns):
            raise ValueError(f"paths.{section} must be a list of non-empty strings")
    for key in ("max_files_changed", "max_patch_lines"):
        value = policy["budgets"].get(key)
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise ValueError(f"budgets.{key} must be a non-negative integer")
    if not isinstance(policy["review"].get("require_human_for_high_risk"), bool):
        raise ValueError("review.require_human_for_high_risk must be a boolean")
    return policy


def matches_pattern(path, pattern):
    normalized_path = path.replace("\\\\", "/")
    if normalized_path.startswith("./"):
        normalized_path = normalized_path[2:]
    normalized_path = normalized_path.casefold()
    normalized_pattern = pattern.replace("\\", "/").casefold()
    if not normalized_path or not normalized_pattern:
        return False
    if fnmatch.fnmatchcase(normalized_path, normalized_pattern):
        return True
    # Git-style **/ also matches a repository-root path with no directory prefix.
    if normalized_pattern.startswith("**/"):
        return fnmatch.fnmatchcase(normalized_path, normalized_pattern[3:])
    return False


def any_match(paths, patterns):
    return any(matches_pattern(path, pattern) for path in paths for pattern in (patterns or []))


def classify_risk(policy, paths):
    normalized = [path.replace("\\", "/") for path in paths if path]
    if not normalized:
        return "low"
    rules = policy.get("paths", {})
    if any_match(normalized, rules.get("forbidden", [])):
        return "forbidden"
    if any_match(normalized, rules.get("high_risk", [])):
        return "high"
    low_patterns = rules.get("low_risk_auto_merge", [])
    if all(any(matches_pattern(path, pattern) for pattern in low_patterns) for path in normalized):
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

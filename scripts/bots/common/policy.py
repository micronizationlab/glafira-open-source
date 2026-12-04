import copy
import json
import os
import re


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
    if not path or not os.path.isfile(path):
        raise FileNotFoundError(f"Required policy file is missing: {path!r}")
    with open(path, encoding="utf-8") as stream:
        data = json.load(stream)
    if not isinstance(data, dict):
        raise ValueError("AI policy must be a JSON object")
    required = {"version", "paths", "review", "budgets"}
    missing = sorted(required - data.keys())
    if missing:
        raise ValueError(f"AI policy is missing required sections: {', '.join(missing)}")
    if isinstance(data.get("version"), bool) or data.get("version") != 1:
        raise ValueError(f"Unsupported AI policy version: {data.get('version')!r}")
    if not isinstance(data["paths"], dict):
        raise ValueError("paths must be a JSON object")
    required_path_sections = {"forbidden", "high_risk", "low_risk_auto_merge"}
    missing_path_sections = sorted(required_path_sections - data["paths"].keys())
    if missing_path_sections:
        raise ValueError("AI policy paths is missing required sections: " + ", ".join(missing_path_sections))
    if not isinstance(data["review"], dict):
        raise ValueError("review must be a JSON object")
    if not isinstance(data["budgets"], dict):
        raise ValueError("budgets must be a JSON object")
    policy = _deep_update(copy.deepcopy(DEFAULT_POLICY), data)
    if "owner_approved_prs" in policy["review"]:
        raise ValueError("PR-number owner exceptions are prohibited; use a human approval on the exact head SHA")
    for section in ("forbidden", "high_risk", "low_risk_auto_merge"):
        patterns = policy["paths"].get(section)
        if not isinstance(patterns, list) or any(not isinstance(item, str) or not item for item in patterns):
            raise ValueError(f"paths.{section} must be a list of non-empty strings")
    for key in ("max_files_changed", "max_patch_lines"):
        value = policy["budgets"].get(key)
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise ValueError(f"budgets.{key} must be a non-negative integer")
    for key in (
        "require_human_for_high_risk",
        "require_human_for_contract_changes",
        "require_human_for_tokenomics_changes",
        "require_human_for_vpn_entitlement_changes",
        "require_human_for_security_changes",
    ):
        if not isinstance(policy["review"].get(key), bool):
            raise ValueError(f"review.{key} must be a boolean")
    for key in ("allowed_actor_associations", "forbidden_actors"):
        values = policy.get(key)
        if not isinstance(values, list) or any(not isinstance(item, str) or not item for item in values):
            raise ValueError(f"{key} must be a list of non-empty strings")
    required_approvers = policy["review"].get("required_approvers", {})
    if not isinstance(required_approvers, dict):
        raise ValueError("review.required_approvers must be an object")
    for key, values in required_approvers.items():
        if key not in {
            "require_human_for_contract_changes",
            "require_human_for_tokenomics_changes",
            "require_human_for_vpn_entitlement_changes",
            "require_human_for_security_changes",
        }:
            raise ValueError(f"Unsupported required approver gate: {key}")
        if not isinstance(values, list) or not values or any(not isinstance(item, str) or not item.strip() for item in values):
            raise ValueError(f"review.required_approvers.{key} must be a non-empty list of usernames")
    return policy


def matches_pattern(path, pattern):
    normalized_path = path.replace("\\", "/")
    if normalized_path.startswith("./"):
        normalized_path = normalized_path[2:]
    normalized_path = normalized_path.casefold()
    normalized_pattern = pattern.replace("\\", "/").casefold()
    if not normalized_path or not normalized_pattern:
        return False
    # Match path components, not arbitrary character suffixes. A **/ prefix
    # represents zero or more complete directory components.
    expression = []
    index = 0
    while index < len(normalized_pattern):
        if normalized_pattern.startswith("**/", index):
            expression.append("(?:.*/)?")
            index += 3
        elif normalized_pattern.startswith("**", index):
            expression.append(".*")
            index += 2
        elif normalized_pattern[index] == "*":
            expression.append("[^/]*")
            index += 1
        elif normalized_pattern[index] == "?":
            expression.append("[^/]")
            index += 1
        else:
            expression.append(re.escape(normalized_pattern[index]))
            index += 1
    return re.fullmatch("".join(expression), normalized_path) is not None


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

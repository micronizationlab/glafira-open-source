#!/usr/bin/env python3
"""Validate canonical GLAFIRA product and workstream architecture documentation."""
import json
from pathlib import Path
import re
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = [
    "docs/architecture/PRODUCT_TOPOLOGY.md",
    "docs/architecture/CROSS_PRODUCT_CONTRACTS.md",
    "docs/architecture/AGENT_SECURITY_LIFECYCLE.md",
    "docs/architecture/BACKUP_RESTORE_VERIFICATION.md",
    "docs/architecture/PERFORMANCE_BENCHMARK_PLAN.md",
]
PRODUCTS = [
    "GLAFIRA Mobile",
    "GLAFIRA Desktop",
    "GLAFIRA Mother",
    "GLAFIRA Mother Console",
    "GLAFIRA Agent",
]
REQUIRED_REFERENCES = {
    "MASTER_ARCHITECTURE.md": "docs/architecture/PRODUCT_TOPOLOGY.md",
    "MASTER_ROADMAP.md": "docs/architecture/PRODUCT_TOPOLOGY.md",
    "SUBPROJECTS.md": "docs/architecture/PRODUCT_TOPOLOGY.md",
    "docs/architecture/PHONE_SERVER_HYBRID_ARCHITECTURE.md": "PRODUCT_TOPOLOGY.md",
    "docs/architecture/REPOSITORY_LAYOUT.md": "PRODUCT_TOPOLOGY.md",
}
REQUIRED_BOUNDARIES = {
    "docs/architecture/CROSS_PRODUCT_CONTRACTS.md": [
        "WS01 AI Core", "WS04 Workflow", "WS14 Internal Kadrovik",
        "WS03 Memory", "WS07 Device Bridge", "WS08 Data & Backup",
    ],
    "docs/architecture/AGENT_SECURITY_LIFECYCLE.md": [
        "Enrollment", "Isolation", "Revocation", "Update and uninstall",
    ],
    "docs/architecture/BACKUP_RESTORE_VERIFICATION.md": [
        "Restore protocol", "Required test scenarios", "integrity",
    ],
    "docs/architecture/PERFORMANCE_BENCHMARK_PLAN.md": [
        "Cold launch", "Peak and steady-state RSS", "battery drain",
        "p50", "p95", "raw machine-readable results",
    ],
}

CLIENT_DEPENDENCY_MANIFESTS = {
    "apps/android/app/build.gradle": [
        ("PostgreSQL JDBC driver", r"org\.postgresql\s*:\s*postgresql"),
        ("pgvector extension/client", r"(?i)\bpgvector\b"),
        ("PostgreSQL connection pool/ORM", r"(?:org\.hibernate|com\.zaxxer\.hikari)"),
        ("Redis client", r"(?:redis\.clients|io\.lettuce)"),
        ("server task worker", r"(?i)\b(?:arq|celery|dramatiq)\b"),
    ],
    "apps/mother-desktop/package.json": [
        ("PostgreSQL client", r'"(?:pg|postgres|postgresql|postgresql-client|sequelize|typeorm|@prisma/client)"\s*:'),
        ("pgvector extension/client", r'"pgvector"\s*:'),
        ("Redis client/queue", r'"(?:redis|ioredis|@redis/client|@upstash/redis|bullmq|bee-queue)"\s*:'),
        ("server task worker", r'"(?:arq|celery|dramatiq)"\s*:'),
    ],
    "apps/mother-desktop/src-tauri/Cargo.toml": [
        ("PostgreSQL client/ORM", r"(?m)^\s*(?:sqlx|tokio-postgres|postgres|diesel|pgvector)\s*="),
        ("Redis client", r"(?m)^\s*(?:redis|deadpool-redis)\s*="),
    ],
}


NPM_FORBIDDEN_DEPENDENCIES = {
    "pg": "PostgreSQL client", "postgres": "PostgreSQL client",
    "postgresql": "PostgreSQL client", "postgresql-client": "PostgreSQL client",
    "sequelize": "PostgreSQL client", "typeorm": "PostgreSQL client",
    "@prisma/client": "PostgreSQL client",
    "pgvector": "pgvector extension/client",
    "redis": "Redis client/queue", "ioredis": "Redis client/queue",
    "@redis/client": "Redis client/queue", "@upstash/redis": "Redis client/queue",
    "bullmq": "Redis client/queue", "bee-queue": "Redis client/queue",
    "arq": "server task worker", "celery": "server task worker",
    "dramatiq": "server task worker",
}
CARGO_FORBIDDEN_DEPENDENCIES = {
    "sqlx": "PostgreSQL client/ORM", "tokio-postgres": "PostgreSQL client/ORM",
    "postgres": "PostgreSQL client/ORM", "diesel": "PostgreSQL client/ORM",
    "pgvector": "pgvector extension/client",
    "redis": "Redis client", "deadpool-redis": "Redis client",
}


def _npm_alias_target(specification: object) -> str | None:
    if not isinstance(specification, str) or not specification.startswith("npm:"):
        return None
    target = specification[4:]
    return target.rsplit("@", 1)[0] if "@" in target else target


def _cargo_dependency_names(document: dict) -> set[str]:
    names = set()

    def visit(value: object, path: tuple[str, ...] = ()) -> None:
        if not isinstance(value, dict):
            return
        if path and path[-1] in {"dependencies", "dev-dependencies", "build-dependencies"}:
            for dependency_name, specification in value.items():
                names.add(dependency_name)
                if isinstance(specification, dict):
                    package_name = specification.get("package")
                    if isinstance(package_name, str):
                        names.add(package_name)
        for key, child in value.items():
            visit(child, path + (key,))

    visit(document)
    return names


def find_forbidden_client_dependencies(root: Path = ROOT) -> list[str]:
    """Check selected server-only dependency patterns in Android and Server Desktop manifests."""
    errors = []
    for relative_path, forbidden in CLIENT_DEPENDENCY_MANIFESTS.items():
        manifest = root / relative_path
        if not manifest.is_file():
            errors.append(
                f"client dependency isolation cannot be verified: missing manifest {relative_path}"
            )
            continue
        content = manifest.read_text(encoding="utf-8")
        for label, pattern in forbidden:
            if re.search(pattern, content, flags=re.IGNORECASE):
                errors.append(f"{relative_path} contains forbidden server-only dependency: {label}")

    package_path = root / "apps/mother-desktop/package.json"
    if package_path.is_file():
        try:
            package = json.loads(package_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            errors.append(f"cannot parse client dependency manifest apps/mother-desktop/package.json: {exc}")
        else:
            for section in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
                dependencies = package.get(section, {})
                if not isinstance(dependencies, dict):
                    errors.append(f"invalid {section} in apps/mother-desktop/package.json")
                    continue
                for dependency_name, specification in dependencies.items():
                    candidates = {dependency_name}
                    alias_target = _npm_alias_target(specification)
                    if alias_target:
                        candidates.add(alias_target)
                    for candidate in candidates:
                        label = NPM_FORBIDDEN_DEPENDENCIES.get(candidate)
                        if label:
                            errors.append(f"apps/mother-desktop/package.json contains forbidden server-only dependency: {label}")
                            break

    cargo_path = root / "apps/mother-desktop/src-tauri/Cargo.toml"
    if cargo_path.is_file():
        try:
            cargo = tomllib.loads(cargo_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
            errors.append(f"cannot parse client dependency manifest apps/mother-desktop/src-tauri/Cargo.toml: {exc}")
        else:
            for dependency_name in _cargo_dependency_names(cargo):
                label = CARGO_FORBIDDEN_DEPENDENCIES.get(dependency_name)
                if label:
                    errors.append(f"apps/mother-desktop/src-tauri/Cargo.toml contains forbidden server-only dependency: {label}")

    return errors

def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


STAGE1_OWNER_BASELINE = {
    "docs/architecture/adr/0007-core-server-bridge-security-release-decisions.md": [
        "owner's own computer",
        "Owner → Device → Session → Permission → Operation",
        "at least two concurrent model workloads",
        "RPO ≤24 hours",
        "RTO ≤8 hours",
    ],
    "docs/architecture/adr/0006-consolidated-owner-decisions-and-v1-scope.md": [
        "owner-only personal credential vault",
        "not automatically synchronized",
    ],
    "docs/architecture/LOCAL_FIRST_SYNC_SEMANTICS.md": [
        "Internet available, owner server unreachable",
        "owner-only local credential vault",
    ],
    "docs/architecture/ANDROID_BACKEND_BOUNDARY.md": [
        "WorkManager is best-effort",
        "Foreground Service",
        "Android OS-authorized personal-phone capabilities",
    ],
    "docs/architecture/LOCAL_AI_RUNTIME_V0_1_PLAN.md": [
        "around 1B parameters",
        "Qwen2.5-1.5B",
    ],
    "docs/architecture/BACKUP_RESTORE_VERIFICATION.md": [
        "RPO ≤24 hours",
        "RTO ≤8 hours",
        "vector indexes",
    ],
    "contracts/v2/openapi.yaml": [
        "Idempotency-Key",
        "required: [idempotency_key]",
        "const: server",
        "const: postgresql",
    ],
    "contracts/v1/README.md": [
        "Event schema versions are independent from REST API versions",
        "Contracts v1 remains the compatibility baseline",
        "Contracts v2 is the Stage 1 server-facing baseline",
    ],
    "docs/architecture/CROSS_PRODUCT_CONTRACTS.md": [
        "Stage 1 module ownership matrix",
        "Model Router",
        "local credential vault",
    ],
}


def validate_stage1_owner_baseline(root: Path = ROOT) -> list[str]:
    """Fail closed when canonical Stage 1 owner decisions drift or disappear."""
    errors = []
    for relative_path, required_phrases in STAGE1_OWNER_BASELINE.items():
        path = root / relative_path
        if not path.is_file():
            errors.append(f"Stage 1 owner baseline cannot be verified: missing {relative_path}")
            continue
        content = path.read_text(encoding="utf-8")
        for phrase in required_phrases:
            if phrase.casefold() not in content.casefold():
                errors.append(f"{relative_path} missing owner-approved Stage 1 invariant: {phrase}")
    return errors



def main() -> int:
    errors = []
    for path in REQUIRED_FILES:
        if not (ROOT / path).is_file():
            errors.append(f"missing required architecture document: {path}")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1

    topology = read("docs/architecture/PRODUCT_TOPOLOGY.md")
    for product in PRODUCTS:
        if product not in topology:
            errors.append(f"canonical topology missing product: {product}")
    for path, reference in REQUIRED_REFERENCES.items():
        if reference not in read(path):
            errors.append(f"{path} does not reference canonical topology ({reference})")
    for path, phrases in REQUIRED_BOUNDARIES.items():
        content = read(path)
        for phrase in phrases:
            if phrase.casefold() not in content.casefold():
                errors.append(f"{path} missing required boundary/evidence phrase: {phrase}")

    errors.extend(find_forbidden_client_dependencies())
    errors.extend(validate_stage1_owner_baseline())

    contracts = read("docs/architecture/CROSS_PRODUCT_CONTRACTS.md")
    if "does not own durable task status" not in contracts:
        errors.append("WS01/WS04/WS14 task ownership boundary is not explicit")
    if "does not own transport" not in contracts:
        errors.append("WS03/WS07/WS08 memory/sync/backup boundary is not explicit")

    if errors:
        print("Architecture contract validation FAILED:")
        print("\n".join(f"- {item}" for item in errors))
        return 1
    print("Architecture contract validation passed: product groups, canonical links, WS boundaries, evidence plans and client/server dependency isolation are present.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

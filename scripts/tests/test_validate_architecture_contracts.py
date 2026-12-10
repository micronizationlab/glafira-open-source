import tempfile
import unittest
from pathlib import Path

from scripts import validate_architecture_contracts as validator


class ClientDependencyIsolationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        manifests = {
            "apps/android/app/build.gradle": "plugins {}\ndependencies {}\n",
            "apps/mother-desktop/package.json": (
                '{"dependencies":{"react":"19.0.0"},'
                '"devDependencies":{"vite":"8.0.0"}}\n'
            ),
            "apps/mother-desktop/src-tauri/Cargo.toml": (
                '[package]\nname = "desktop"\nversion = "0.1.0"\n'
            ),
        }
        for relative_path, text in manifests.items():
            path = self.root / relative_path
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_clean_client_manifests_pass(self):
        self.assertEqual([], validator.find_forbidden_client_dependencies(self.root))

    def test_android_postgres_driver_is_rejected(self):
        path = self.root / "apps/android/app/build.gradle"
        path.write_text(
            'dependencies { implementation "org.postgresql:postgresql:42.7.0" }',
            encoding="utf-8",
        )
        errors = validator.find_forbidden_client_dependencies(self.root)
        self.assertTrue(any("PostgreSQL JDBC driver" in error for error in errors))

    def test_desktop_redis_client_is_rejected(self):
        path = self.root / "apps/mother-desktop/package.json"
        path.write_text('{"dependencies":{"ioredis":"5.0.0"}}', encoding="utf-8")
        errors = validator.find_forbidden_client_dependencies(self.root)
        self.assertTrue(any("Redis client/queue" in error for error in errors))

    def test_desktop_rust_postgres_client_is_rejected(self):
        path = self.root / "apps/mother-desktop/src-tauri/Cargo.toml"
        path.write_text(
            '[dependencies]\ntokio-postgres = "0.7"\n',
            encoding="utf-8",
        )
        errors = validator.find_forbidden_client_dependencies(self.root)
        self.assertTrue(any("PostgreSQL client/ORM" in error for error in errors))

    def test_desktop_pgvector_dependency_is_rejected(self):
        path = self.root / "apps/mother-desktop/package.json"
        path.write_text('{"dependencies":{"pgvector":"0.2.0"}}', encoding="utf-8")
        errors = validator.find_forbidden_client_dependencies(self.root)
        self.assertTrue(any("pgvector extension/client" in error for error in errors))

    def test_desktop_upstash_redis_client_is_rejected(self):
        path = self.root / "apps/mother-desktop/package.json"
        path.write_text('{"dependencies":{"@upstash/redis":"1.0.0"}}', encoding="utf-8")
        errors = validator.find_forbidden_client_dependencies(self.root)
        self.assertTrue(any("Redis client/queue" in error for error in errors))

    def test_desktop_pgvector_npm_alias_is_rejected(self):
        path = self.root / "apps/mother-desktop/package.json"
        path.write_text('{"dependencies":{"vector":"npm:pgvector@0.2.0"}}', encoding="utf-8")
        errors = validator.find_forbidden_client_dependencies(self.root)
        self.assertTrue(any("pgvector extension/client" in error for error in errors))

    def test_desktop_upstash_npm_alias_is_rejected(self):
        path = self.root / "apps/mother-desktop/package.json"
        path.write_text('{"dependencies":{"cache":"npm:@upstash/redis@1.0.0"}}', encoding="utf-8")
        errors = validator.find_forbidden_client_dependencies(self.root)
        self.assertTrue(any("Redis client/queue" in error for error in errors))

    def test_cargo_pgvector_table_dependency_is_rejected(self):
        path = self.root / "apps/mother-desktop/src-tauri/Cargo.toml"
        path.write_text('[dependencies.pgvector]\nversion = "0.4"\n', encoding="utf-8")
        errors = validator.find_forbidden_client_dependencies(self.root)
        self.assertTrue(any("pgvector extension/client" in error for error in errors))

    def test_cargo_renamed_pgvector_dependency_is_rejected(self):
        path = self.root / "apps/mother-desktop/src-tauri/Cargo.toml"
        path.write_text('[dependencies]\nvector = { package = "pgvector", version = "0.4" }\n', encoding="utf-8")
        errors = validator.find_forbidden_client_dependencies(self.root)
        self.assertTrue(any("pgvector extension/client" in error for error in errors))

    def test_missing_manifest_fails_closed(self):
        (self.root / "apps/mother-desktop/package.json").unlink()
        errors = validator.find_forbidden_client_dependencies(self.root)
        self.assertTrue(any("missing manifest" in error for error in errors))




class Stage1OwnerBaselineTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        for relative_path, phrases in validator.STAGE1_OWNER_BASELINE.items():
            path = self.root / relative_path
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("\n".join(phrases), encoding="utf-8")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_complete_owner_baseline_passes(self):
        self.assertEqual([], validator.validate_stage1_owner_baseline(self.root))

    def test_missing_owner_invariant_fails_closed(self):
        path = self.root / "docs/architecture/adr/0007-core-server-bridge-security-release-decisions.md"
        path.write_text("owner's own computer\nat least two concurrent model workloads\nRPO ≤24 hours\nRTO ≤8 hours\n", encoding="utf-8")
        errors = validator.validate_stage1_owner_baseline(self.root)
        self.assertTrue(any("Owner → Device → Session → Permission → Operation" in error for error in errors))

    def test_missing_canonical_file_fails_closed(self):
        (self.root / "docs/architecture/LOCAL_FIRST_SYNC_SEMANTICS.md").unlink()
        errors = validator.validate_stage1_owner_baseline(self.root)
        self.assertTrue(any("missing docs/architecture/LOCAL_FIRST_SYNC_SEMANTICS.md" in error for error in errors))


if __name__ == "__main__":
    unittest.main()

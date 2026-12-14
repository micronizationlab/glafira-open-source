import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

from scripts.check_licenses import check_core_runtime_lock, check_model_manifest, model_manifest_entry_count


def model(**overrides):
    value = {
        "id": "qwen2.5-1.5b-instruct-q4_k_m",
        "source_url": "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF",
        "source_revision": "91cad51170dc346986eccefdc2dd33a9da36ead9",
        "file_name": "qwen2.5-1.5b-instruct-q4_k_m.gguf",
        "quantization": "Q4_K_M",
        "expected_sha256": "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e",
        "sha256_verified": True,
        "sha256_evidence_url": "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/blob/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf",
        "license_id": "Apache-2.0",
        "license_evidence_url": "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/blob/91cad51170dc346986eccefdc2dd33a9da36ead9/LICENSE",
        "permitted_use": "internal-evaluation-and-inference-only",
        "release_status": "blocked-pending-owner-release-review",
    }
    value.update(overrides)
    return value


class ModelManifestTests(unittest.TestCase):
    def test_expected_digest_and_blocked_unverified_release_are_valid(self):
        self.assertEqual(check_model_manifest({"schema_version": 1, "models": [model(sha256_verified=False)]}), [])

    def test_invalid_utf8_manifest_returns_validation_diagnostic(self):
        with patch("scripts.check_licenses.MODEL_MANIFEST", Path("/invalid/model-manifest.json")):
            with patch.object(Path, "read_text", side_effect=UnicodeDecodeError("utf-8", b"\\xff", 0, 1, "invalid start byte")):
                errors = check_model_manifest()
        self.assertTrue(any("cannot read valid UTF-8 JSON" in error for error in errors))

    def test_rejects_boolean_schema_version(self):
        errors = check_model_manifest({"schema_version": True, "models": [model()]})
        self.assertTrue(any("schema_version must be 1" in error for error in errors))

    def test_rejects_non_sha256_expected_digest(self):
        errors = check_model_manifest({"schema_version": 1, "models": [model(expected_sha256="7cdf5a0187d5")]})
        self.assertTrue(any("64 lowercase hexadecimal" in error for error in errors))

    def test_missing_digest_verification_flag_returns_diagnostic_not_keyerror(self):
        entry = model()
        del entry["sha256_verified"]
        errors = check_model_manifest({"schema_version": 1, "models": [entry]})
        self.assertTrue(any("missing field: sha256_verified" in error for error in errors))

    def test_non_boolean_digest_verification_flag_returns_diagnostic(self):
        errors = check_model_manifest({"schema_version": 1, "models": [model(sha256_verified=None)]})
        self.assertTrue(any("sha256_verified must be a boolean" in error for error in errors))

    def test_unverified_digest_cannot_be_release_approved(self):
        errors = check_model_manifest({
            "schema_version": 1,
            "models": [model(sha256_verified=False, release_status="approved-for-distribution")],
        })
        self.assertTrue(any("must remain release-blocked" in error for error in errors))

    def test_verified_digest_may_remain_blocked_for_owner_release_review(self):
        errors = check_model_manifest({
            "schema_version": 1,
            "models": [model(release_status="blocked-pending-owner-release-review")],
        })
        self.assertEqual(errors, [])

    def test_release_gate_requires_explicit_license_evidence(self):
        errors = check_model_manifest({"schema_version": 1, "models": [model(license_evidence_url="")]})
        self.assertTrue(any("missing fields" in error for error in errors))

    def test_null_required_text_fields_are_rejected(self):
        for field in ("source_revision", "release_status"):
            with self.subTest(field=field):
                errors = check_model_manifest({"schema_version": 1, "models": [model(**{field: None})]})
                self.assertTrue(any(field in error for error in errors))

    def test_whitespace_padded_unresolved_license_is_rejected(self):
        errors = check_model_manifest({"schema_version": 1, "models": [model(license_id=" UNKNOWN ")]})
        self.assertTrue(any("unresolved license identifier" in error for error in errors))

    def test_model_manifest_entry_count_only_counts_arrays(self):
        self.assertEqual(model_manifest_entry_count({"models": [1, 2]}), 2)
        self.assertEqual(model_manifest_entry_count({"models": {"first": 1}}), 0)
        self.assertEqual(model_manifest_entry_count({"models": "not-an-array"}), 0)
        self.assertEqual(model_manifest_entry_count(None), 0)


class CoreRuntimeLockTests(unittest.TestCase):
    def test_pydantic_runtime_row_matches_the_separate_core_lock(self):
        digest = "653a2ad9f6d8858529c77c72717d0ea991d6c6837fe683246b2f4b2bbfc3fadc"
        row = {
            "component_id": "pypi:pydantic:2.14.4",
            "version_or_commit": "2.14.4",
            "license_spdx": "MIT",
            "license_evidence_url": "https://github.com/pydantic/pydantic/blob/v2.14.4/LICENSE",
            "distribution_mode": "Core Lite wheel runtime; pinned in requirements.lock",
            "sha256_hashes": digest,
        }
        with tempfile.TemporaryDirectory() as directory:
            lock = Path(directory) / "requirements.lock"
            lock.write_text(
                f"pydantic==2.14.4 --hash=sha256:{digest}\n",
                encoding="utf-8",
            )
            self.assertEqual(check_core_runtime_lock([row], lock), [])

    def test_core_runtime_lock_rejects_hash_drift(self):
        digest = "653a2ad9f6d8858529c77c72717d0ea991d6c6837fe683246b2f4b2bbfc3fadc"
        row = {
            "component_id": "pypi:pydantic:2.14.4",
            "version_or_commit": "2.14.4",
            "license_spdx": "MIT",
            "license_evidence_url": "https://github.com/pydantic/pydantic/blob/v2.14.4/LICENSE",
            "distribution_mode": "Core Lite wheel runtime; pinned in requirements.lock",
            "sha256_hashes": "0" * 64,
        }
        with tempfile.TemporaryDirectory() as directory:
            lock = Path(directory) / "requirements.lock"
            lock.write_text(f"pydantic==2.14.4 --hash=sha256:{digest}\n", encoding="utf-8")
            self.assertTrue(any("hashes do not match" in error for error in check_core_runtime_lock([row], lock)))


if __name__ == "__main__":
    unittest.main()

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.check_android_instrumentation_readiness import is_ready


class AndroidInstrumentationReadinessTests(unittest.TestCase):
    def test_current_demo_app_is_not_ready(self):
        self.assertFalse(is_ready({
            "status": "blocked",
            "required_features": ["chat"],
            "implemented_features": [],
            "evidence": [],
            "owner_attestation": None,
        }))

    def test_missing_feature_blocks_instrumentation(self):
        self.assertFalse(is_ready({
            "status": "ready",
            "required_features": ["chat", "provider"],
            "implemented_features": ["chat"],
            "evidence": ["tests/chat"],
            "owner_attestation": "owner reviewed",
        }))

    def test_ready_requires_features_evidence_and_owner_attestation(self):
        self.assertTrue(is_ready({
            "status": "ready",
            "required_features": ["chat", "provider"],
            "implemented_features": ["chat", "provider"],
            "evidence": ["tests/chat", "tests/provider"],
            "owner_attestation": "owner reviewed commit abc123",
        }))

    def test_non_string_feature_entries_fail_closed(self):
        base = {"status": "ready", "required_features": ["chat"],
                "implemented_features": ["chat"], "evidence": ["tests/chat"],
                "owner_attestation": "owner reviewed"}
        for field, value in (("required_features", [{}]), ("implemented_features", [None])):
            candidate = dict(base)
            candidate[field] = value
            self.assertFalse(is_ready(candidate))

    def test_invalid_utf8_manifest_reports_not_ready_without_crashing(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "readiness.json"
            manifest.write_bytes(bytes([255]))
            result = subprocess.run(
                [sys.executable, "scripts/check_android_instrumentation_readiness.py", str(manifest)],
                capture_output=True, text=True,
            )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "ready=false")
    def test_empty_evidence_or_attestation_fails_closed(self):
        base = {
            "status": "ready",
            "required_features": ["chat"],
            "implemented_features": ["chat"],
            "evidence": ["tests/chat"],
            "owner_attestation": "owner reviewed",
        }
        for field in ("evidence", "owner_attestation"):
            candidate = dict(base)
            candidate[field] = [] if field == "evidence" else None
            self.assertFalse(is_ready(candidate))


if __name__ == "__main__":
    unittest.main()

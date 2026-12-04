import unittest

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

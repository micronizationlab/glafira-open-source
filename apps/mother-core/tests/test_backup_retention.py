from __future__ import annotations

import unittest

from glafira_core.backup_retention import (
    DEFAULT_AUTOMATIC_RETENTION,
    DEFAULT_MANUAL_RETENTION,
    SnapshotRecord,
    plan_snapshot_retention,
)


def snapshot(
    snapshot_id: str,
    created: int,
    *,
    kind: str = "automatic",
    verified: bool = False,
    size: int = 1024,
) -> SnapshotRecord:
    return SnapshotRecord(snapshot_id, created, kind, verified, size)


class SnapshotRetentionTests(unittest.TestCase):
    def test_defaults_match_accepted_stage_one_policy(self) -> None:
        self.assertEqual(DEFAULT_AUTOMATIC_RETENTION, 14)
        self.assertEqual(DEFAULT_MANUAL_RETENTION, 5)

    def test_oldest_automatic_snapshots_are_proposed_first(self) -> None:
        records = [snapshot(f"a{index:02}", index, verified=index == 20) for index in range(1, 21)]
        plan = plan_snapshot_retention(records)
        self.assertEqual(plan.automatic_delete_candidate_ids, tuple(f"a{index:02}" for index in range(1, 7)))
        self.assertEqual(plan.manual_review_candidate_ids, ())
        self.assertEqual(plan.protected_recovery_point_id, "a20")

    def test_equal_timestamps_use_consistent_tie_breaking_at_retention_cutoff(self) -> None:
        records = [
            snapshot(f"a{index:02}", 100, verified=True)
            for index in range(15)
        ]
        plan = plan_snapshot_retention(records)
        self.assertEqual(plan.protected_recovery_point_id, "a00")
        self.assertEqual(plan.automatic_delete_candidate_ids, ("a14",))
        self.assertNotIn("retention_limit_exceeded_to_preserve_recovery_point", plan.warnings)

    def test_manual_snapshots_require_confirmation_and_are_not_auto_deleted(self) -> None:
        records = [snapshot(f"m{index}", index, kind="manual", verified=index == 7) for index in range(1, 8)]
        plan = plan_snapshot_retention(records)
        self.assertEqual(plan.automatic_delete_candidate_ids, ())
        self.assertEqual(plan.manual_review_candidate_ids, ("m1", "m2"))
        self.assertEqual(plan.protected_recovery_point_id, "m7")
        self.assertIn("manual_snapshots_require_owner_confirmation", plan.warnings)

    def test_only_verified_recovery_point_is_preserved_even_beyond_limit(self) -> None:
        records = [snapshot(f"a{index:02}", index) for index in range(1, 17)]
        records[0] = snapshot("a01", 1, verified=True)
        plan = plan_snapshot_retention(records)
        self.assertEqual(plan.protected_recovery_point_id, "a01")
        self.assertNotIn("a01", plan.automatic_delete_candidate_ids)
        self.assertEqual(len(plan.automatic_delete_candidate_ids), 1)
        self.assertIn("retention_limit_exceeded_to_preserve_recovery_point", plan.warnings)

    def test_no_verified_recovery_point_fails_closed(self) -> None:
        records = [snapshot(f"a{index:02}", index) for index in range(1, 20)]
        plan = plan_snapshot_retention(records)
        self.assertEqual(plan.automatic_delete_candidate_ids, ())
        self.assertEqual(plan.manual_review_candidate_ids, ())
        self.assertIsNone(plan.protected_recovery_point_id)
        self.assertEqual(plan.warnings, ("no_verified_recovery_point",))

    def test_output_is_stable_for_different_input_orders(self) -> None:
        records = [
            snapshot("a1", 1, verified=True),
            snapshot("a2", 2),
            snapshot("a3", 3),
            *[snapshot(f"m{i}", i, kind="manual") for i in range(1, 7)],
        ]
        self.assertEqual(plan_snapshot_retention(records), plan_snapshot_retention(list(reversed(records))))

    def test_configurable_limits_are_applied_without_removing_recovery_point(self) -> None:
        records = [
            snapshot("a1", 1, verified=True),
            snapshot("a2", 2),
            snapshot("a3", 3),
            snapshot("a4", 4),
        ]
        plan = plan_snapshot_retention(records, automatic_limit=2)
        self.assertEqual(plan.automatic_delete_candidate_ids, ("a2",))
        self.assertEqual(plan.protected_recovery_point_id, "a1")

    def test_duplicate_snapshot_ids_are_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "unique"):
            plan_snapshot_retention([snapshot("same", 1, verified=True), snapshot("same", 2)])

    def test_invalid_snapshot_metadata_is_rejected(self) -> None:
        invalid_records = (
            snapshot("negative-time", -1, verified=True),
            snapshot("negative-size", 1, verified=True, size=-1),
            snapshot("unknown-kind", 1, kind="temporary", verified=True),
            SnapshotRecord("bad-verified", 1, "automatic", 1, 1),  # type: ignore[arg-type]
        )
        for record in invalid_records:
            with self.subTest(record=record):
                with self.assertRaises(ValueError):
                    plan_snapshot_retention([record])

    def test_invalid_limits_are_rejected(self) -> None:
        records = [snapshot("verified", 1, verified=True)]
        for kwargs in (
            {"automatic_limit": 0},
            {"automatic_limit": 3651},
            {"automatic_limit": True},
            {"manual_limit": 2},
            {"manual_limit": 6},
            {"manual_limit": False},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    plan_snapshot_retention(records, **kwargs)


if __name__ == "__main__":
    unittest.main()

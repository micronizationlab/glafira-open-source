from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from validate_tasks import MAX_INPUT_BYTES, STATUSES, ValidationError, main, validate_tasks


class ValidateTasksTests(unittest.TestCase):
    def test_valid_records_count_each_status(self) -> None:
        records = [
            {"id": "a", "status": "pending"},
            {"id": "b", "status": "running"},
            {"id": "c", "status": "done"},
            {"id": "d", "status": "failed"},
            {"id": "e", "status": "done", "note": "extra fields are allowed"},
        ]
        self.assertEqual(
            validate_tasks(records),
            {"pending": 1, "running": 1, "done": 2, "failed": 1},
        )

    def test_empty_list_returns_zero_for_every_status(self) -> None:
        self.assertEqual(validate_tasks([]), {status: 0 for status in STATUSES})

    def test_counts_are_deterministic(self) -> None:
        records = [{"id": "x", "status": "done"}, {"id": "y", "status": "pending"}]
        first = validate_tasks(records)
        second = validate_tasks(records)
        self.assertEqual(first, second)
        self.assertEqual(list(first), list(STATUSES))
        self.assertEqual(
            json.dumps(first, separators=(",", ":")),
            '{"pending":1,"running":0,"done":1,"failed":0}',
        )

    def test_rejects_non_array_root(self) -> None:
        for document in ({"tasks": []}, "tasks", 7, None):
            with self.subTest(document=document):
                with self.assertRaisesRegex(ValidationError, "root must be a JSON array"):
                    validate_tasks(document)

    def test_rejects_non_object_record(self) -> None:
        with self.assertRaisesRegex(ValidationError, "must be a JSON object"):
            validate_tasks(["not an object"])

    def test_rejects_missing_id(self) -> None:
        with self.assertRaisesRegex(ValidationError, "missing required field 'id'"):
            validate_tasks([{"status": "pending"}])

    def test_rejects_non_string_or_empty_id(self) -> None:
        for value in ("", "   ", 4, None):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValidationError, "id.*non-empty string"):
                    validate_tasks([{"id": value, "status": "pending"}])

    def test_rejects_missing_status(self) -> None:
        with self.assertRaisesRegex(ValidationError, "missing required field 'status'"):
            validate_tasks([{"id": "a"}])

    def test_rejects_invalid_status(self) -> None:
        for value in ("unknown", "DONE", "", None, 1):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValidationError, "status.*must be one of"):
                    validate_tasks([{"id": "a", "status": value}])

    def test_rejects_duplicate_ids(self) -> None:
        with self.assertRaisesRegex(ValidationError, "duplicate task id"):
            validate_tasks(
                [
                    {"id": "same", "status": "pending"},
                    {"id": "same", "status": "done"},
                ]
            )

    def _assert_cli_error(self, raw: str) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.json"
            path.write_text(raw, encoding="utf-8")
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                exit_code = main([str(path)])
        self.assertEqual(exit_code, 2)
        self.assertIn("error:", stderr.getvalue())
        self.assertNotIn("Traceback", stderr.getvalue())

    def test_malformed_json_has_clear_error_without_traceback(self) -> None:
        self._assert_cli_error('{"tasks": [')

    def test_rejects_non_standard_json_constants(self) -> None:
        for constant in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(constant=constant):
                self._assert_cli_error(
                    f'[{{"id":"a","status":"pending","ignored":{constant}}}]'
                )

    def test_rejects_duplicate_json_object_keys(self) -> None:
        self._assert_cli_error(
            '[{"id":"first","id":"second","status":"pending"}]'
        )

    def test_deeply_nested_json_has_clear_error_without_traceback(self) -> None:
        self._assert_cli_error("[" * 1500 + "0" + "]" * 1500)

    def test_oversized_integer_has_clear_error_without_traceback(self) -> None:
        setter = getattr(sys, "set_int_max_str_digits", None)
        if setter is None:
            self.skipTest("interpreter does not support configuring the integer digit limit")

        minimum_limit = getattr(sys.int_info, "str_digits_check_threshold", 640)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "oversized-integer.json"
            path.write_text(
                '[{"id":"a","status":"pending","ignored":' + ("9" * 5000) + "}]",
                encoding="utf-8",
            )
            script = (
                f"import sys; sys.set_int_max_str_digits({minimum_limit}); "
                "from validate_tasks import main; raise SystemExit(main())"
            )
            result = subprocess.run(
                [sys.executable, "-c", script, str(path)],
                cwd=Path(__file__).resolve().parent,
                capture_output=True,
                text=True,
                check=False,
            )

        self.assertEqual(result.returncode, 2)
        self.assertIn("error:", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_valid_cli_prints_compact_deterministic_counts(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "tasks.json"
            path.write_text('[{"id":"a","status":"done"}]', encoding="utf-8")
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                exit_code = main([str(path)])
        self.assertEqual(exit_code, 0)
        self.assertEqual(
            stdout.getvalue(),
            '{"pending":0,"running":0,"done":1,"failed":0}\n',
        )

    def test_oversized_file_has_clear_error_without_traceback(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "oversized.json"
            path.write_bytes(b" " * (MAX_INPUT_BYTES + 1))
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                exit_code = main([str(path)])
        self.assertEqual(exit_code, 2)
        self.assertIn("input file exceeds", stderr.getvalue())
        self.assertNotIn("Traceback", stderr.getvalue())

    def test_missing_file_has_clear_error_without_traceback(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.json"
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                exit_code = main([str(path)])
        self.assertEqual(exit_code, 2)
        self.assertIn("error:", stderr.getvalue())
        self.assertNotIn("Traceback", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()

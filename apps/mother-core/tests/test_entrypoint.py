from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import patch

import glafira_core.__main__ as entrypoint


class PartialReadStream:
    def __init__(self, payload: bytes, chunk_size: int = 7) -> None:
        self._payload = bytearray(payload)
        self._chunk_size = chunk_size
        self.read_targets: list[bytearray] = []

    def readinto(self, target) -> int:
        buffer = target.obj if isinstance(target, memoryview) else target
        if not any(existing is buffer for existing in self.read_targets):
            self.read_targets.append(buffer)
        count = min(len(target), self._chunk_size, len(self._payload))
        if count:
            target[:count] = self._payload[:count]
            del self._payload[:count]
        return count


class BootstrapEntrypointTests(unittest.TestCase):
    def test_bootstrap_reader_uses_raw_pipe_and_handles_partial_reads(self) -> None:
        raw = PartialReadStream(b"A" * 64 + b"\n")
        buffered = SimpleNamespace(
            raw=raw,
            readinto=lambda _target: self.fail("buffered stdin must not be read"),
        )
        fake_stdin = SimpleNamespace(buffer=buffered)
        with patch.object(entrypoint.sys, "stdin", fake_stdin):
            secret = entrypoint._read_bootstrap_secret()

        self.assertIsInstance(secret, bytearray)
        self.assertEqual(secret, bytearray(b"A" * 64))
        self.assertEqual(len(secret), 64)

    def test_bootstrap_reader_rejects_non_hex_input(self) -> None:
        raw = PartialReadStream(b"A" * 63 + b"Z\n")
        with self.assertRaisesRegex(RuntimeError, "bootstrap channel is invalid"):
            entrypoint._read_bootstrap_secret(raw)

    def test_invalid_bootstrap_zeroizes_the_mutable_input_buffer(self) -> None:
        raw = PartialReadStream(b"Z" * 64 + b"\n")
        cleared: list[bytearray] = []
        clear_secret = entrypoint._clear_secret

        def capture_and_clear(secret: bytearray | None) -> None:
            if secret is not None:
                cleared.append(secret)
            clear_secret(secret)

        with patch.object(entrypoint, "_clear_secret", side_effect=capture_and_clear):
            with self.assertRaisesRegex(RuntimeError, "bootstrap channel is invalid"):
                entrypoint._read_bootstrap_secret(raw)

        self.assertEqual(len(cleared), 1)
        self.assertEqual(len(raw.read_targets), 1)
        self.assertIs(cleared[0], raw.read_targets[0])
        self.assertEqual(raw.read_targets[0], bytearray())

    def test_bootstrap_reader_zeroizes_on_interruption(self) -> None:
        class InterruptedAfterPartialReadStream(PartialReadStream):
            def __init__(self) -> None:
                super().__init__(b"A" * 64 + b"\n", chunk_size=7)
                self.read_count = 0

            def readinto(self, target) -> int:
                self.read_count += 1
                if self.read_count > 1:
                    buffer = target.obj if isinstance(target, memoryview) else target
                    if not any(existing is buffer for existing in self.read_targets):
                        self.read_targets.append(buffer)
                    raise KeyboardInterrupt
                return super().readinto(target)

        cleared: list[bytearray] = []
        clear_secret = entrypoint._clear_secret

        def capture_and_clear(secret: bytearray | None) -> None:
            if secret is not None:
                cleared.append(secret)
            clear_secret(secret)

        raw = InterruptedAfterPartialReadStream()
        with patch.object(entrypoint, "_clear_secret", side_effect=capture_and_clear):
            with self.assertRaises(KeyboardInterrupt):
                entrypoint._read_bootstrap_secret(raw)

        self.assertEqual(len(cleared), 1)
        self.assertEqual(len(raw.read_targets), 1)
        self.assertIs(cleared[0], raw.read_targets[0])
        self.assertEqual(raw.read_targets[0], bytearray())

    def test_main_zeroizes_first_secret_if_second_read_is_interrupted(self) -> None:
        first_secret = bytearray(b"A" * 64)
        cleared: list[bytearray] = []
        clear_secret = entrypoint._clear_secret
        read_count = 0

        def read_secret():
            nonlocal read_count
            read_count += 1
            if read_count == 1:
                return first_secret
            raise KeyboardInterrupt

        def capture_and_clear(secret: bytearray | None) -> None:
            if secret is not None:
                cleared.append(secret)
            clear_secret(secret)

        with (
            patch.object(entrypoint, "load_settings", return_value=object()),
            patch.object(entrypoint, "_read_bootstrap_secret", side_effect=read_secret),
            patch.object(entrypoint, "_clear_secret", side_effect=capture_and_clear),
            patch.dict(entrypoint.os.environ, {"GLAFIRA_CORE_BOOTSTRAP_STDIN": "1"}),
            self.assertRaises(KeyboardInterrupt),
        ):
            entrypoint.main()

        self.assertEqual(read_count, 2)
        self.assertEqual(cleared, [bytearray()])
        self.assertEqual(first_secret, bytearray())

    def test_bootstrap_reader_rejects_truncated_input(self) -> None:
        raw = PartialReadStream(b"A" * 32)
        with self.assertRaisesRegex(RuntimeError, "bootstrap channel is invalid"):
            entrypoint._read_bootstrap_secret(raw)

    def test_bootstrap_reader_rejects_missing_raw_pipe(self) -> None:
        fake_stdin = SimpleNamespace(buffer=SimpleNamespace(readinto=lambda _target: 0))
        with patch.object(entrypoint.sys, "stdin", fake_stdin):
            with self.assertRaisesRegex(RuntimeError, "raw bootstrap pipe is unavailable"):
                entrypoint._read_bootstrap_secret()


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from glafira_core.chat import ChatRepository, ChatRepositoryError
from glafira_core.database import Database


class ChatRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.database = Database(Path(self.directory.name) / "core.sqlite3")
        self.database.initialize()
        self.repository = ChatRepository(self.database)

    def tearDown(self) -> None:
        self.directory.cleanup()

    def _encrypted_content(self) -> dict[str, str]:
        return {
            "schema_version": "1.0",
            "content_key_id": "key-1",
            "algorithm": "AES_256_GCM",
            "nonce": "A" * 16,
            "ciphertext": "B" * 32,
        }

    def test_new_conversation_is_empty_local_only_and_grants_nothing(self) -> None:
        conversation = self.repository.create_conversation(title="Private chat")
        self.assertEqual(conversation["message_count"], 0)
        self.assertEqual(conversation["sync_state"], "LOCAL_ONLY")
        self.assertEqual(conversation["lifecycle"], "ACTIVE")
        with self.database.connection() as connection:
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM chat_permissions").fetchone()[0],
                0,
            )
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM chat_selections").fetchone()[0],
                0,
            )

    def test_message_persists_only_the_opaque_envelope_and_is_immutable(self) -> None:
        conversation = self.repository.create_conversation()
        envelope = self._encrypted_content()
        message = self.repository.append_encrypted_message(
            conversation_id=conversation["conversation_id"],
            message_id="message-1",
            sender_device_id="device-1",
            content=envelope,
        )
        self.assertEqual(message["sequence"], 1)
        stored = self.repository.list_encrypted_messages(
            conversation_id=conversation["conversation_id"]
        )
        self.assertEqual(stored[0]["content"], envelope)
        with self.database.connection() as connection:
            raw = connection.execute(
                "SELECT content_json FROM chat_messages WHERE message_id='message-1'"
            ).fetchone()[0]
            self.assertNotIn("plaintext", raw.lower())
            with self.assertRaises(Exception):
                connection.execute(
                    "UPDATE chat_messages SET content_json=? WHERE message_id='message-1'",
                    (json.dumps({"plaintext": "must not be writable"}),),
                )

    def test_unknown_envelope_fields_and_unsupported_algorithms_fail_closed(self) -> None:
        conversation = self.repository.create_conversation()
        invalid = self._encrypted_content() | {"plaintext": "not allowed"}
        with self.assertRaises(ChatRepositoryError):
            self.repository.append_encrypted_message(
                conversation_id=conversation["conversation_id"],
                message_id="message-1",
                sender_device_id="device-1",
                content=invalid,
            )
        invalid = self._encrypted_content() | {"algorithm": "UNKNOWN"}
        with self.assertRaises(ChatRepositoryError):
            self.repository.append_encrypted_message(
                conversation_id=conversation["conversation_id"],
                message_id="message-2",
                sender_device_id="device-1",
                content=invalid,
            )

    def test_page_bounds_are_enforced(self) -> None:
        conversation = self.repository.create_conversation()
        with self.assertRaises(ChatRepositoryError):
            self.repository.list_encrypted_messages(
                conversation_id=conversation["conversation_id"], limit=101
            )


if __name__ == "__main__":
    unittest.main()

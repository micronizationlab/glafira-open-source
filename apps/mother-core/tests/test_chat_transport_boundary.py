from __future__ import annotations

import unittest

from glafira_core.app import _is_chat_bridge_route, _is_chat_no_body_request
from glafira_core.identity_api import _chat_body_limit


class ChatTransportBoundaryTests(unittest.TestCase):
    def test_only_contract_defined_chat_routes_enter_the_tls_bridge(self) -> None:
        cases = (
            ("GET", "/bridge/v1/chat/conversations"),
            ("GET", "/bridge/v1/chat/conversations/conversation-1/messages"),
            ("POST", "/bridge/v1/chat/conversations/conversation-1/messages"),
            ("PUT", "/bridge/v1/chat/conversations/conversation-1/selection"),
            ("PUT", "/bridge/v1/chat/device-encryption-key"),
            ("GET", "/bridge/v1/chat/conversations/conversation-1/device-encryption-keys"),
            ("GET", "/bridge/v1/chat/conversations/conversation-1/key-envelopes"),
            ("PUT", "/bridge/v1/chat/conversations/conversation-1/key-envelopes/device-1"),
            ("GET", "/bridge/v1/chat/conversations/conversation-1/key-envelopes/v2"),
            ("PUT", "/bridge/v1/chat/conversations/conversation-1/key-envelopes/v2/device-1"),
            ("POST", "/bridge/v1/chat/permissions"),
            ("DELETE", "/bridge/v1/chat/permissions/grant-1"),
            ("POST", "/bridge/v1/chat/messages/message-1/analysis-consent"),
            ("DELETE", "/bridge/v1/chat/messages/message-1/analysis-consent"),
            ("GET", "/bridge/v1/chat/operations/op-1"),
            ("POST", "/bridge/v1/chat/conversations/conversation-1/trash"),
            ("POST", "/bridge/v1/chat/conversations/conversation-1/restore"),
            ("POST", "/bridge/v1/chat/conversations/conversation-1/purge"),
            ("GET", "/bridge/v1/chat/changes"),
            ("GET", "/bridge/v1/chat/operations/by-idempotency/idempotency-1"),
        )
        for method, path in cases:
            with self.subTest(method=method, path=path):
                self.assertTrue(_is_chat_bridge_route(method, path))

        self.assertFalse(_is_chat_bridge_route("POST", "/bridge/v1/chat/not-a-route"))
        self.assertFalse(_is_chat_bridge_route("GET", "/bridge/v1/chat/conversations/a/messages/extra"))
        self.assertFalse(_is_chat_bridge_route("PATCH", "/bridge/v1/chat/conversations"))

    def test_empty_chat_requests_reject_body_framing(self) -> None:
        for method, path in (
            ("GET", "/bridge/v1/chat/conversations"),
            ("GET", "/bridge/v1/chat/changes"),
            ("DELETE", "/bridge/v1/chat/permissions/grant-1"),
            ("DELETE", "/bridge/v1/chat/messages/message-1/analysis-consent"),
            ("POST", "/bridge/v1/chat/conversations/conversation-1/trash"),
            ("POST", "/bridge/v1/chat/conversations/conversation-1/restore"),
            ("POST", "/bridge/v1/chat/conversations/conversation-1/purge"),
        ):
            with self.subTest(method=method, path=path):
                self.assertTrue(_is_chat_no_body_request(method, path))

        self.assertFalse(
            _is_chat_no_body_request(
                "POST", "/bridge/v1/chat/conversations/conversation-1/messages"
            )
        )
        self.assertFalse(
            _is_chat_no_body_request("PUT", "/bridge/v1/chat/device-encryption-key")
        )

    def test_only_encrypted_message_submission_gets_the_one_mib_body_limit(self) -> None:
        self.assertEqual(
            _chat_body_limit(
                "POST",
                "/bridge/v1/chat/conversations/conversation-1/messages",
                16 * 1024,
            ),
            1024 * 1024,
        )
        self.assertEqual(
            _chat_body_limit("POST", "/bridge/v1/chat/permissions", 16 * 1024),
            16 * 1024,
        )
        self.assertEqual(
            _chat_body_limit(
                "PUT", "/bridge/v1/chat/conversations/conversation-1/selection", 16 * 1024
            ),
            16 * 1024,
        )


if __name__ == "__main__":
    unittest.main()

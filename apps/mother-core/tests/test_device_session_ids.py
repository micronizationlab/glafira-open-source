from __future__ import annotations

import unittest
from unittest.mock import patch

from glafira_core.identity import _new_device_session_id
from glafira_core.operations import _identifier


class DeviceSessionIdentifierTests(unittest.TestCase):
    def test_generated_identifier_always_satisfies_operation_journal_contract(self) -> None:
        # token_urlsafe may legally begin with '_' or '-', neither of which
        # is accepted as the first character by the operation journal.
        with patch("glafira_core.identity.secrets.token_urlsafe", return_value="-edge_case"):
            session_id = _new_device_session_id()

        self.assertEqual(session_id, "s_-edge_case")
        self.assertEqual(_identifier(session_id, "session_id"), session_id)


if __name__ == "__main__":
    unittest.main()

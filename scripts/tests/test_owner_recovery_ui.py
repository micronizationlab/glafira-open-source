from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "apps" / "mother-desktop" / "src" / "App.tsx"
TAURI_MAIN = ROOT / "apps" / "mother-desktop" / "src-tauri" / "src" / "main.rs"
IDENTITY = ROOT / "apps" / "mother-core" / "src" / "glafira_core" / "identity.py"


class OwnerRecoveryUiPolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = APP.read_text(encoding="utf-8")
        cls.tauri_main = TAURI_MAIN.read_text(encoding="utf-8")
        cls.identity = IDENTITY.read_text(encoding="utf-8")

    def test_pending_recovery_offers_local_stop_then_separate_session_check(self):
        self.assertIn("pendingRecovery && !pendingLogout", self.app)
        self.assertIn("Прекратить локальное отслеживание и проверить сессию", self.app)
        start = self.app.index("const handleCancelRecovery")
        end = self.app.index("const handleRetryAuth", start)
        handler = self.app[start:end]
        cancel = handler.index('invoke<void>("owner_cancel_recovery")')
        session_check = handler.index('invoke<boolean>("owner_session_status")')
        unlock = handler.index('setAuthMode(authenticated ? "authenticated" : "login")')
        self.assertLess(cancel, session_check)
        self.assertLess(session_check, unlock)
        self.assertIn('setAuthMode("unavailable")', handler)

    def test_password_recovery_remains_available_during_pending_logout_without_unlocking(self):
        button = self.app.index("Восстановить доступ паролем владельца")
        condition_start = self.app.rfind('{coreStatus === "ready"', 0, button)
        condition = self.app[condition_start:button]
        self.assertIn("!pendingRecovery", condition)
        self.assertNotIn("!pendingLogout", condition)
        self.assertIn('const pendingLogoutAtSubmit = startingMode === "recover" && pendingLogout;', self.app)
        self.assertIn("if (pendingLogoutAtSubmit && authenticated)", self.app)
        self.assertIn('setAuthMode("unavailable")', self.app)

    def test_expired_fallback_receipt_leaves_password_form_for_status_screen(self):
        start = self.app.index('if (statusMessage === "owner_recovery_expired")')
        end = self.app.index("} else {", start)
        self.assertIn('setAuthMode("unavailable")', self.app[start:end])
        self.assertIn("рабочее пространство остаётся закрытым", self.app[start:end])

    def test_independent_auth_transitions_clear_stale_recovery_alerts(self):
        return_to_login = self.app[
            self.app.index("const handleReturnToLogin"):
            self.app.index("const handleLogout", self.app.index("const handleReturnToLogin"))
        ]
        self.assertIn('setRecoveryStatusError("")', return_to_login)

        logout = self.app[
            self.app.index("const handleLogout"):
            self.app.index("const handleRetryLogout", self.app.index("const handleLogout"))
        ]
        self.assertIn('setRecoveryStatusError("")', logout)

        retry_logout = self.app[
            self.app.index("const handleRetryLogout"):
            self.app.index("const handleRetryRecoveryStatus", self.app.index("const handleRetryLogout"))
        ]
        self.assertIn('setRecoveryStatusError("")', retry_logout)

        self.assertIn('setRecoveryStatusError("");\n    const refreshAuth = async () => {', self.app)
        self.assertIn('if (active && authenticated) setRecoveryStatusError("");', self.app)

    def test_local_recovery_cancel_requires_live_core_before_clearing_tracking(self):
        self.assertIn('coreStatus === "ready" && pendingRecovery && !pendingLogout', self.app)
        start = self.tauri_main.index("async fn owner_cancel_recovery")
        end = self.tauri_main.index("\n}", start)
        command = self.tauri_main[start:end]
        self.assertIn("cancel_owner_recovery_tracking(&state)", command)
        helper_start = self.tauri_main.index("fn cancel_owner_recovery_tracking")
        helper_end = self.tauri_main.index("\n}", helper_start)
        helper = self.tauri_main[helper_start:helper_end]
        self.assertLess(helper.index("ensure_core_ready"), helper.index("clear_owner_recovery_id"))

    def test_both_recovery_marker_reads_use_the_recursion_safe_decoder(self):
        self.assertIn("except (TypeError, ValueError, RecursionError)", self.identity)
        self.assertEqual(self.identity.count("_decode_recovery_failure_marker("), 3)

    def test_definitive_recovery_rejection_clears_durable_tracking(self):
        start = self.tauri_main.index("async fn owner_recover_sessions")
        rejected = self.tauri_main.index("if response.status == 401", start)
        end = self.tauri_main.index("if response.status != 200", rejected)
        self.assertIn("clear_rejected_owner_recovery(&state)?", self.tauri_main[rejected:end])




if __name__ == "__main__":
    unittest.main()

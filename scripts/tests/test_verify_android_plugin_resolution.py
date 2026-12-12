import tempfile
import unittest
from pathlib import Path
from scripts.verify_android_plugin_resolution import verify_settings, verify_settings_text

_VALID = """
pluginManagement {
    resolutionStrategy {
        eachPlugin {
            if (requested.id.id == "org.jetbrains.kotlin.android") {
                useModule("org.jetbrains.kotlin:kotlin-gradle-plugin:\x24{requested.version}")
            }
        }
    }
    repositories { google() }
}
"""

class AndroidPluginResolutionTests(unittest.TestCase):
    def test_version_preserving_direct_module_mapping_passes(self):
        verify_settings_text(_VALID)

    def test_missing_mapping_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "missing"):
            verify_settings_text("pluginManagement { repositories { google() } }")

    def test_wrong_module_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "must use"):
            verify_settings_text(_VALID.replace("kotlin-gradle-plugin", "kotlin-android-plugin"))

    def test_hardcoded_version_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "must use"):
            verify_settings_text(_VALID.replace("\x24{requested.version}", "2.0.21"))

    def test_single_quoted_interpolation_fails_closed(self):
        content = _VALID.replace(
            '"org.jetbrains.kotlin:kotlin-gradle-plugin:\x24{requested.version}"',
            "'org.jetbrains.kotlin:kotlin-gradle-plugin:\x24{requested.version}'")
        with self.assertRaisesRegex(ValueError, "must use"):
            verify_settings_text(content)

    def test_commented_out_mapping_fails_closed(self):
        content = _VALID.replace(
            'useModule("org.jetbrains.kotlin:kotlin-gradle-plugin:\x24{requested.version}")',
            '// useModule("org.jetbrains.kotlin:kotlin-gradle-plugin:\x24{requested.version}")')
        with self.assertRaisesRegex(ValueError, "must use"):
            verify_settings_text(content)

    def test_mapping_outside_kotlin_rule_fails_closed(self):
        content = _VALID.replace(
            '                useModule("org.jetbrains.kotlin:kotlin-gradle-plugin:\x24{requested.version}")\n'
            '            }\n        }',
            '            }\n'
            '            useModule("org.jetbrains.kotlin:kotlin-gradle-plugin:\x24{requested.version}")\n'
            '        }',
        )
        if content == _VALID:
            raise AssertionError("test fixture did not move useModule outside the Kotlin rule")
        with self.assertRaisesRegex(ValueError, "must use"):
            verify_settings_text(content)

    def test_missing_settings_file_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "missing"):
                verify_settings(Path(directory) / "settings.gradle")

if __name__ == "__main__":
    unittest.main()

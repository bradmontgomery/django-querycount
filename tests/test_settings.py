from django.test import SimpleTestCase, override_settings

from querycount.qc_settings import DEFAULTS, QC_SETTINGS, _process_settings, build_settings


class BuildSettingsTests(SimpleTestCase):
    def test_defaults(self):
        self.assertEqual(build_settings({}), DEFAULTS)

    def test_defaults_are_not_shared(self):
        built = build_settings({})
        built["IGNORE_SQL_PATTERNS"].append("x")
        self.assertEqual(DEFAULTS["IGNORE_SQL_PATTERNS"], [])

    def test_plain_overrides(self):
        built = build_settings(
            {
                "IGNORE_REQUEST_PATTERNS": [r"^/admin/"],
                "IGNORE_SQL_PATTERNS": ["silk_"],
                "RESPONSE_HEADER": None,
            }
        )
        self.assertEqual(built["IGNORE_REQUEST_PATTERNS"], [r"^/admin/"])
        self.assertEqual(built["IGNORE_SQL_PATTERNS"], ["silk_"])
        self.assertIsNone(built["RESPONSE_HEADER"])

    def test_partial_thresholds_merge_with_defaults(self):
        built = build_settings({"THRESHOLDS": {"HIGH": 10}})
        self.assertEqual(built["THRESHOLDS"], {**DEFAULTS["THRESHOLDS"], "HIGH": 10})

    def test_display_duplicates_is_coerced_to_int(self):
        self.assertEqual(build_settings({"DISPLAY_DUPLICATES": "5"})["DISPLAY_DUPLICATES"], 5)
        self.assertIsNone(build_settings({"DISPLAY_DUPLICATES": None})["DISPLAY_DUPLICATES"])

    def test_removed_ignore_patterns_setting_is_ignored(self):
        built = build_settings({"IGNORE_PATTERNS": [r"^/admin/"]})
        self.assertNotIn("IGNORE_PATTERNS", built)
        self.assertEqual(built["IGNORE_REQUEST_PATTERNS"], [])


class SettingsSignalTests(SimpleTestCase):
    def test_override_is_applied_and_reset(self):
        with override_settings(QUERYCOUNT={"RESPONSE_HEADER": "X-Q"}):
            self.assertEqual(QC_SETTINGS["RESPONSE_HEADER"], "X-Q")
        self.assertEqual(QC_SETTINGS["RESPONSE_HEADER"], DEFAULTS["RESPONSE_HEADER"])

    @override_settings(QUERYCOUNT_THRESHOLDS={"MEDIUM": 1, "HIGH": 2})
    def test_removed_querycount_thresholds_setting_is_ignored(self):
        _process_settings()
        self.assertEqual(QC_SETTINGS["THRESHOLDS"], DEFAULTS["THRESHOLDS"])

    def test_other_settings_changes_are_ignored(self):
        with override_settings(QUERYCOUNT={"RESPONSE_HEADER": "X-Q"}):
            _process_settings(setting="DEBUG")
            self.assertEqual(QC_SETTINGS["RESPONSE_HEADER"], "X-Q")

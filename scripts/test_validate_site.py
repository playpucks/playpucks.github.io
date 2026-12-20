#!/usr/bin/env python3
"""Unit tests for scripts/validate_site.py."""

from __future__ import annotations

from pathlib import Path
import shutil
import tempfile
import unittest

from validate_site import (
    GOOGLE_ADMOB_CERT_ID,
    GOOGLE_TEST_PUB_ID,
    main,
    validate_app_ads,
    validate_html_files,
    validate_site,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_PUB_ID = "pub-1234567890123456"
OTHER_PUB_ID = "pub-9999999999999999"


class ValidateAppAdsTests(unittest.TestCase):
    def _make_site(self, app_ads_content: str) -> Path:
        tmp = Path(tempfile.mkdtemp(prefix="playpucks-site-test-"))
        self.addCleanup(shutil.rmtree, tmp)
        shutil.copy2(REPO_ROOT / "index.html", tmp / "index.html")
        shutil.copy2(REPO_ROOT / "privacy.html", tmp / "privacy.html")
        (tmp / "app-ads.txt").write_text(app_ads_content, encoding="utf-8")
        return tmp

    def test_empty_file_fails(self) -> None:
        site = self._make_site("")
        errors = validate_app_ads(site)
        self.assertTrue(errors)
        self.assertTrue(any("at least one valid authorized seller record" in e for e in errors))
        self.assertEqual(main(["--root", str(site)]), 1)

    def test_comment_only_file_fails(self) -> None:
        site = self._make_site("# Only comments here\n\n# No records\n")
        errors = validate_app_ads(site)
        self.assertTrue(errors)
        self.assertTrue(any("at least one valid authorized seller record" in e for e in errors))

    def test_placeholder_publisher_fails(self) -> None:
        site = self._make_site(
            f"google.com, pub-XXXXXXXXXXXXXXXX, DIRECT, {GOOGLE_ADMOB_CERT_ID}\n"
        )
        errors = validate_app_ads(site)
        self.assertEqual(len(errors), 1)
        self.assertIn("unreplaced placeholder publisher ID 'pub-XXXXXXXXXXXXXXXX'", errors[0])
        self.assertEqual(main(["--root", str(site)]), 1)

    def test_short_placeholder_pub_xxxx_fails(self) -> None:
        site = self._make_site(
            f"google.com, pub-XXXX, DIRECT, {GOOGLE_ADMOB_CERT_ID}\n"
        )
        errors = validate_app_ads(site)
        self.assertEqual(len(errors), 1)
        self.assertIn("unreplaced placeholder publisher ID 'pub-XXXX'", errors[0])

    def test_wrong_publisher_mismatch_fails(self) -> None:
        site = self._make_site(
            f"google.com, {OTHER_PUB_ID}, DIRECT, {GOOGLE_ADMOB_CERT_ID}\n"
        )
        errors = validate_app_ads(site, expected_publisher=SAMPLE_PUB_ID)
        self.assertEqual(len(errors), 1)
        self.assertIn(f"expected Google AdMob publisher ID '{SAMPLE_PUB_ID}' not found", errors[0])
        self.assertIn(OTHER_PUB_ID, errors[0])
        self.assertEqual(
            main(["--root", str(site), "--expected-publisher", SAMPLE_PUB_ID]), 1
        )

    def test_wrong_publisher_malformed_google_id_fails(self) -> None:
        site = self._make_site(
            f"google.com, pub-12345, DIRECT, {GOOGLE_ADMOB_CERT_ID}\n"
        )
        errors = validate_app_ads(site)
        self.assertEqual(len(errors), 1)
        self.assertIn("invalid Google AdMob publisher ID 'pub-12345'", errors[0])

    def test_wrong_publisher_demo_test_id_fails(self) -> None:
        site = self._make_site(
            f"google.com, {GOOGLE_TEST_PUB_ID}, DIRECT, {GOOGLE_ADMOB_CERT_ID}\n"
        )
        errors = validate_app_ads(site)
        self.assertEqual(len(errors), 1)
        self.assertIn("demo/test publisher ID", errors[0])

    def test_wrong_google_cert_id_fails(self) -> None:
        site = self._make_site(f"google.com, {SAMPLE_PUB_ID}, DIRECT, deadbeef\n")
        errors = validate_app_ads(site)
        self.assertEqual(len(errors), 1)
        self.assertIn(GOOGLE_ADMOB_CERT_ID, errors[0])

    def test_missing_google_direct_record_fails(self) -> None:
        site = self._make_site("adnetwork.example.net, 12345, DIRECT\n")
        errors = validate_app_ads(site)
        self.assertEqual(len(errors), 1)
        self.assertIn("must contain at least one valid Google AdMob record", errors[0])

    def test_invalid_expected_publisher_fails_closed(self) -> None:
        site = self._make_site(
            f"google.com, {SAMPLE_PUB_ID}, DIRECT, {GOOGLE_ADMOB_CERT_ID}\n"
        )
        self.assertTrue(validate_app_ads(site, expected_publisher="pub-XXXX"))
        self.assertTrue(validate_app_ads(site, expected_publisher=GOOGLE_TEST_PUB_ID))

    def test_valid_record_passes(self) -> None:
        site = self._make_site(
            f"# Authorized AdMob seller\ngoogle.com, {SAMPLE_PUB_ID}, DIRECT, {GOOGLE_ADMOB_CERT_ID}\n"
        )
        self.assertEqual(validate_site(site), [])
        self.assertEqual(validate_site(site, expected_publisher=SAMPLE_PUB_ID), [])
        self.assertEqual(main(["--root", str(site)]), 0)
        self.assertEqual(
            main(["--root", str(site), "--expected-publisher", SAMPLE_PUB_ID]), 0
        )

    def test_valid_record_crlf_passes(self) -> None:
        site = self._make_site(
            f"google.com, {SAMPLE_PUB_ID}, DIRECT, {GOOGLE_ADMOB_CERT_ID}\r\n"
        )
        self.assertEqual(validate_site(site, expected_publisher=SAMPLE_PUB_ID), [])

    def test_current_repo_html_passes_and_app_ads_still_flags_placeholder(self) -> None:
        self.assertEqual(validate_html_files(REPO_ROOT), [])
        errors = validate_site(REPO_ROOT)
        self.assertEqual(len(errors), 1)
        self.assertIn("app-ads.txt:3", errors[0])
        self.assertIn("pub-XXXXXXXXXXXXXXXX", errors[0])


if __name__ == "__main__":
    unittest.main()

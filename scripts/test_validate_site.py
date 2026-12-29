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


class ValidateSiteTests(unittest.TestCase):
    def _make_site(self, app_ads_content: str) -> Path:
        tmp = Path(tempfile.mkdtemp(prefix="playpucks-site-test-"))
        self.addCleanup(shutil.rmtree, tmp)
        for rel in ("index.html", "privacy.html", "support.html", "styles.css"):
            shutil.copy2(REPO_ROOT / rel, tmp / rel)
        (tmp / "share").mkdir()
        shutil.copy2(REPO_ROOT / "share" / "index.html", tmp / "share" / "index.html")
        shutil.copytree(REPO_ROOT / "assets", tmp / "assets")
        (tmp / "app-ads.txt").write_text(app_ads_content, encoding="utf-8")
        return tmp

    def test_empty_app_ads_fails(self) -> None:
        site = self._make_site("")
        errors, _ = validate_app_ads(site)
        self.assertTrue(errors)
        self.assertTrue(any("at least one valid authorized seller record" in e for e in errors))
        self.assertEqual(main(["--root", str(site)]), 1)

    def test_comment_only_app_ads_fails(self) -> None:
        site = self._make_site("# Only comments here\n\n# No records\n")
        errors, _ = validate_app_ads(site)
        self.assertTrue(errors)
        self.assertTrue(any("at least one valid authorized seller record" in e for e in errors))

    def test_placeholder_publisher_warns_by_default_and_fails_in_strict_mode(self) -> None:
        site = self._make_site(
            f"google.com, pub-XXXXXXXXXXXXXXXX, DIRECT, {GOOGLE_ADMOB_CERT_ID}\n"
        )
        errors, warnings = validate_app_ads(site)
        self.assertEqual(errors, [])
        self.assertEqual(len(warnings), 1)
        self.assertIn("unreplaced placeholder publisher ID 'pub-XXXXXXXXXXXXXXXX'", warnings[0])
        self.assertEqual(main(["--root", str(site)]), 0)

        strict_errors, strict_warnings = validate_app_ads(site, strict_placeholders=True)
        self.assertEqual(strict_warnings, [])
        self.assertEqual(len(strict_errors), 1)
        self.assertIn("unreplaced placeholder publisher ID 'pub-XXXXXXXXXXXXXXXX'", strict_errors[0])
        self.assertEqual(main(["--root", str(site), "--strict-app-ads"]), 1)

    def test_short_placeholder_pub_xxxx_fails_strict(self) -> None:
        site = self._make_site(
            f"google.com, pub-XXXX, DIRECT, {GOOGLE_ADMOB_CERT_ID}\n"
        )
        errors, _ = validate_app_ads(site, strict_placeholders=True)
        self.assertEqual(len(errors), 1)
        self.assertIn("unreplaced placeholder publisher ID 'pub-XXXX'", errors[0])

    def test_wrong_publisher_mismatch_fails(self) -> None:
        site = self._make_site(
            f"google.com, {OTHER_PUB_ID}, DIRECT, {GOOGLE_ADMOB_CERT_ID}\n"
        )
        errors, _ = validate_app_ads(site, expected_publisher=SAMPLE_PUB_ID)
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
        errors, _ = validate_app_ads(site)
        self.assertEqual(len(errors), 1)
        self.assertIn("invalid Google AdMob publisher ID 'pub-12345'", errors[0])

    def test_wrong_publisher_demo_test_id_fails(self) -> None:
        site = self._make_site(
            f"google.com, {GOOGLE_TEST_PUB_ID}, DIRECT, {GOOGLE_ADMOB_CERT_ID}\n"
        )
        errors, _ = validate_app_ads(site)
        self.assertEqual(len(errors), 1)
        self.assertIn("demo/test publisher ID", errors[0])

    def test_wrong_google_cert_id_fails(self) -> None:
        site = self._make_site(f"google.com, {SAMPLE_PUB_ID}, DIRECT, deadbeef\n")
        errors, _ = validate_app_ads(site)
        self.assertEqual(len(errors), 1)
        self.assertIn(GOOGLE_ADMOB_CERT_ID, errors[0])

    def test_missing_google_direct_record_fails(self) -> None:
        site = self._make_site("adnetwork.example.net, 12345, DIRECT\n")
        errors, _ = validate_app_ads(site)
        self.assertEqual(len(errors), 1)
        self.assertIn("must contain at least one valid Google AdMob record", errors[0])

    def test_invalid_expected_publisher_fails_closed(self) -> None:
        site = self._make_site(
            f"google.com, {SAMPLE_PUB_ID}, DIRECT, {GOOGLE_ADMOB_CERT_ID}\n"
        )
        self.assertTrue(validate_app_ads(site, expected_publisher="pub-XXXX")[0])
        self.assertTrue(validate_app_ads(site, expected_publisher=GOOGLE_TEST_PUB_ID)[0])

    def test_valid_record_passes_with_zero_warnings(self) -> None:
        site = self._make_site(
            f"# Authorized AdMob seller\ngoogle.com, {SAMPLE_PUB_ID}, DIRECT, {GOOGLE_ADMOB_CERT_ID}\n"
        )
        self.assertEqual(validate_site(site), ([], []))
        self.assertEqual(validate_site(site, expected_publisher=SAMPLE_PUB_ID), ([], []))
        self.assertEqual(main(["--root", str(site)]), 0)
        self.assertEqual(main(["--root", str(site), "--strict-app-ads"]), 0)
        self.assertEqual(
            main(["--root", str(site), "--expected-publisher", SAMPLE_PUB_ID]), 0
        )

    def test_valid_record_crlf_passes(self) -> None:
        site = self._make_site(
            f"google.com, {SAMPLE_PUB_ID}, DIRECT, {GOOGLE_ADMOB_CERT_ID}\r\n"
        )
        self.assertEqual(validate_site(site, expected_publisher=SAMPLE_PUB_ID), ([], []))

    def test_a11y_checks_catch_raw_url_link_and_nested_footer(self) -> None:
        site = self._make_site(
            f"google.com, {SAMPLE_PUB_ID}, DIRECT, {GOOGLE_ADMOB_CERT_ID}\n"
        )
        bad_html = site / "bad.html"
        bad_html.write_text(
            '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<title>Bad</title><link rel="stylesheet" href="./styles.css"></head>'
            '<body><header></header><main><h1>Title</h1><h3>Skipped</h3>'
            '<a href="https://example.com">https://example.com</a>'
            '<footer></footer></main></body></html>',
            encoding="utf-8",
        )
        errors = validate_html_files(site)
        self.assertTrue(any("skipped heading level" in e for e in errors))
        self.assertTrue(any("descriptive link text" in e for e in errors))
        self.assertTrue(any("not nested inside <main>" in e for e in errors))

    def test_current_repo_html_passes_and_app_ads_warns_placeholder(self) -> None:
        self.assertEqual(validate_html_files(REPO_ROOT), [])
        errors, warnings = validate_site(REPO_ROOT)
        self.assertEqual(errors, [])
        self.assertEqual(len(warnings), 1)
        self.assertIn("app-ads.txt:3", warnings[0])
        self.assertIn("pub-XXXXXXXXXXXXXXXX", warnings[0])

        strict_errors, _ = validate_site(REPO_ROOT, strict_placeholders=True)
        self.assertEqual(len(strict_errors), 1)
        self.assertIn("app-ads.txt:3", strict_errors[0])


if __name__ == "__main__":
    unittest.main()

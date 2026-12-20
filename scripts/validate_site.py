#!/usr/bin/env python3
"""Validate static site HTML files, relative links, and app-ads.txt."""

from __future__ import annotations

import argparse
from html.parser import HTMLParser
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

VOID_ELEMENTS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)

REQUIRED_FILES = ("index.html", "privacy.html", "app-ads.txt")

DOMAIN_RE = re.compile(
    r"^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+$",
    re.IGNORECASE,
)
GOOGLE_PUB_ID_RE = re.compile(r"^pub-\d{16}$")
GOOGLE_ADMOB_CERT_ID = "f08c47fec0942fa0"
GOOGLE_TEST_PUB_ID = "pub-3940256099942544"
GENERIC_PUB_ID_RE = re.compile(r"^[A-Za-z0-9._-]+$")
CERT_ID_RE = re.compile(r"^[A-Za-z0-9]+$")
PLACEHOLDER_RE = re.compile(
    r"(?:pub-x+|xxxx+|todo|placeholder|replace[_-]?me|changeme|your[_-]|example)",
    re.IGNORECASE,
)
APP_ADS_VARIABLES = frozenset(
    {
        "CONTACT",
        "SUBDOMAIN",
        "OWNERDOMAIN",
        "MANAGERDOMAIN",
        "INVENTORYPARTNERDOMAIN",
    }
)


class SiteHTMLParser(HTMLParser):
    """Strict HTML5 structure and link collector."""

    def __init__(self, rel_path: str) -> None:
        super().__init__(convert_charrefs=True)
        self.rel_path = rel_path
        self.errors: list[str] = []
        self.stack: list[tuple[str, int]] = []
        self.has_doctype = False
        self.seen_tags: set[str] = set()
        self.has_charset_meta = False
        self.in_title = False
        self.title_chunks: list[str] = []
        self.ids: dict[str, int] = {}
        self.links: list[tuple[int, str, str]] = []

    def _error(self, line: int, message: str) -> None:
        self.errors.append(f"{self.rel_path}:{line}: {message}")

    def handle_decl(self, decl: str) -> None:
        if decl.strip().lower() == "doctype html":
            self.has_doctype = True

    def _record_attributes(
        self, tag: str, attrs: list[tuple[str, str | None]], line: int
    ) -> None:
        attr_map: dict[str, str | None] = {}
        for name, value in attrs:
            lower_name = name.lower()
            attr_map[lower_name] = value
            if lower_name == "id" and value is not None:
                if value in self.ids:
                    self._error(
                        line,
                        f"duplicate id '{value}' (first defined on line {self.ids[value]})",
                    )
                else:
                    self.ids[value] = line

        if tag == "meta" and attr_map.get("charset"):
            self.has_charset_meta = True

        if tag in {"a", "link"} and "href" in attr_map:
            self.links.append((line, "href", attr_map["href"] or ""))
        if tag in {"img", "script", "source"} and "src" in attr_map:
            self.links.append((line, "src", attr_map["src"] or ""))

    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        line, _ = self.getpos()
        lower_tag = tag.lower()
        self.seen_tags.add(lower_tag)
        self._record_attributes(lower_tag, attrs, line)

        if lower_tag == "title":
            self.in_title = True

        if lower_tag not in VOID_ELEMENTS:
            self.stack.append((lower_tag, line))

    def handle_startendtag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        line, _ = self.getpos()
        lower_tag = tag.lower()
        self.seen_tags.add(lower_tag)
        self._record_attributes(lower_tag, attrs, line)
        if lower_tag not in VOID_ELEMENTS:
            self._error(
                line, f"non-void element <{lower_tag} /> should not be self-closing"
            )

    def handle_endtag(self, tag: str) -> None:
        line, _ = self.getpos()
        lower_tag = tag.lower()
        if lower_tag == "title":
            self.in_title = False
        if lower_tag in VOID_ELEMENTS:
            self._error(line, f"void element <{lower_tag}> must not have a closing tag")
            return
        if not self.stack:
            self._error(
                line, f"unexpected closing tag </{lower_tag}> with no matching open tag"
            )
            return
        open_tag, open_line = self.stack[-1]
        if open_tag == lower_tag:
            self.stack.pop()
            return
        # Check if the tag was opened earlier to provide an accurate mismatch message.
        for idx in range(len(self.stack) - 1, -1, -1):
            if self.stack[idx][0] == lower_tag:
                unclosed = ", ".join(
                    f"<{t}> (line {ln})" for t, ln in self.stack[idx + 1 :]
                )
                self._error(
                    line,
                    f"closing tag </{lower_tag}> reached before closing {unclosed}",
                )
                del self.stack[idx:]
                return
        self._error(
            line,
            f"mismatched closing tag </{lower_tag}> (currently inside <{open_tag}> opened on line {open_line})",
        )

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_chunks.append(data)

    def finalize(self) -> None:
        if not self.has_doctype:
            self._error(1, "missing required <!DOCTYPE html> declaration")
        for required_tag in ("html", "head", "body", "title"):
            if required_tag not in self.seen_tags:
                self._error(1, f"missing required <{required_tag}> element")
        if "title" in self.seen_tags and not "".join(self.title_chunks).strip():
            self._error(1, "<title> element must not be empty")
        if not self.has_charset_meta:
            self._error(1, 'missing <meta charset="..."> declaration')
        for open_tag, open_line in reversed(self.stack):
            self._error(open_line, f"unclosed <{open_tag}> element")


def validate_html_files(root: Path) -> list[str]:
    """Validate HTML structure and links for all HTML files in root."""
    errors: list[str] = []
    html_files = sorted(root.glob("*.html"))
    parsers: dict[Path, SiteHTMLParser] = {}

    for html_path in html_files:
        rel_path = html_path.relative_to(root).as_posix()
        content = html_path.read_text(encoding="utf-8")
        parser = SiteHTMLParser(rel_path)
        parser.feed(content)
        parser.close()
        parser.finalize()
        errors.extend(parser.errors)
        parsers[html_path.resolve()] = parser

    resolved_root = root.resolve()

    for html_path in html_files:
        rel_path = html_path.relative_to(root).as_posix()
        parser = parsers[html_path.resolve()]
        for line, attr_name, raw_target in parser.links:
            target = raw_target.strip()
            if not target:
                errors.append(f"{rel_path}:{line}: empty {attr_name} attribute")
                continue

            parts = urlsplit(target)
            scheme = parts.scheme.lower()

            if scheme in {"http", "https"}:
                if not parts.netloc:
                    errors.append(
                        f"{rel_path}:{line}: invalid external URL '{target}' in {attr_name}"
                    )
                continue

            if scheme == "mailto":
                if "@" not in parts.path or not parts.path.strip():
                    errors.append(
                        f"{rel_path}:{line}: invalid mailto link '{target}' in {attr_name}"
                    )
                continue

            if scheme:
                errors.append(
                    f"{rel_path}:{line}: unsupported URI scheme '{scheme}' in {attr_name}='{target}'"
                )
                continue

            # Relative URL or same-document fragment.
            if parts.path:
                candidate = (html_path.parent / parts.path).resolve()
                try:
                    candidate.relative_to(resolved_root)
                except ValueError:
                    errors.append(
                        f"{rel_path}:{line}: relative link '{target}' escapes site root"
                    )
                    continue
                if not candidate.exists():
                    errors.append(
                        f"{rel_path}:{line}: broken relative link '{target}' (file not found)"
                    )
                    continue
                target_doc = candidate
            else:
                target_doc = html_path.resolve()

            if parts.fragment and target_doc in parsers:
                if parts.fragment not in parsers[target_doc].ids:
                    errors.append(
                        f"{rel_path}:{line}: broken fragment link '{target}' (id '#{parts.fragment}' not found)"
                    )

    return errors


def validate_app_ads(
    root: Path, expected_publisher: str | None = None
) -> list[str]:
    """Validate app-ads.txt according to IAB Tech Lab syntax and AdMob rules."""
    errors: list[str] = []

    normalized_expected: str | None = None
    if expected_publisher is not None:
        normalized_expected = expected_publisher.strip()
        if (
            not normalized_expected
            or PLACEHOLDER_RE.search(normalized_expected)
            or not GOOGLE_PUB_ID_RE.match(normalized_expected)
        ):
            return [
                f"app-ads.txt:1: invalid expected Google AdMob publisher ID '{expected_publisher}' (expected pub-<16 digits>)"
            ]
        if normalized_expected == GOOGLE_TEST_PUB_ID:
            return [
                f"app-ads.txt:1: expected publisher ID '{normalized_expected}' must not be the Google AdMob demo/test publisher ID"
            ]

    app_ads_path = root / "app-ads.txt"
    if not app_ads_path.is_file():
        return ["app-ads.txt:1: required file app-ads.txt is missing"]

    lines = app_ads_path.read_text(encoding="utf-8").splitlines()
    data_record_count = 0
    valid_google_publishers: set[str] = set()

    for line_no, raw_line in enumerate(lines, start=1):
        # Strip inline or full-line comments per IAB app-ads.txt spec.
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue

        # Handle IAB variable lines (e.g., CONTACT=..., OWNERDOMAIN=...).
        if "=" in line and "," not in line:
            key, value = (part.strip() for part in line.split("=", 1))
            if key.upper() not in APP_ADS_VARIABLES:
                errors.append(
                    f"app-ads.txt:{line_no}: unrecognized variable '{key}'"
                )
            elif not value:
                errors.append(
                    f"app-ads.txt:{line_no}: variable '{key}' must have a non-empty value"
                )
            elif PLACEHOLDER_RE.search(value):
                errors.append(
                    f"app-ads.txt:{line_no}: placeholder value '{value}' is not allowed"
                )
            continue

        fields = [field.strip() for field in line.split(",")]
        if len(fields) not in (3, 4):
            errors.append(
                f"app-ads.txt:{line_no}: expected 3 or 4 comma-separated fields, found {len(fields)}"
            )
            continue

        domain, pub_id, relationship = fields[0], fields[1], fields[2]
        cert_id = fields[3] if len(fields) == 4 else ""
        record_valid = True

        if not DOMAIN_RE.match(domain):
            errors.append(
                f"app-ads.txt:{line_no}: invalid advertising system domain '{domain}'"
            )
            record_valid = False

        if not pub_id:
            errors.append(
                f"app-ads.txt:{line_no}: publisher account ID must not be empty"
            )
            record_valid = False
        elif PLACEHOLDER_RE.search(pub_id):
            errors.append(
                f"app-ads.txt:{line_no}: unreplaced placeholder publisher ID '{pub_id}'"
            )
            record_valid = False
        elif domain.lower() == "google.com":
            if not GOOGLE_PUB_ID_RE.match(pub_id):
                errors.append(
                    f"app-ads.txt:{line_no}: invalid Google AdMob publisher ID '{pub_id}' (expected pub-<16 digits>)"
                )
                record_valid = False
            elif pub_id == GOOGLE_TEST_PUB_ID:
                errors.append(
                    f"app-ads.txt:{line_no}: Google AdMob demo/test publisher ID '{pub_id}' is not allowed"
                )
                record_valid = False
        elif not GENERIC_PUB_ID_RE.match(pub_id):
            errors.append(
                f"app-ads.txt:{line_no}: invalid publisher account ID '{pub_id}'"
            )
            record_valid = False

        if relationship.upper() not in {"DIRECT", "RESELLER"}:
            errors.append(
                f"app-ads.txt:{line_no}: invalid relationship '{relationship}' (expected DIRECT or RESELLER)"
            )
            record_valid = False

        if len(fields) == 4:
            if not cert_id or not CERT_ID_RE.match(cert_id):
                errors.append(
                    f"app-ads.txt:{line_no}: invalid certification authority ID '{cert_id}'"
                )
                record_valid = False
            elif PLACEHOLDER_RE.search(cert_id):
                errors.append(
                    f"app-ads.txt:{line_no}: placeholder certification authority ID '{cert_id}'"
                )
                record_valid = False

        if (
            record_valid
            and domain.lower() == "google.com"
            and relationship.upper() == "DIRECT"
        ):
            if cert_id.lower() == GOOGLE_ADMOB_CERT_ID:
                valid_google_publishers.add(pub_id)
            else:
                errors.append(
                    f"app-ads.txt:{line_no}: Google AdMob DIRECT record must use certification authority ID '{GOOGLE_ADMOB_CERT_ID}' (found '{cert_id or '<missing>'}')"
                )

        data_record_count += 1

    if data_record_count == 0:
        errors.append(
            "app-ads.txt:1: must contain at least one valid authorized seller record"
        )
    elif not valid_google_publishers and not errors:
        errors.append(
            f"app-ads.txt:1: must contain at least one valid Google AdMob record matching 'google.com, pub-<16 digits>, DIRECT, {GOOGLE_ADMOB_CERT_ID}'"
        )
    elif (
        normalized_expected is not None
        and valid_google_publishers
        and normalized_expected not in valid_google_publishers
    ):
        found = ", ".join(sorted(valid_google_publishers))
        errors.append(
            f"app-ads.txt:1: expected Google AdMob publisher ID '{normalized_expected}' not found (found: {found})"
        )

    return errors


def validate_site(
    root: Path, expected_publisher: str | None = None
) -> list[str]:
    """Run all static site validations against root."""
    errors: list[str] = []
    for required in REQUIRED_FILES:
        if not (root / required).is_file():
            errors.append(f"{required}:1: required file '{required}' is missing")

    errors.extend(validate_html_files(root))
    errors.extend(validate_app_ads(root, expected_publisher=expected_publisher))
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate Pucks static site HTML, links, and app-ads.txt."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Path to the site root directory (defaults to repository root).",
    )
    parser.add_argument(
        "--expected-publisher",
        default=None,
        help="Optional expected Google AdMob publisher ID (pub-<16 digits>) that must be authorized in app-ads.txt.",
    )
    args = parser.parse_args(argv)

    root = args.root.resolve()
    errors = validate_site(root, expected_publisher=args.expected_publisher)
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        print(f"Validation failed with {len(errors)} error(s).", file=sys.stderr)
        return 1

    print(f"Validation passed for {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

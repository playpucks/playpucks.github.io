#!/usr/bin/env python3
"""Validate static site HTML5 structure, WCAG 2.2 baseline, links, and app-ads.txt."""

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

REQUIRED_FILES = (
    "index.html",
    "privacy.html",
    "support.html",
    "share/index.html",
    "styles.css",
    "app-ads.txt",
)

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
RAW_URL_TEXT_RE = re.compile(r"^https?://\S+$", re.IGNORECASE)
HEADING_RE = re.compile(r"^h([1-6])$")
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
    """Strict HTML5 structure, WCAG 2.2 baseline, and link collector."""

    def __init__(self, rel_path: str) -> None:
        super().__init__(convert_charrefs=True)
        self.rel_path = rel_path
        self.errors: list[str] = []
        self.stack: list[tuple[str, int]] = []
        self.has_doctype = False
        self.seen_tags: set[str] = set()
        self.has_html_lang = False
        self.has_charset_meta = False
        self.has_viewport_meta = False
        self.links_shared_styles = False
        self.in_title = False
        self.title_chunks: list[str] = []
        self.ids: dict[str, int] = {}
        self.links: list[tuple[int, str, str]] = []
        self.headings: list[tuple[int, int]] = []
        self.anchor_stack: list[tuple[int, list[str]]] = []

    def _error(self, line: int, message: str) -> None:
        self.errors.append(f"{self.rel_path}:{line}: {message}")

    def _inside_tag(self, tag_name: str) -> bool:
        return any(open_tag == tag_name for open_tag, _ in self.stack)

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

        if tag == "html" and attr_map.get("lang") and attr_map["lang"].strip():
            self.has_html_lang = True

        if tag == "meta":
            if attr_map.get("charset"):
                self.has_charset_meta = True
            if (attr_map.get("name") or "").lower() == "viewport" and attr_map.get("content"):
                self.has_viewport_meta = True

        if tag == "link":
            href = (attr_map.get("href") or "").strip()
            rel = (attr_map.get("rel") or "").lower().split()
            if "stylesheet" in rel and href.endswith("styles.css"):
                self.links_shared_styles = True

        if tag == "img" and "alt" not in attr_map:
            self._error(line, "<img> element is missing required alt attribute")

        if tag in {"header", "footer"} and self._inside_tag("main"):
            self._error(
                line,
                f"<{tag}> landmark should be a top-level sibling of <main>, not nested inside <main>",
            )

        heading_match = HEADING_RE.match(tag)
        if heading_match:
            self.headings.append((line, int(heading_match.group(1))))

        if tag in {"a", "link"} and "href" in attr_map:
            self.links.append((line, "href", attr_map["href"] or ""))
        if tag in {"img", "script", "source"} and "src" in attr_map:
            self.links.append((line, "src", attr_map["src"] or ""))
        if tag == "video" and "poster" in attr_map:
            self.links.append((line, "poster", attr_map["poster"] or ""))

    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        line, _ = self.getpos()
        lower_tag = tag.lower()
        self.seen_tags.add(lower_tag)
        self._record_attributes(lower_tag, attrs, line)

        if lower_tag == "title":
            self.in_title = True
        if lower_tag == "a":
            self.anchor_stack.append((line, []))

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
        if lower_tag == "a" and self.anchor_stack:
            a_line, chunks = self.anchor_stack.pop()
            link_text = " ".join("".join(chunks).split())
            if RAW_URL_TEXT_RE.match(link_text):
                self._error(
                    a_line,
                    f"use descriptive link text instead of raw URL '{link_text}'",
                )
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
        if self.anchor_stack:
            self.anchor_stack[-1][1].append(data)

    def finalize(self) -> None:
        if not self.has_doctype:
            self._error(1, "missing required <!DOCTYPE html> declaration")
        for required_tag in ("html", "head", "body", "title"):
            if required_tag not in self.seen_tags:
                self._error(1, f"missing required <{required_tag}> element")
        if "html" in self.seen_tags and not self.has_html_lang:
            self._error(1, 'missing lang attribute on <html> element (e.g. lang="en")')
        if "title" in self.seen_tags and not "".join(self.title_chunks).strip():
            self._error(1, "<title> element must not be empty")
        if not self.has_charset_meta:
            self._error(1, 'missing <meta charset="..."> declaration')
        if not self.has_viewport_meta:
            self._error(1, 'missing <meta name="viewport" ...> declaration')
        if not self.links_shared_styles:
            self._error(1, "missing link to shared styles.css stylesheet")

        for landmark in ("header", "main", "footer"):
            if landmark not in self.seen_tags:
                self._error(1, f"missing required HTML5 <{landmark}> landmark")

        h1_count = sum(1 for _, level in self.headings if level == 1)
        if h1_count != 1:
            self._error(1, f"expected exactly 1 <h1> heading, found {h1_count}")

        prev_level = 0
        for h_line, level in self.headings:
            if prev_level and level > prev_level + 1:
                self._error(
                    h_line,
                    f"skipped heading level from <h{prev_level}> to <h{level}>",
                )
            prev_level = level

        for open_tag, open_line in reversed(self.stack):
            self._error(open_line, f"unclosed <{open_tag}> element")


def _discover_html_files(root: Path) -> list[Path]:
    return sorted(
        path
        for path in root.rglob("*.html")
        if not any(part.startswith(".") for part in path.relative_to(root).parts)
    )


def validate_html_files(root: Path) -> list[str]:
    """Validate HTML structure, WCAG 2.2 baseline, and links for all HTML files in root."""
    errors: list[str] = []
    html_files = _discover_html_files(root)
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

            if parts.path:
                candidate = (html_path.parent / parts.path).resolve()
                try:
                    candidate.relative_to(resolved_root)
                except ValueError:
                    errors.append(
                        f"{rel_path}:{line}: relative link '{target}' escapes site root"
                    )
                    continue
                if candidate.is_dir():
                    index_candidate = candidate / "index.html"
                    if not index_candidate.is_file():
                        errors.append(
                            f"{rel_path}:{line}: broken directory link '{target}' (index.html not found)"
                        )
                        continue
                    target_doc = index_candidate.resolve()
                elif not candidate.exists():
                    errors.append(
                        f"{rel_path}:{line}: broken relative link '{target}' (file not found)"
                    )
                    continue
                else:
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
    root: Path,
    expected_publisher: str | None = None,
    strict_placeholders: bool = False,
) -> tuple[list[str], list[str]]:
    """Validate app-ads.txt according to IAB Tech Lab syntax and AdMob rules.

    Returns (errors, warnings). Unreplaced placeholders (such as pub-XXXXXXXXXXXXXXXX)
    produce a warning by default so local HTML/a11y validation can pass before the real
    AdMob Publisher ID is added, or a hard error when strict_placeholders=True or
    expected_publisher is provided.
    """
    errors: list[str] = []
    warnings: list[str] = []
    fail_on_placeholder = strict_placeholders or expected_publisher is not None

    normalized_expected: str | None = None
    if expected_publisher is not None:
        normalized_expected = expected_publisher.strip()
        if (
            not normalized_expected
            or PLACEHOLDER_RE.search(normalized_expected)
            or not GOOGLE_PUB_ID_RE.match(normalized_expected)
        ):
            return (
                [
                    f"app-ads.txt:1: invalid expected Google AdMob publisher ID '{expected_publisher}' (expected pub-<16 digits>)"
                ],
                warnings,
            )
        if normalized_expected == GOOGLE_TEST_PUB_ID:
            return (
                [
                    f"app-ads.txt:1: expected publisher ID '{normalized_expected}' must not be the Google AdMob demo/test publisher ID"
                ],
                warnings,
            )

    app_ads_path = root / "app-ads.txt"
    if not app_ads_path.is_file():
        return (["app-ads.txt:1: required file app-ads.txt is missing"], warnings)

    lines = app_ads_path.read_text(encoding="utf-8").splitlines()
    data_record_count = 0
    valid_google_publishers: set[str] = set()
    saw_google_placeholder = False

    for line_no, raw_line in enumerate(lines, start=1):
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue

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
            msg = (
                f"app-ads.txt:{line_no}: unreplaced placeholder publisher ID '{pub_id}' "
                "(replace with your real 16-digit AdMob pub-XXXXXXXXXXXXXXXX ID before release; "
                "pass --strict-app-ads or --expected-publisher to fail on placeholders)"
            )
            if fail_on_placeholder:
                errors.append(msg)
            else:
                warnings.append(msg)
                if domain.lower() == "google.com" and relationship.upper() == "DIRECT":
                    saw_google_placeholder = True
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
    elif not valid_google_publishers and not saw_google_placeholder and not errors:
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

    return errors, warnings


def validate_site(
    root: Path,
    expected_publisher: str | None = None,
    strict_placeholders: bool = False,
) -> tuple[list[str], list[str]]:
    """Run all static site validations against root. Returns (errors, warnings)."""
    errors: list[str] = []
    for required in REQUIRED_FILES:
        if not (root / required).is_file():
            errors.append(f"{required}:1: required file '{required}' is missing")

    errors.extend(validate_html_files(root))
    app_ads_errors, app_ads_warnings = validate_app_ads(
        root,
        expected_publisher=expected_publisher,
        strict_placeholders=strict_placeholders,
    )
    errors.extend(app_ads_errors)
    return errors, app_ads_warnings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate Pucks static site HTML, accessibility baseline, links, and app-ads.txt."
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
    parser.add_argument(
        "--strict-app-ads",
        action="store_true",
        help="Fail with exit code 1 if app-ads.txt still contains a placeholder publisher ID.",
    )
    args = parser.parse_args(argv)

    root = args.root.resolve()
    errors, warnings = validate_site(
        root,
        expected_publisher=args.expected_publisher,
        strict_placeholders=args.strict_app_ads,
    )
    for warn in warnings:
        print(f"WARNING: {warn}", file=sys.stderr)
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        print(f"Validation failed with {len(errors)} error(s).", file=sys.stderr)
        return 1

    if warnings:
        print(f"Validation passed with {len(warnings)} warning(s) for {root}")
    else:
        print(f"Validation passed for {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

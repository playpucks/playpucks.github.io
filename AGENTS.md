# Agent & Contributor Guide (`playpucks/playpucks.github.io`)

## Repository Role

This repository is the **sole source of truth** for the Pucks static website served at `https://playpucks.github.io/`.

### URLs That Must Stay Stable

Both mobile apps in `playpucks/pucks` and external share/store links depend on these hosted paths:

- `https://playpucks.github.io/` (`index.html` — landing page, inline Tally waitlist, 9:16 gameplay showcase, and `?vs=` / `#vs=` challenge fallback)
- `https://playpucks.github.io/privacy.html` (linked from iOS/macOS and Android Career screens)
- `https://playpucks.github.io/support.html` (Support & FAQ linked from native settings and site footer)
- `https://playpucks.github.io/share/` (`share/index.html` — client-side `#vs=` VS1 challenge and `#ec=` EC1/EC2 fighter DNA fallback)
- `https://playpucks.github.io/app-ads.txt` (verified by Google AdMob at the domain root)

Do not move or rename `index.html`, `privacy.html`, `support.html`, `share/index.html`, `styles.css`, or `app-ads.txt`.

## Local Validation

Run the local site validator and its unit tests before pushing or opening a pull request:

```bash
python3 scripts/validate_site.py
python3 -m unittest discover -s scripts -p 'test_*.py' -v
```

To enforce strict `app-ads.txt` validation (failing if `pub-XXXXXXXXXXXXXXXX` is still a placeholder) or verify a specific production AdMob Publisher ID:

```bash
python3 scripts/validate_site.py --strict-app-ads
python3 scripts/validate_site.py --expected-publisher pub-<your-16-digit-publisher-id>
```

To validate an alternate site directory (such as a local fixture or staging copy):

```bash
python3 scripts/validate_site.py --root /path/to/site
```

The validator checks:

1. **HTML5 structure & WCAG 2.2 baseline (`index.html`, `privacy.html`, `support.html`, `share/index.html`, and any nested `*.html`):** requires `<!DOCTYPE html>`, `<html lang="...">`, balanced tags, `<head>`, `<body>`, non-empty `<title>`, `<meta charset>`, `<meta name="viewport">`, unique `id` attributes, top-level `<header>`/`<main>`/`<footer>` landmarks (not nested inside `<main>`), single `<h1>` with no skipped heading levels, `alt` attributes on `<img>`, descriptive link text (no raw URLs as anchor text), and shared `styles.css`.
2. **Links & assets:** verifies relative links (including directory links like `../`, `href`, `src`, and `poster`) resolve to existing files inside the site root, checks fragment anchors, and validates external `http(s)://` and `mailto:` syntax.
3. **`app-ads.txt`:** validates IAB `app-ads.txt` record syntax and Google AdMob `DIRECT` seller records (`f08c47fec0942fa0`), rejecting demo/test publisher IDs (`pub-3940256099942544`) and flagging unreplaced placeholders (`pub-XXXXXXXXXXXXXXXX`) with a warning by default or a hard failure under `--strict-app-ads` / `--expected-publisher`.

### Manual Release Step for `app-ads.txt`

Do **not** commit a fabricated AdMob publisher ID. Before releasing AdMob ads in production, replace `pub-XXXXXXXXXXXXXXXX` in `app-ads.txt` with your real 16-digit AdMob publisher ID:

```text
google.com, pub-<your-16-digit-publisher-id>, DIRECT, f08c47fec0942fa0
```

Then verify locally with `python3 scripts/validate_site.py --expected-publisher pub-<your-16-digit-publisher-id>`.

## Publishing & CI Guardrail

This repository uses GitHub Pages branch-based publishing directly from `main`. **Do not add or enable any `.github/workflows/` GitHub Actions files.**

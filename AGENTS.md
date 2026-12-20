# Agent & Contributor Guide (`playpucks/playpucks.github.io`)

## Repository Role

This repository is the **sole source of truth** for the Pucks static website served at `https://playpucks.github.io/`.

### URLs That Must Stay Stable

Both mobile apps in `playpucks/pucks` hardcode these hosted paths:

- `https://playpucks.github.io/privacy.html` (linked from iOS/macOS and Android Career screens)
- `https://playpucks.github.io/app-ads.txt` (verified by Google AdMob at the domain root)

Do not move or rename `index.html`, `privacy.html`, or `app-ads.txt`.

## Local Validation

Run the exact validation script used by `.github/workflows/pages.yml` before pushing or opening a pull request:

```bash
python3 scripts/validate_site.py
```

The validator checks:

1. **HTML structure (`index.html`, `privacy.html`, and any root `*.html`):** requires `<!DOCTYPE html>`, balanced tags, required `<html/head/body/title/meta charset>` elements, and unique `id` attributes.
2. **Links:** verifies relative links (such as `./privacy.html` and `./index.html`) resolve to existing files inside the site root, checks fragment anchors, and validates external `http(s)://` and `mailto:` syntax.
3. **`app-ads.txt`:** validates IAB `app-ads.txt` record syntax and rejects placeholder publisher IDs such as `pub-XXXXXXXXXXXXXXXX` (for `google.com`, requires `pub-<16 digits>`).

## Deployment

GitHub Pages is deployed by `.github/workflows/pages.yml`:

- Pull requests run the `validate` job only.
- Pushes to `main` run `validate`, then `deploy` (which stages publishable static files without repo metadata and deploys via `actions/configure-pages`, `actions/upload-pages-artifact`, and `actions/deploy-pages`).

### GitHub Pages Repository Setting

Ensure **Settings -> Pages -> Build and deployment -> Source** is set to **GitHub Actions** (`build_type: workflow`) rather than legacy branch publishing (`main:/`):

```bash
gh api -X PUT repos/playpucks/playpucks.github.io/pages -f build_type=workflow
```

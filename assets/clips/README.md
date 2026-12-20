# Pucks Arena Gameplay Showcase Clips

This directory contains the 9:16 vertical arena preview clips and static poster stills used to preview Pucks Arena gameplay mechanics without touching `index.html`, `privacy.html`, or `app-ads.txt`.

## Provenance

- **Origin:** All 4 looping video clips (`cyber-grid`, `pinball-bumpers`, `saw-pit`, `magma-vents`) and their corresponding `-poster.png` stills are **synthetically rendered 2D physics simulations** generated programmatically in Python using Pillow (`PIL`) and PyAV (`av` / `Lavf63.1.102`) for this repository.
- **Not Live Device Captures:** These clips are stylized programmatic mockups modeled on the four Pucks arenas (`Cyber Grid`, `Pinball Bumpers`, `Saw Pit`, `Magma Vents`). They are **not** screen recordings captured from a live iOS, Android, or macOS build of Pucks.
- **Licensing / Rights:** All frames and assets were generated specifically for `playpucks.github.io` and contain no third-party copyrighted footage, audio, or trademarks.

## Asset Inventory & Technical Specs

All clips are muted (no audio track), `360x640` (9:16 portrait), `24 fps`, `4.00 s` seamless loops, encoded in both VP9 WebM and H.264 MP4 alongside a static PNG poster fallback. Every file is well under the 1.5 MB web budget:

| Arena | WebM (VP9) | MP4 (H.264) | Static Poster (PNG) | Resolution / Duration |
|---|---|---|---|---|
| **Cyber Grid** | `cyber-grid.webm` (87,715 B) | `cyber-grid.mp4` (94,761 B) | `cyber-grid-poster.png` (12,590 B) | 360x640, 24 fps, 4.00 s |
| **Pinball Bumpers** | `pinball-bumpers.webm` (70,727 B) | `pinball-bumpers.mp4` (79,361 B) | `pinball-bumpers-poster.png` (13,859 B) | 360x640, 24 fps, 4.00 s |
| **Saw Pit** | `saw-pit.webm` (200,319 B) | `saw-pit.mp4` (139,227 B) | `saw-pit-poster.png` (13,135 B) | 360x640, 24 fps, 4.00 s |
| **Magma Vents** | `magma-vents.webm` (102,199 B) | `magma-vents.mp4` (100,966 B) | `magma-vents-poster.png` (12,940 B) | 360x640, 24 fps, 4.00 s |

## Local Preview

Serve the repository root locally (no build step or GitHub Actions required):

```bash
python3 -m http.server 8000
```

Then open:

- Default preview with `?src=` referral forwarding: `http://127.0.0.1:8000/gameplay-preview.html?src=youtube`
- To test **reduced motion**, either enable `prefers-reduced-motion: reduce` in your OS/browser DevTools Rendering panel or click the reduced-motion toggle button inside the preview frame.
- To test the **`?src=`-to-Tally path**, use the quick-test links on the preview page (`?src=youtube`, `?src=instagram`, or no query param) and inspect the live resolved `#beta-cta` URL pointing to `https://tally.so/r/X5GLd4`.

## Replacing with Live Gameplay Captures

When real 9:16 replay exports from the iOS, Android, or macOS Pucks app are ready, replace the files in-place using the same filenames (`<arena>.webm`, `<arena>.mp4`, `<arena>-poster.png`) and update the **Provenance** section above with the capture build version and device details:

- Keep 9:16 portrait orientation (e.g., `360x640` or `540x960`), muted (`-an`), and under 1.5 MB per file.
- Include `-movflags +faststart` for MP4 progressive playback and extract a crisp static PNG poster frame for reduced-motion fallback.

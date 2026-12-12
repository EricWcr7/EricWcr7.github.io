# EricWcr7.github.io

Personal website of Eric Wang, published with GitHub Pages at https://ericwcr7.github.io/.

The site is a single static page with no build step: `index.html`, `assets/site.css`, and a few assets. `.nojekyll` tells GitHub Pages to serve the files as they are.

## Layout

On wide screens the page splits in two: the identity column (portrait, name, statement, status line, section list, and links) stays fixed on the left while the work scrolls on the right, starting with the timeline chart. Narrower or shorter windows get one column in the same order. The left column has three heights: full, compact with a smaller portrait, and without the portrait; the media queries at the end of `assets/site.css` set where each starts. If the left column's text grows, check that it still fits a 1152 × 600 window.

Each piece of work opens with a short summary. The full CV bullets sit under its Details toggle, word for word. The four featured entries (research, the AISHU co-op, My Second Brain, and the CO₂ analysis) also have a figure.

One small inline script at the end of `index.html` marks the section being read in the section list and opens every Details toggle for printing. The page works without it.

## Preview locally

```bash
python3 -m http.server 8765
```

Then open http://localhost:8765/.

## Content

Every claim on the page comes from my verified career records and follows the wording and style of my current CV and résumés, except that the page keeps languages, interests, activities, and team details. Like the CV, the page lists relevant courses by plain name, with no grades. Update the page by hand when a record changes.

The summaries and figure labels are new wording that restates the CV bullets without adding claims, and I approve each one before it is published. The research results are credited to the scalar reranking pipeline, never to CRAFT.

The statement also appears in the page's description and share text, so change them together. The status line names a date: update it when my plans change.

## Figures

The three flow figures are HTML and CSS in `index.html`; a stage with the `mine` class marks the part I did. The CO₂ map in `assets/figures/` is a capture of the 2023 frame of the interactive map on my project site (https://ericwcr7.github.io/JSC370-2026S-Final-Project/viz.html), at 1× and 2×, with the map's own colour scale drawn in HTML beneath it.

## Updating the timeline chart

The chart measures time in months since September 2022: a month's position is `(year - 2022) * 12 + (month - 9)`, so May 2025 is 32. In `index.html`, bars set `--start` and `--end` (the month after the last month), dots set `--at` (the middle of the month, such as 27.5 for December 2024), and bars for ongoing work use the `is-ongoing` class.

`--asof` in `assets/site.css` is the date the page was last checked (51.35 is December 11, 2026). When it changes, update the "Dec 2026" label, the chart caption, the footer's "Updated" date, and if needed the status line in `index.html` to match, then regenerate the share image. `--span` (58) ends the axis after June 2027.

## Rebuilding the CV

`assets/Eric-Wang-CV.pdf` is a web copy of my General CV, built by `scripts/build_cv.py`. The script leaves out the phone number and GPA; its docstring lists every change. It also copies the PDF to `assets/Yi-Fan-Eric-Wang-CV.pdf`, the earlier name, so old links keep working. To rebuild it after the CV changes:

```bash
python3 -m unittest discover -s scripts
```

```bash
python3 scripts/build_cv.py path/to/CV.docx --builder path/to/resume_docx.py
```

The CV is a Word document, and `resume_docx.py` is the script that builds it. The build needs python-docx, PyMuPDF, and Microsoft Word for Mac, which exports the PDF. It stops if the CV's structure has moved or the PDF is not two pages. If it reports that the research section changed, check that the new research wording is fine to publish, then set `EXPECTED_RESEARCH_SHA256` in `scripts/build_cv.py` to the fingerprint the build printed.

## Regenerating the share image

`assets/og-image.png` is a 1200 × 630 screenshot of `scripts/og-card.html`, taken at device scale 1 in the light theme while the local preview is running.

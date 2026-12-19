# Gaia DR4 Compact Object Tracker

A static site that tracks how many black-hole and neutron-star candidates from Gaia DR4
are confirmed, uncertain or refuted over time, based on arXiv papers.

- `index.html`: the graph (BH, NS and cumulative paper count) with a short explanation
- `systems.html`: every status change and the paper behind it
- `papers.html`: every paper counted
- `impostors.html`: pre-DR4 black-hole impostors (claimed, then refuted)

## Updating

```bash
python3 scripts/fetch_arxiv.py 2026-12-18   # list new arXiv papers since a date
# read them, then edit data/papers.json (add the paper + category)
# and data/events.json (add a status change, if any)
python3 scripts/build_data.py               # regenerates assets/data.js
```

A cloud scheduled task runs this every morning and opens a pull request with any new papers and status changes. The counting rules it follows are in `CLAUDE.md`.

`build_data.py` checks that every event cites a paper in `papers.json` and that no count goes negative.

## Publishing on GitHub Pages

Push the repository, then go to **Settings → Pages**, pick "Deploy from a branch",
choose `main` and `/ (root)`. No build step is needed: the site is plain HTML, CSS and JS.

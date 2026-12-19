# Gaia DR4 Compact Object Tracker

Static site (GitHub Pages from `main`, no build step) tracking black hole (BH) and neutron star (NS)
candidates from Gaia DR4 on arXiv: confirmed, uncertain and refuted, plus pre-DR4 BH impostors.

## Files
- `data/papers.json`: every counted paper: `arxiv` (no version), `date` (first submission, YYYY-MM-DD), `title`, `authors`, `category`.
  Categories: `Discovery / catalogue`, `Follow-up / vetting`, `Theory & population`, `Methods`.
- `data/events.json`: status changes. Each event has `date` (the paper's date), `arxiv` (must be in papers.json, except pre-DR4 events, which add `who`), `pop` (`BH` or `NS`),
  `label` (short, plain), `moves` (list of `{n, from, to}`) and `note` (one or two sentences of what the paper found).
  States: `null` (not yet claimed), `cand` (uncertain), `conf` (confirmed / high-confidence), `ref` (refuted).
  An event with empty `moves` records a notable claim that changes no count (a rebuttal, a second paper on a known object).
- `data/impostors.json`: pre-DR4 BH impostors (claimed as a BH, later refuted), with `claim`, `refuted` and `later` papers.
  build_data.py adds each to the counts (claim: null -> cand; refutation: cand -> ref), so never add separate events for them.
- The charts start in 2014: time before DR4 is drawn on a log scale, after DR4 linearly (`assets/chart.js`).
- `scripts/fetch_arxiv.py [YYYY-MM-DD]`: prints arXiv papers since that date that are not yet in papers.json (it over-matches; judge each).
- `data/walkbacks.json`: papers withdrawn or walked back on arXiv (kind: withdrawn, revised, priority, rescoped), with a paraphrased note. Counts follow the object, not the paper: keep a withdrawn paper's count unless the authors say the result itself may change; then add an event (e.g. `conf -> cand`).
- `scripts/check_withdrawn.py`: prints tracked papers whose latest arXiv comment looks like a withdrawal or revision that is not yet in walkbacks.json.
- `scripts/build_data.py`: validates the data and writes `assets/data.js`, stamping the HTML pages with a version. Run it after any data change and commit the result.

## Counting rules
- Count a paper if it is about BHs or NSs (or mass-gap / unclassified compact companions) found, tested or modelled with Gaia DR4 data,
  or about a candidate on the tracker. Skip supermassive BHs, AGN, microlensing of non-compact lenses, exoplanets and white-dwarf-only companions.
- `NS` holds neutron stars, mass-gap objects (~2.5-5 Msun) and unclassified compact companions; `BH` is anything presented as a BH.
- New candidates: `null -> cand`, unless the paper itself calls them robust or confirmed with independent data (then `null -> conf`).
- Promotions: `cand -> conf` only when independent data (RVs, timing, spectra) confirm the orbit or mass.
- Refutations: `cand/conf -> ref` when a paper shows a luminous companion, a wrong orbit, a stripped star and so on.
  A candidate proposed and rejected in the same paper is `null -> ref`.
- Do not double count: if a paper re-analyses a system already on the tracker, change its state rather than adding it again.
  Large catalogues may overlap smaller ones; say so in the note.
- Take numbers from the abstract (or the paper if the abstract is vague). When an assumption is needed, write "Our assumption:" in the note.
- Never let a count go negative; build_data.py checks this.

## Writing
Plain, short and neutral. Labels like "6 BHs the pipeline missed" or "Gaia BHOI-027 is not a BH (LAMOST)". No em dashes.
- Write "black hole" and "neutron star" without hyphens, also as modifiers ("black hole candidates"). Paper titles stay as published.

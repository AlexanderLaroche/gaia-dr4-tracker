# Per-paper system lists

One file per paper, `data/extract/<arxiv>.json`, written by reading the paper (tables, appendix,
machine-readable catalogues). `scripts/build_systems.py` merges them into `data/systems.json`.

```json
{
  "arxiv": "2612.04279",
  "title": "...",
  "source": "Where the list came from: e.g. 'Table 3 of the arXiv source', 'VizieR J/A+A/...', 'Zenodo 10.5281/...', 'abstract only'",
  "complete": true,
  "count_check": "How many systems the file lists per verdict, and how that compares with the tracker's event for this paper.",
  "systems": [
    {
      "name": "Designation used in the paper (e.g. 'Gaia BHOI-027', 'J0521+4359', a Gaia ID)",
      "pop": "BH | NS   (NS also holds mass-gap ~2.5-5 Msun and unclassified compact companions)",
      "verdict": "claim-conf | claim-cand | confirm | refute | downgrade | reject-same-paper | mention",
      "gaia_dr3": "DR3 source_id as a string, or null",
      "gaia_dr4": "DR4 source_id as a string, or null",
      "ra": 123.45678, "dec": -12.34567,
      "other_ids": ["HD 12345", "TIC 123", "2MASS J..."],
      "m2": 9.3, "m2_err": "+0.4/-0.3", "period_d": 185.6,
      "note": "One short sentence: what this paper says about this system."
    }
  ]
}
```

Verdicts: `claim-conf` new and presented as robust/confirmed with independent data; `claim-cand` new
candidate; `confirm` independent data confirm an existing candidate; `refute` shows it is not a compact
object (luminous companion, wrong orbit, stripped star...); `downgrade` moves a confirmed one back to
uncertain; `reject-same-paper` proposed and rejected in the same paper; `mention` discussed without a
change. ra/dec in degrees (ICRS). Use null for anything the paper does not give; never guess IDs.

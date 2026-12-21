#!/usr/bin/env python3
"""Look up SIMBAD main identifiers for every system in data/extract/.

Queries SIMBAD's TAP service with each system's "Gaia DR3 <source_id>", name and
other IDs, in batches, and caches the answers in data/simbad.json as
{identifier: SIMBAD main_id}. Identifiers already in the cache are skipped.
Run it before scripts/build_systems.py when new systems are added.

    python3 scripts/simbad_names.py
"""
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data/simbad.json"
# CDS first, then its mirrors (CDS sometimes returns a "Page unavailable" page).
TAPS = ["https://simbad.cds.unistra.fr/simbad/sim-tap/sync",
        "https://simbad.cfa.harvard.edu/simbad/sim-tap/sync",
        "https://simbad.idia.ac.za/simbad/sim-tap/sync"]
MISS = ""  # cached "not in SIMBAD"


def identifiers():
    ids = set()
    for path in (ROOT / "data/extract").glob("*.json"):
        for s in json.loads(path.read_text()).get("systems", []):
            dr3 = re.sub(r"\D", "", str(s.get("gaia_dr3") or ""))
            if dr3:
                ids.add(f"Gaia DR3 {dr3}")
            for n in [s.get("name"), *(s.get("other_ids") or [])]:
                if n and len(n) < 60 and "'" not in n:
                    ids.add(n.strip())
    return ids


def query(batch):
    quoted = ",".join("'" + i.replace("'", "''") + "'" for i in batch)
    adql = ("SELECT i.id, b.main_id FROM ident AS i JOIN basic AS b ON i.oidref = b.oid "
            f"WHERE i.id IN ({quoted})")
    body = urllib.parse.urlencode({"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "json", "QUERY": adql}).encode()
    errors = []
    for tap in TAPS:
        try:
            with urllib.request.urlopen(urllib.request.Request(tap, data=body), timeout=60) as r:
                data = json.loads(r.read())
            return {row[0]: row[1] for row in data["data"]}
        except Exception as e:  # try the next mirror
            errors.append(f"{tap}: {e}")
    raise SystemExit("No SIMBAD service answered:\n" + "\n".join(errors))


def main():
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    todo = sorted(identifiers() - set(cache))
    # SIMBAD normalises spacing in identifiers, so also try a single-spaced form.
    for i in range(0, len(todo), 100):
        batch = todo[i:i + 100]
        found = query([re.sub(r"\s+", " ", b) for b in batch])
        for b in batch:
            cache[b] = found.get(re.sub(r"\s+", " ", b), MISS)
        print(f"{min(i + 100, len(todo))}/{len(todo)} looked up, {len(found)} found in this batch")
        time.sleep(1)
    CACHE.write_text(json.dumps(dict(sorted(cache.items())), indent=1, ensure_ascii=False) + "\n")
    hits = sum(1 for v in cache.values() if v)
    print(f"{hits} of {len(cache)} identifiers have a SIMBAD entry")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Combine data/papers.json and data/events.json into assets/data.js.

The site loads data.js as a script, so it also works when opened from disk.
"""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
papers = json.loads((ROOT / "data/papers.json").read_text())
ev = json.loads((ROOT / "data/events.json").read_text())

ids = {p["arxiv"] for p in papers}
for e in ev["events"]:
    assert e["arxiv"] in ids, f"event cites {e['arxiv']}, which is missing from papers.json"
    assert e["pop"] in ("BH", "NS")
    for m in e["moves"]:
        assert m["from"] in (None, "cand", "conf", "ref") and m["to"] in ("cand", "conf", "ref")

# Cumulative counts per population, one point per date with a change.
series = {}
for pop in ("BH", "NS"):
    state = {k: ev["baseline"][pop][k] for k in ("conf", "cand", "ref")}
    pts = [{"date": ev["baseline"]["date"], **state}]
    for e in sorted((e for e in ev["events"] if e["pop"] == pop), key=lambda e: e["date"]):
        for m in e["moves"]:
            if m["from"]:
                state[m["from"]] -= m["n"]
            state[m["to"]] += m["n"]
        assert min(state.values()) >= 0, f"negative count after {e['arxiv']}"
        if pts[-1]["date"] == e["date"]:
            pts[-1].update(state)
        else:
            pts.append({"date": e["date"], **state})
    series[pop] = pts

imp = json.loads((ROOT / "data/impostors.json").read_text())
for s in imp["systems"]:
    assert s["claim"]["date"] <= s["refuted"]["date"], s["name"]
    assert all(r in imp["reasons"] for r in s["reasons"]), s["name"]

out = {"papers": papers, "events": ev["events"], "baseline": ev["baseline"], "series": series,
       "impostors": imp}
js = "window.DATA = " + json.dumps(out, ensure_ascii=False) + ";\n"
(ROOT / "assets/data.js").write_text(js)
# Stamp the pages with a content hash so browsers fetch new data after an update.
ver = hashlib.sha1(js.encode()).hexdigest()[:8]
for page in ("index.html", "systems.html", "papers.html", "impostors.html"):
    f = ROOT / page
    f.write_text(re.sub(r'assets/data\.js(\?v=\w+)?"', f'assets/data.js?v={ver}"', f.read_text()))
for pop, pts in series.items():
    print(pop, pts[-1])
print(len(papers), "papers,", len(ev["events"]), "events")

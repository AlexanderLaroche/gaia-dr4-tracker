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

imp = json.loads((ROOT / "data/impostors.json").read_text())
for s in imp["systems"]:
    assert s["claim"]["date"] <= s["refuted"]["date"], s["name"]
    assert all(r in imp["reasons"] for r in s["reasons"]), s["name"]

# Each impostor enters the counts twice: claimed (null -> cand), then refuted (cand -> ref).
generated = []
for s in imp["systems"]:
    pop = s.get("pop", "BH")
    name = s.get("short", s["name"])
    c, r = s["claim"], s["refuted"]
    if c.get("arxiv") and c.get("arxiv") == r.get("arxiv"):
        generated.append({"date": c["date"], "arxiv": c["arxiv"], "who": c["who"], "pop": pop, "impostor": True,
                          "label": f"{name}: flagged and ruled out in the same paper",
                          "moves": [{"n": 1, "from": None, "to": "ref"}], "note": s["note"]})
        continue
    generated.append({"date": c["date"], "arxiv": c.get("arxiv"), "url": c.get("url"), "who": c["who"], "pop": pop,
                      "impostor": True, "label": f"{name} claimed as a {pop}",
                      "moves": [{"n": 1, "from": None, "to": "cand"}], "note": c["title"]})
    generated.append({"date": r["date"], "arxiv": r.get("arxiv"), "url": r.get("url"), "who": r["who"], "pop": pop,
                      "impostor": True, "label": f"{name} refuted",
                      "moves": [{"n": 1, "from": "cand", "to": "ref"}], "note": s["note"]})

ids = {p["arxiv"] for p in papers}
for e in ev["events"]:
    assert e["arxiv"] in ids or e.get("who"), f"event cites {e['arxiv']}, which is missing from papers.json"
events = sorted(ev["events"] + generated, key=lambda e: e["date"])
for e in events:
    assert e["pop"] in ("BH", "NS")
    for m in e["moves"]:
        assert m["from"] in (None, "cand", "conf", "ref") and m["to"] in ("cand", "conf", "ref")

# Cumulative counts per population, one point per date with a change.
series = {}
for pop in ("BH", "NS"):
    state = {k: ev["baseline"][pop][k] for k in ("conf", "cand", "ref")}
    pts = [{"date": ev["baseline"]["date"], **state}]
    for e in (e for e in events if e["pop"] == pop):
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

wb = json.loads((ROOT / "data/walkbacks.json").read_text())
for w in wb["papers"]:
    assert w["kind"] in ("withdrawn", "revised", "priority", "rescoped"), w["arxiv"]
    assert (w["arxiv"] in ids) == w["on_tracker"], f"{w['arxiv']}: on_tracker does not match papers.json"
    if not w["on_tracker"]:
        assert w.get("who") and w.get("title"), w["arxiv"]

out = {"papers": papers, "events": events, "baseline": ev["baseline"], "series": series,
       "impostors": imp, "walkbacks": wb["papers"]}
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

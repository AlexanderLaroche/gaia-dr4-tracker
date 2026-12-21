#!/usr/bin/env python3
"""Combine data/papers.json and data/events.json into assets/data.js.

The site loads data.js as a script, so it also works when opened from disk.
"""
import csv
import hashlib
import io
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

out = {"papers": papers, "events": events, "baseline": ev["baseline"], "series": series,
       "impostors": imp}
js = "window.DATA = " + json.dumps(out, ensure_ascii=False) + ";\n"
(ROOT / "assets/data.js").write_text(js)
# CSV downloads (linked from the pages).
def write_csv(path, header, rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    (ROOT / path).write_text(buf.getvalue())


write_csv("data/papers.csv", ["arxiv", "date", "title", "authors", "category", "url"],
          [[p["arxiv"], p["date"], p["title"], "; ".join(a.strip() for a in p["authors"]), p["category"],
            f"https://arxiv.org/abs/{p['arxiv']}"] for p in papers])
write_csv("data/events.csv", ["date", "arxiv", "who", "pop", "label", "moves", "note", "impostor"],
          [[e["date"], e.get("arxiv") or "", e.get("who") or "", e["pop"], e["label"],
            "; ".join(f"{m['n']} {m['from'] or 'new'} -> {m['to']}" for m in e["moves"]), e.get("note") or "",
            "yes" if e.get("impostor") else ""] for e in events])
write_csv("data/impostors.csv", ["name", "mass", "claimed", "claim_paper", "refuted", "refutation_paper", "reason"],
          [[s["name"], s.get("mass", ""), s["claim"]["date"], s["claim"].get("arxiv") or s["claim"].get("url", ""),
            s["refuted"]["date"], s["refuted"].get("arxiv") or s["refuted"].get("url", ""),
            "; ".join(s["reasons"]) if isinstance(s.get("reasons"), list) else s.get("reasons", "")]
           for s in imp["systems"]])
# Stamp the pages with a content hash so browsers fetch new data after an update.
ver = hashlib.sha1(js.encode()).hexdigest()[:8]
for page in ("index.html", "systems.html", "papers.html", "impostors.html", "catalogue.html"):
    f = ROOT / page
    f.write_text(re.sub(r'assets/data\.js(\?v=\w+)?"', f'assets/data.js?v={ver}"', f.read_text()))
# Date the sitemap by the newest paper, so search engines recrawl after a data update.
newest = max(p["date"] for p in papers)
sm = ROOT / "sitemap.xml"
sm.write_text(re.sub(r"<lastmod>[\d-]+</lastmod>", f"<lastmod>{newest}</lastmod>", sm.read_text()))
for pop, pts in series.items():
    print(pop, pts[-1])
print(len(papers), "papers,", len(ev["events"]), "events")

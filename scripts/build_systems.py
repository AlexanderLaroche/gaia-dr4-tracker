#!/usr/bin/env python3
"""Merge the per-paper system lists in data/extract/ into one catalogue.

Each system is matched across papers by Gaia DR4 / DR3 source_id, by name or
alias, and by position (within 2 arcsec). Its status follows its papers in date
order: claim-cand -> uncertain, claim-conf / confirm -> confirmed,
refute / reject-same-paper -> refuted, downgrade -> uncertain, mention -> no change.

Writes data/systems.json and assets/systems.js (window.SYSTEMS = {...}), and
prints how the catalogue's totals compare with the counts from events.json.
SIMBAD main identifiers come from data/simbad.json (see scripts/simbad_names.py).

    python3 scripts/build_systems.py
"""
import csv
import io
import json
import math
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXTRACT = ROOT / "data/extract"
STATE = {"claim-cand": "cand", "claim-conf": "conf", "confirm": "conf", "refute": "ref",
         "reject-same-paper": "ref", "downgrade": "cand"}
VERDICTS = set(STATE) | {"mention"}
MATCH_ARCSEC = 2.0


def norm(name):
    """Loose key for names: lower case, no spaces, dashes, underscores or 'the'."""
    s = name.lower().replace("the ", "")
    return re.sub(r"[\s_\-–—.:()\"']", "", s)


def gaia_key(release, value):
    if value in (None, "", "null"):
        return None
    v = re.sub(r"\D", "", str(value))
    return f"{release}:{v}" if v else None


def paper_dates():
    dates = {p["arxiv"]: p["date"] for p in json.loads((ROOT / "data/papers.json").read_text())}
    for e in json.loads((ROOT / "data/events.json").read_text())["events"]:
        if e.get("arxiv"):
            dates.setdefault(e["arxiv"], e["date"])
    for s in json.loads((ROOT / "data/impostors.json").read_text())["systems"]:
        for p in [s["claim"], s["refuted"], *s["later"]]:
            if p.get("arxiv"):
                dates.setdefault(p["arxiv"], p["date"])
    return dates


def load_records(dates):
    """One record per (paper, system) mention, with the paper's date attached."""
    records, problems = [], []
    impostors = {norm(s.get("short") or s["name"]): s
                 for s in json.loads((ROOT / "data/impostors.json").read_text())["systems"]}
    for path in sorted(EXTRACT.glob("*.json")):
        doc = json.loads(path.read_text())
        arxiv = doc.get("arxiv") or path.stem
        for i, s in enumerate(doc.get("systems", [])):
            if s.get("verdict") not in VERDICTS:
                problems.append(f"{path.name}[{i}] {s.get('name')}: bad verdict {s.get('verdict')!r}")
                continue
            if s.get("pop") not in ("BH", "NS"):
                problems.append(f"{path.name}[{i}] {s.get('name')}: bad pop {s.get('pop')!r}")
                continue
            base = {k: s.get(k) for k in ("name", "pop", "gaia_dr3", "gaia_dr4", "ra", "dec",
                                          "m2", "m2_err", "period_d", "note")}
            base["other_ids"] = [x for x in (s.get("other_ids") or []) if x]
            if path.stem == "impostors":
                # Impostors: a claim and a refutation, dated from data/impostors.json.
                imp = impostors.get(norm(s["name"])) or next(
                    (v for k, v in impostors.items() if norm(s["name"]) in k or k in norm(s["name"])), None)
                if not imp:
                    problems.append(f"impostors.json: {s['name']} not in data/impostors.json")
                    continue
                for p, verdict in ((imp["claim"], "claim-cand"), (imp["refuted"], "refute")):
                    records.append({**base, "arxiv": p.get("arxiv") or p.get("url"), "who": p["who"],
                                    "date": p["date"], "verdict": verdict, "impostor": True})
                continue
            date = dates.get(arxiv)
            if not date:
                problems.append(f"{path.name}: no date for {arxiv}")
                continue
            records.append({**base, "arxiv": arxiv, "date": date, "verdict": s["verdict"]})
    return records, problems


def sep_arcsec(a, b):
    ra1, de1, ra2, de2 = map(math.radians, (a["ra"], a["dec"], b["ra"], b["dec"]))
    c = math.sin(de1) * math.sin(de2) + math.cos(de1) * math.cos(de2) * math.cos(ra1 - ra2)
    return math.degrees(math.acos(max(-1.0, min(1.0, c)))) * 3600


def group(records):
    parent = list(range(len(records)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i, j):
        parent[find(i)] = find(j)

    seen = {}
    for i, r in enumerate(records):
        keys = {gaia_key("dr4", r["gaia_dr4"]), gaia_key("dr3", r["gaia_dr3"]),
                "n:" + norm(r["name"] or "")} | {"n:" + norm(x) for x in r["other_ids"]}
        for k in keys - {None, "n:"}:
            if k in seen:
                union(i, seen[k])
            else:
                seen[k] = i
    # Position match, on a coarse grid so this stays fast.
    cells = defaultdict(list)
    for i, r in enumerate(records):
        if isinstance(r["ra"], (int, float)) and isinstance(r["dec"], (int, float)):
            cells[(round(r["dec"] * 100), round(r["ra"] * 100 * math.cos(math.radians(r["dec"]))))].append(i)
    for (cd, cr), members in cells.items():
        near = [j for dd in (-1, 0, 1) for dr in (-1, 0, 1) for j in cells.get((cd + dd, cr + dr), [])]
        for i in members:
            for j in near:
                if j > i and find(i) != find(j) and sep_arcsec(records[i], records[j]) < MATCH_ARCSEC:
                    union(i, j)
    groups = defaultdict(list)
    for i in range(len(records)):
        groups[find(i)].append(records[i])
    return list(groups.values())


NAMED = re.compile(r"^(Gaia (BH|NS|BHOI)|PSR|HD |HIP |LB-1|HR |MWC|V\d+|AS |BE |ALS|NGC|Salina|G\d)", re.I)


def summarise(recs, simbad):
    recs.sort(key=lambda r: (r["date"], r["verdict"] == "mention"))
    names = [r["name"] for r in recs if r["name"]]
    display = next((n for n in names if NAMED.match(n)), names[0] if names else "unnamed")
    status, history = None, []
    for r in recs:
        new = STATE.get(r["verdict"])
        if new and not (r["verdict"] == "reject-same-paper" and status):
            status = new
        history.append({"date": r["date"], "arxiv": r["arxiv"], "verdict": r["verdict"],
                        **({"who": r["who"]} if r.get("who") else {}), "note": r["note"]})
    first = lambda k: next((r[k] for r in reversed(recs) if r[k] not in (None, "", [])), None)
    dr3, dr4 = first("gaia_dr3"), first("gaia_dr4")
    pops = [r["pop"] for r in recs if r["verdict"] != "mention"] or [r["pop"] for r in recs]
    aliases = sorted({n for n in names + [x for r in recs for x in r["other_ids"]]} - {display})
    dr3_digits = re.sub(r"\D", "", str(dr3)) if dr3 else ""
    sim = simbad.get("Gaia DR3 " + dr3_digits) if dr3_digits else None
    sim = sim or simbad.get(display) or next((simbad[a] for a in aliases if a in simbad), None)
    return {
        "name": display, "pop": pops[-1], "status": status or "mention",
        "gaia_dr3": str(dr3) if dr3 else None, "gaia_dr4": str(dr4) if dr4 else None,
        "simbad": sim, "aliases": aliases[:12],
        "ra": first("ra"), "dec": first("dec"),
        "m2": first("m2"), "m2_err": first("m2_err"), "period_d": first("period_d"),
        "impostor": any(r.get("impostor") for r in recs),
        "first": recs[0]["date"], "papers": history,
    }


def main():
    dates = paper_dates()
    records, problems = load_records(dates)
    simbad_path = ROOT / "data/simbad.json"
    simbad = json.loads(simbad_path.read_text()) if simbad_path.exists() else {}
    systems = [summarise(g, simbad) for g in group(records)]
    systems = [s for s in systems if s["status"] != "mention"]
    systems.sort(key=lambda s: (s["first"], s["name"]))
    out = {"generated_from": sorted(p.name for p in EXTRACT.glob("*.json")), "systems": systems}
    (ROOT / "data/systems.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    (ROOT / "assets/systems.js").write_text("window.SYSTEMS = " + json.dumps(out, ensure_ascii=False) + ";\n")
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["name", "type", "status", "gaia_dr3", "gaia_dr4", "simbad", "ra_deg", "dec_deg", "m2_msun",
                "m2_err", "period_d", "first_claimed", "impostor", "papers", "aliases"])
    for s in systems:
        w.writerow([s["name"], s["pop"], {"conf": "confirmed", "cand": "uncertain", "ref": "refuted"}[s["status"]],
                    s["gaia_dr3"] or "", s["gaia_dr4"] or "", s["simbad"] or "", s["ra"] if s["ra"] is not None else "",
                    s["dec"] if s["dec"] is not None else "", s["m2"] if s["m2"] is not None else "",
                    s["m2_err"] if s["m2_err"] is not None else "", s["period_d"] if s["period_d"] is not None else "",
                    s["first"], "yes" if s["impostor"] else "",
                    "; ".join(f"{h['date']} {h['arxiv']} {h['verdict']}" for h in s["papers"]), "; ".join(s["aliases"])])
    (ROOT / "data/catalogue.csv").write_text(buf.getvalue())
    js = (ROOT / "assets/systems.js").read_text()
    ver = __import__("hashlib").sha1(js.encode()).hexdigest()[:8]
    page = ROOT / "catalogue.html"
    page.write_text(re.sub(r'assets/systems\.js(\?v=\w+)?"', f'assets/systems.js?v={ver}"', page.read_text()))

    tally = defaultdict(int)
    for s in systems:
        tally[(s["pop"], s["status"])] += 1
    data = json.loads(re.search(r"window\.DATA\s*=\s*(\{.*\})", (ROOT / "assets/data.js").read_text(), re.S).group(1))
    print(f"{len(records)} mentions -> {len(systems)} systems")
    for pop in ("BH", "NS"):
        last = data["series"][pop][-1]
        print(f"{pop}: catalogue " + ", ".join(f"{k} {tally[(pop, k)]}" for k in ("conf", "cand", "ref"))
              + "  | counts " + ", ".join(f"{k} {last[k]}" for k in ("conf", "cand", "ref")))
    for p in problems:
        print("PROBLEM:", p)
    mismatch = [pop for pop in ("BH", "NS") for k in ("conf", "cand", "ref")
                if tally[(pop, k)] != data["series"][pop][-1][k]]
    if problems or mismatch:
        raise SystemExit("The catalogue does not match the counts in events.json: fix data/extract/ or the events.")


if __name__ == "__main__":
    main()

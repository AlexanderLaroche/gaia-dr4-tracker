#!/usr/bin/env python3
"""Find tracked arXiv papers that have a new version (v2, v3, ...).

Compares the latest arXiv version of every arXiv id in data/papers.json,
data/events.json and data/impostors.json with data/versions.json, and prints
each paper with a newer version, its arXiv comment and the start of its
abstract. Review each one: if the new version changes a result (a count, an
orbit, a mass, a withdrawal), add an event to data/events.json.

    python3 scripts/check_versions.py            # report only
    python3 scripts/check_versions.py --update   # report, then record the latest versions

versions.json is a private record for this check; the site does not show it.
"""
import json
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSIONS = ROOT / "data/versions.json"
NS = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}


def tracked_ids():
    ids = {p["arxiv"] for p in json.loads((ROOT / "data/papers.json").read_text())}
    ids |= {e["arxiv"] for e in json.loads((ROOT / "data/events.json").read_text())["events"] if e.get("arxiv")}
    for s in json.loads((ROOT / "data/impostors.json").read_text())["systems"]:
        ids |= {p["arxiv"] for p in [s["claim"], s["refuted"], *s["later"]] if p.get("arxiv")}
    return sorted(ids)


def text(e, tag):
    el = e.find(tag, NS)
    return " ".join(el.text.split()) if el is not None and el.text else ""


def main():
    update = "--update" in sys.argv[1:]
    known = json.loads(VERSIONS.read_text()) if VERSIONS.exists() else {}
    ids = tracked_ids()
    latest, changed = {}, []
    for i in range(0, len(ids), 100):
        if i:
            time.sleep(3)
        url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode(
            {"id_list": ",".join(ids[i:i + 100]), "max_results": 100})
        with urllib.request.urlopen(url, timeout=60) as r:
            root = ET.fromstring(r.read())
        for e in root.findall("a:entry", NS):
            aid, ver = text(e, "a:id").split("/abs/")[1].rsplit("v", 1)
            latest[aid] = int(ver)
            old = known.get(aid)
            if old is not None and int(ver) > old:
                changed.append((aid, old, int(ver), text(e, "a:updated")[:10],
                                text(e, "arxiv:comment"), text(e, "a:summary")))
    missing = sorted(set(ids) - set(latest))
    for aid, old, new, upd, comment, summary in changed:
        print(f"{aid}: v{old} -> v{new} (updated {upd})")
        print(f"  comment: {comment or '(none)'}")
        print(f"  abstract: {summary[:400]}\n")
    new_ids = sorted(set(latest) - set(known))
    print(f"{len(changed)} new version(s); {len(latest)} papers checked; "
          f"{len(new_ids)} not yet recorded" + (f"; not returned by arXiv: {missing}" if missing else ""))
    if update:
        VERSIONS.write_text(json.dumps({k: latest.get(k, known.get(k)) for k in sorted(set(known) | set(latest))},
                                       indent=1) + "\n")
        print(f"Recorded latest versions in {VERSIONS.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

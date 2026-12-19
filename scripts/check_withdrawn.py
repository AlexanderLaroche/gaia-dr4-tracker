#!/usr/bin/env python3
"""Flag tracked arXiv papers whose latest version looks withdrawn or walked back.

Checks every arXiv id in data/papers.json, data/events.json and
data/impostors.json, and prints the ones whose latest arXiv comment mentions a
withdrawal or revision and that are not yet in data/walkbacks.json. Read each
flagged paper's comment and decide whether to add it to walkbacks.json (and,
if the authors say the result itself may change, an event in events.json).

    python3 scripts/check_withdrawn.py
"""
import json
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NS = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
FLAGS = re.compile(r"withdraw|retract|erratum|may (impact|affect|change) the conclusion|work in progress|"
                   r"author list (updated|changed)|superseded", re.I)


def tracked_ids():
    ids = {p["arxiv"] for p in json.loads((ROOT / "data/papers.json").read_text())}
    ids |= {e["arxiv"] for e in json.loads((ROOT / "data/events.json").read_text())["events"] if e.get("arxiv")}
    for s in json.loads((ROOT / "data/impostors.json").read_text())["systems"]:
        ids |= {p["arxiv"] for p in [s["claim"], s["refuted"], *s["later"]] if p.get("arxiv")}
    return sorted(ids)


def main():
    known = {w["arxiv"]: w for w in json.loads((ROOT / "data/walkbacks.json").read_text())["papers"]}
    ids = tracked_ids()
    for i in range(0, len(ids), 100):
        if i:
            time.sleep(3)
        url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode(
            {"id_list": ",".join(ids[i:i + 100]), "max_results": 100})
        with urllib.request.urlopen(url, timeout=60) as r:
            root = ET.fromstring(r.read())
        for e in root.findall("a:entry", NS):
            vid = e.find("a:id", NS).text.split("/abs/")[1]
            aid, ver = vid.rsplit("v", 1)
            c = e.find("arxiv:comment", NS)
            comment = " ".join(c.text.split()) if c is not None and c.text else ""
            if not FLAGS.search(comment):
                continue
            w = known.get(aid)
            if w and w["version"] == "v" + ver:
                continue
            status = "NEW" if not w else f"UPDATED (walkbacks.json has {w['version']})"
            print(f"{status}: {aid}v{ver} updated {e.find('a:updated', NS).text[:10]}\n  {comment}\n")


if __name__ == "__main__":
    main()

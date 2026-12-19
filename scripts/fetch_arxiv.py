#!/usr/bin/env python3
"""Search arXiv for new Gaia DR4 black hole / neutron star papers.

Prints the papers that are not yet in data/papers.json. Read each one, then
add it to data/papers.json (with a category) and, if it changes any system's
status, add an entry to data/events.json. Finally run scripts/build_data.py.

    python3 scripts/fetch_arxiv.py            # since 2026-11-15
    python3 scripts/fetch_arxiv.py 2027-01-01 # since a given date
"""
import json
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NS = {"a": "http://www.w3.org/2005/Atom"}
API = "https://export.arxiv.org/api/query"

TOPIC = ('(abs:"black hole" OR abs:"neutron star" OR abs:"dark companion" '
         'OR abs:"compact object" OR abs:dormant OR abs:"unseen companion")')
QUERIES = [
    f'(abs:"Gaia DR4" OR abs:"Gaia Data Release 4") AND {TOPIC}',
    f'abs:Gaia AND {TOPIC}',
]


def search(query, since):
    stamp = since.replace("-", "") + "0000"
    q = f"{query} AND submittedDate:[{stamp} TO 299912312359]"
    url = API + "?" + urllib.parse.urlencode({
        "search_query": q, "max_results": 500,
        "sortBy": "submittedDate", "sortOrder": "ascending"})
    with urllib.request.urlopen(url, timeout=60) as r:
        root = ET.fromstring(r.read())
    for e in root.findall("a:entry", NS):
        yield {
            "arxiv": e.find("a:id", NS).text.split("/abs/")[1].rsplit("v", 1)[0],
            "date": e.find("a:published", NS).text[:10],
            "title": " ".join(e.find("a:title", NS).text.split()),
            "authors": [a.find("a:name", NS).text for a in e.findall("a:author", NS)],
            "abstract": " ".join(e.find("a:summary", NS).text.split()),
        }


def main():
    since = sys.argv[1] if len(sys.argv) > 1 else "2026-11-15"
    known = {p["arxiv"] for p in json.loads((ROOT / "data/papers.json").read_text())}
    found = {}
    for i, q in enumerate(QUERIES):
        if i:
            time.sleep(3)  # arXiv asks for a pause between API calls
        for p in search(q, since):
            if p["arxiv"] not in known:
                found[p["arxiv"]] = p
    for p in sorted(found.values(), key=lambda p: p["date"]):
        print(f"## {p['date']} {p['arxiv']}  {p['authors'][0]} et al.\n{p['title']}\n{p['abstract']}\n")
    print(f"{len(found)} paper(s) not yet in data/papers.json", file=sys.stderr)


if __name__ == "__main__":
    main()

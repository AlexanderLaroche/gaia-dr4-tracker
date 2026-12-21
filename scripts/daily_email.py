#!/usr/bin/env python3
"""Email a summary of the last day's daily update (run by .github/workflows/daily-email.yml).

Finds daily-update/* pull requests opened or updated in the last 26 hours, and
sends their title, state (merged, waiting, check failed) and body, plus the
current counts. If there is none, says so: either nothing new on arXiv, or the
scheduled run failed.

Needs GH_TOKEN and REPO, and MAIL_USERNAME, MAIL_PASSWORD (Gmail app password)
and MAIL_TO. Without the mail settings it prints the email instead of sending it.
"""
import datetime as dt
import json
import os
import re
import smtplib
import subprocess
from email.message import EmailMessage
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://alexanderlaroche.github.io/gaia-dr4-tracker/"


def recent_prs():
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=26)
    out = subprocess.run(
        ["gh", "pr", "list", "--repo", os.environ["REPO"], "--state", "all", "--limit", "20",
         "--json", "number,title,state,url,body,headRefName,updatedAt,mergedAt,statusCheckRollup"],
        check=True, capture_output=True, text=True).stdout
    prs = [p for p in json.loads(out) if p["headRefName"].startswith("daily-update/")]
    return [p for p in prs if dt.datetime.fromisoformat(p["updatedAt"].replace("Z", "+00:00")) >= since]


def state(p):
    if p["mergedAt"]:
        return "merged, live on the site"
    checks = [c.get("conclusion") or c.get("status") for c in p.get("statusCheckRollup") or []]
    if any(c in ("FAILURE", "failure", "ERROR") for c in checks):
        return "NOT merged: the check failed, needs a look"
    if p["state"] == "CLOSED":
        return "closed without merging"
    return "open, waiting for the check"


def counts():
    js = (ROOT / "assets/data.js").read_text()
    data = json.loads(re.search(r"window\.DATA\s*=\s*(\{.*\})", js, re.S).group(1))
    bh, ns = data["series"]["BH"][-1], data["series"]["NS"][-1]
    return (f"Black holes: {bh['conf']} confirmed, {bh['cand']} uncertain, {bh['ref']} refuted\n"
            f"Neutron stars: {ns['conf']} confirmed, {ns['cand']} uncertain, {ns['ref']} refuted\n"
            f"Papers: {len(data['papers'])}")


def main():
    today = dt.date.today().isoformat()
    prs = recent_prs()
    if prs:
        subject = f"Gaia DR4 tracker {today}: " + "; ".join(state(p).split(",")[0] for p in prs)
        parts = [f"{p['title']} ({state(p)})\n{p['url']}\n\n{p['body'].strip()}" for p in prs]
    else:
        subject = f"Gaia DR4 tracker {today}: no update"
        parts = ["No daily update PR in the last day. Either arXiv had nothing new for the tracker, "
                 "or the scheduled run failed: see https://claude.ai/code/routines"]
    body = "\n\n---\n\n".join(parts) + f"\n\n---\n\nCounts on main now:\n{counts()}\n\n{SITE}\n"

    user, password, to = (os.environ.get(k) for k in ("MAIL_USERNAME", "MAIL_PASSWORD", "MAIL_TO"))
    if not (user and password and to):
        print("Mail secrets not set; the email would be:\n\nSubject:", subject, "\n\n" + body)
        return
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, user, to
    msg.set_content(body)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
        s.login(user, password)
        s.send_message(msg)
    print("Sent:", subject)


if __name__ == "__main__":
    main()

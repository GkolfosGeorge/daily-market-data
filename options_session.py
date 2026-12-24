"""
options_session.py

Decides which US session an options archive run belongs to, waits for the
close if the run started early, and skips a session that is already saved.
Stdlib only, so it runs before the dependencies are installed.

Why: GitHub starts scheduled runs hours late (2h to 18h observed), and Yahoo
returns bid/ask = 0 during the night / pre-market. So the workflow has several
cron times, the first one before the close.
"""

import json
import os
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone

# 21:15 UTC is after the close in both EDT (20:00) and EST (21:00).
READY = (21, 15)
# A run starting from this UTC hour on waits for today's close;
# an earlier one is a late run for the previous weekday.
SAME_DAY_FROM_HOUR = 15


def target_session(now: datetime) -> date | None:
    """Session this run should save, or None on a weekend with nothing pending."""
    day = now.date()
    if now.hour < SAME_DAY_FROM_HOUR:
        day -= timedelta(days=1)
        while day.weekday() >= 5:
            day -= timedelta(days=1)
    return day if day.weekday() < 5 else None


def seconds_to_wait(now: datetime, session: date) -> float:
    ready = datetime(session.year, session.month, session.day, *READY, tzinfo=timezone.utc)
    return max(0.0, (ready - now).total_seconds())


def file_date(session: date) -> date:
    """Date in the file name: session + 1 day, as in the files archived so far."""
    return session + timedelta(days=1)


def already_saved(session: date) -> bool:
    repo, token = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_TOKEN")
    if not repo or not token:
        return False
    url = f"https://api.github.com/repos/{repo}/actions/artifacts?name=options-{session}"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            artifacts = json.load(resp).get("artifacts", [])
    except Exception as e:  # if unsure, scan again rather than lose the day
        print(f"Could not list artifacts: {type(e).__name__}")
        return False
    return any(not a.get("expired") for a in artifacts)


def main():
    now = datetime.now(timezone.utc)
    session = target_session(now)
    skip = session is None or already_saved(session)
    if not skip:
        wait = seconds_to_wait(now, session)
        print(f"Session {session}: waiting {wait / 60:.0f} min for the close", flush=True)
        time.sleep(wait)
    else:
        print(f"Nothing to do (session {session})")

    with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a", encoding="utf-8") as out:
        out.write(f"skip={'true' if skip else 'false'}\n")
        if session is not None:
            out.write(f"session={session}\nfile_date={file_date(session)}\n")


if __name__ == "__main__":
    main()

"""Writes open, matching roles from company job boards to private/candidates.json."""
import argparse
import html
import json
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).parent
TARGET = ROOT / "private" / "candidates.json"

ROLE = re.compile(r"machine learning|\bML\b|\bAI\b|data (engineer|analyst|scientist)|analytics engineer", re.I)
SENIOR = re.compile(r"\b(senior|sr|staff|lead|principal|manager|director|head|architect|intern|III|IV)\b", re.I)
INDIA = re.compile(r"(?i:india|bengaluru|bangalore|pune|indore|hyderabad|mumbai|gurgaon|gurugram|noida|chennai|delhi)|\bIN\b")
ANYWHERE = re.compile(r"anywhere|worldwide|global|\bAPAC\b", re.I)
YEARS = re.compile(r"(\d{1,2})\s*(?:\+|-|to|\u2013)?\s*\d{0,2}\s*\+?\s*(?:years|yrs)[^.]{0,60}?(?:experience|exp\b|hands|industry|professional|working|building)", re.I)


def get(url):
    request = urllib.request.Request(url, headers={"User-Agent": "client"})
    with urllib.request.urlopen(request, timeout=40) as response:
        return json.load(response)


def greenhouse(company):
    for job in get(f"https://boards-api.greenhouse.io/v1/boards/{company}/jobs?content=true")["jobs"]:
        yield job["title"], job["location"]["name"], job.get("content", ""), job["absolute_url"]


def lever(company):
    for job in get(f"https://api.lever.co/v0/postings/{company}?mode=json"):
        place = " ".join(filter(None, [job.get("categories", {}).get("location"), job.get("workplaceType"), job.get("country")]))
        body = job.get("description", "") + " ".join(part["content"] for part in job.get("lists", [])) + job.get("additional", "")
        yield job["text"], place, body, job["hostedUrl"]


def ashby(company):
    for job in get(f"https://api.ashbyhq.com/posting-api/job-board/{company}")["jobs"]:
        place = job.get("location", "") + (" remote" if job.get("isRemote") else "")
        yield job["title"], place, job.get("descriptionHtml", ""), job["jobUrl"]


READERS = {"greenhouse": greenhouse, "lever": lever, "ashby": ashby}


def read(board):
    source, company = board
    try:
        return board, list(READERS[source](company))
    except (OSError, ValueError, KeyError, TypeError):
        return board, None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-years", type=int, default=3, help="drop roles asking for more experience")
    limit = parser.parse_args().max_years

    boards = json.loads((ROOT / "boards.json").read_text(encoding="utf-8"))
    with ThreadPoolExecutor(12) as pool:
        results = list(pool.map(read, [(source, c) for source, companies in boards.items() for c in companies]))

    total, matches, failed = 0, [], []
    for (source, company), jobs in results:
        if jobs is None:
            failed.append(f"{source}/{company}")
            continue
        total += len(jobs)
        for title, place, body, url in jobs:
            remote_abroad = "remote" in place.lower() and ANYWHERE.search(place)
            if not ROLE.search(title) or SENIOR.search(title) or not (INDIA.search(place) or remote_abroad):
                continue
            text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(body)))
            years = [int(y) for y in YEARS.findall(text)]
            minimum = min(years) if years else None
            if minimum is not None and minimum > limit:
                continue
            matches.append({"company": company, "title": title, "location": place, "source": source.title(),
                            "min_years": minimum, "url": url, "description": text})

    TARGET.parent.mkdir(exist_ok=True)
    TARGET.write_text(json.dumps(matches, indent=1), encoding="utf-8")
    print(f"{total} live listings, {len(matches)} matches -> {TARGET}")
    if failed:
        print(f"{len(failed)} boards not read: {', '.join(failed)}")


if __name__ == "__main__":
    main()

# job_hunting

A twice-daily job search workflow run by Claude agents. You approve every application.

## How a run works

1. Search job sites for roles matching your search rules.
2. Filter duplicates, already-seen jobs, poor fits and likely scams.
3. Score each job 0-100 against your resume.
4. Draft form answers for good matches. Nothing is invented.
5. You approve a shortlist.
6. Approved jobs are applied to and logged.

Each run also updates application statuses from Gmail (read-only) and the job sites' status pages. Connect Gmail in the Claude app to enable this.

## Tailored resumes

Ask for a resume tailored to any job on a shortlist. It rewords and reorders what you have, never adds experience, and shows you a preview with the changes. It is used only after you approve it. No API key is needed.

## Setup

1. Run `pip install python-docx`, then create `private/resume/`, `private/shortlists/` and `private/logs/`.
2. Put your resume in `private/resume/`.
3. Copy the files in `templates/` into `private/`, drop `.example` from the names, and fill them in.
4. Schedule `prompts/daily-run.md` twice a day in the Claude app.

The PC and the Claude app must be on at run time.

## Job boards

`python fetch_jobs.py` reads open roles from the companies in `boards.json`. Add a company by its board name, for example `acme` in `jobs.lever.co/acme`. Each daily run uses it.

## Dashboard

Run `python dashboard.py`, then open `private/dashboard.html`. Each daily run refreshes it. The Apply, Tailor resume and Skip buttons copy a message for you to paste into the Claude chat.

## Privacy

Everything personal lives in `private/`, which Git ignores. Run `git status` before every commit.

## Manual applications

Applications on Indeed are left to you.

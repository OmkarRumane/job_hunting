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

Ask for a resume tailored to any job on a shortlist. It rewords and reorders what you have, never adds experience, and shows you a preview with the changes. It is used only after you approve it.

In the Claude chat this needs no API key. You can also do it in the local app with your own key, without Claude Code.

## App

```
python app.py
```

This opens the dashboard at `http://localhost:8765`. Tailor resume opens a form: check the job description (paste it if empty), pick Gemini or Claude, read the draft, edit it if you want, then approve or reject it. Approving saves a `.docx` in `private/resume/tailored/`; nothing is sent to the employer.

### Add your own key

Copy `templates/env.example` to `private/.env` and fill in one or both keys. Restart the app after changing it.

| Provider | Cost | Get a key | Your data |
|---|---|---|---|
| Gemini | Free tier with rate limits, paid tier available | https://aistudio.google.com/apikey | Free tier: Google may use what you send to improve its products. Paid tier: not used. |
| Claude | Paid per use, billed separately from a Claude Pro subscription | https://platform.claude.com/ | See Anthropic's commercial terms. Claude Opus keeps data for 30 days. |

Prices and limits change, so check the provider's pricing page. To use a different model, set `GEMINI_MODEL` or `CLAUDE_MODEL`.

Your name, email, phone number and links are removed before the resume is sent, and added back on your PC. The rest of the resume, including employer names, is sent. The app listens only on your own computer.

## Setup

1. Run `pip install -r requirements.txt`, then create `private/resume/`, `private/shortlists/` and `private/logs/`.
2. Put your resume in `private/resume/`.
3. Copy the files in `templates/` into `private/`, drop `.example` from the names, and fill them in.
4. Schedule `prompts/daily-run.md` twice a day in the Claude app.

The PC and the Claude app must be on at run time.

## Job boards

`python fetch_jobs.py` reads open roles from the companies in `boards.json`. Add a company by its board name, for example `acme` in `jobs.lever.co/acme`. Each daily run uses it.

## Dashboard

Run `python app.py`, or `python dashboard.py` and open `private/dashboard.html` for a read-only file. Each daily run refreshes it. The Apply and Skip buttons copy a message for you to paste into the Claude chat. So does Tailor resume in the file version.

## Privacy

Everything personal lives in `private/`, which Git ignores. Run `git status` before every commit.

## Manual applications

Applications on Indeed are left to you.

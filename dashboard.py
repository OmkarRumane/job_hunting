"""Builds private/dashboard.html from private/tracker.csv."""
import csv
import sys
from collections import Counter
from datetime import date, datetime, timedelta
from html import escape
from pathlib import Path

ROOT = Path(__file__).parent
SOURCE = Path(sys.argv[1]) if __name__ == "__main__" and len(sys.argv) > 1 else ROOT / "private" / "tracker.csv"
TARGET = SOURCE.with_name("dashboard.html")
DAYS = 14
FOLLOW_UP_DAYS = 7
MIN_SAMPLE = 5

CSS = """
:root{color-scheme:light dark;--bg:#f9f9f7;--card:#fcfcfb;--ink:#0b0b0b;--muted:#52514e;--line:#e1e0d9;--bar:#2a78d6}
@media (prefers-color-scheme:dark){:root{--bg:#0d0d0d;--card:#1a1a19;--ink:#fff;--muted:#c3c2b7;--line:#2c2c2a;--bar:#3987e5}}
body{font:14px/1.45 system-ui,sans-serif;background:var(--bg);color:var(--ink);max-width:1040px;margin:auto;padding:24px}
h1{font-size:22px;margin:0}h2{font-size:15px;margin:0 0 12px}h3{font-size:13px;margin:12px 0 4px}.muted{color:var(--muted)}
section{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:16px;margin-top:16px;overflow-x:auto}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}.tiles section b{display:block;font-size:28px}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:0 16px}
ul{margin:0;padding-left:18px}li{margin:4px 0}
.row{display:grid;grid-template-columns:100px 1fr 32px;gap:8px;align-items:center;margin:6px 0}
.row i{display:block;height:14px;background:var(--bar);border-radius:0 4px 4px 0}
.cols{display:flex;gap:2px;align-items:flex-end;height:150px}.col{flex:1;text-align:center;font-size:11px;color:var(--muted)}
.col i{display:block;margin:2px auto;width:70%;max-width:24px;background:var(--bar);border-radius:4px 4px 0 0}
table{border-collapse:collapse;width:100%}td,th{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line)}
a{color:inherit}button{font:inherit;font-size:12px;padding:4px 8px;margin:2px 4px 2px 0;background:var(--bg);color:var(--ink);border:1px solid var(--line);border-radius:6px;cursor:pointer}
#toast{position:fixed;left:50%;bottom:16px;transform:translateX(-50%);background:var(--ink);color:var(--bg);padding:10px 14px;border-radius:8px;max-width:90%}
input,select{font:inherit;padding:6px 8px;margin:0 8px 12px 0;background:var(--bg);color:var(--ink);border:1px solid var(--line);border-radius:6px}
"""

SCRIPT = """
const q=document.getElementById('q'),s=document.getElementById('s'),rows=[...document.querySelectorAll('#jobs tbody tr[data-s]')];
function filter(){let n=0;for(const r of rows){const ok=(!s.value||r.dataset.s===s.value)&&r.textContent.toLowerCase().includes(q.value.toLowerCase());r.hidden=!ok;n+=ok}
document.getElementById('n').textContent=n+' of '+rows.length+' jobs'}
q.oninput=s.onchange=filter;filter();
const toast=document.getElementById('toast');let timer;
function say(label,message){toast.textContent=label;const box=document.createElement('input');box.readOnly=true;box.value=message;box.setAttribute('aria-label','Message to copy');
box.style.cssText='display:block;width:70vw;max-width:640px;margin:6px 0 0';toast.append(box);toast.hidden=false;box.select();clearTimeout(timer);timer=setTimeout(()=>toast.hidden=true,15000);return box}
function legacyCopy(box){box.select();try{return document.execCommand('copy')}catch{return false}}
document.addEventListener('click',async e=>{const b=e.target.closest('button[data-msg]');if(!b)return;const m=b.dataset.msg,done='Copied. Paste it into the Claude chat.';
try{await navigator.clipboard.writeText(m);say(done,m)}
catch{const box=say('Select and copy this, then paste it into the Claude chat.',m);if(legacyCopy(box))toast.firstChild.textContent=done}});
"""


def load():
    if not SOURCE.exists():
        return []
    with SOURCE.open(encoding="utf-8-sig", newline="") as handle:
        return [{k: (v or "").strip() for k, v in row.items() if k} for row in csv.DictReader(handle)]


def status(row):
    return row.get("status", "").lower()


def day(value):
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def is_applied(row):
    return bool(row.get("date_applied")) or status(row) in ("applied", "replied", "interview", "offer")


def is_positive(row):
    return status(row) in ("replied", "interview", "offer")


def heard_back(row):
    return is_positive(row) or (status(row) == "rejected" and is_applied(row))


def percent(part, whole):
    return f"{100 * part / whole:.0f}%" if whole else "-"


def link(row):
    title = escape(row.get("title", ""))
    url = row.get("url", "")
    if url.startswith(("http://", "https://")):
        return f'<a href="{escape(url)}" target="_blank" rel="noopener">{title}</a>'
    return title


def table(headers, rows, empty):
    head = "".join(f"<th>{h}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table><tr>{head}</tr>{body}</table>" if rows else f'<div class="muted">{empty}</div>'


def bars(items, top):
    return "".join(
        f'<div class="row"><span>{escape(n)}</span><div><i style="width:{100 * v / max(top, 1):.1f}%"></i></div><span>{label}</span></div>'
        for n, v, label in items
    )


def last_run():
    stamps = []
    for path in SOURCE.parent.joinpath("logs").glob("*.md"):
        try:
            stamps.append(datetime.strptime(path.stem, "%Y-%m-%d-%H%M"))
        except ValueError:
            continue
    return f"{max(stamps):%d %b, %H:%M}" if stamps else "no run yet"


def buttons(row, choices):
    job = f'{row.get("title", "")} at {row.get("company", "")}'
    if row.get("url"):
        job += f' ({row["url"]})'
    messages = {"Apply": "Apply to", "Tailor resume": "Tailor my resume for", "Skip": "Skip"}
    return "".join(f'<button type="button" data-url="{escape(row.get("url", ""))}" data-msg="{escape(f"{messages[c]} {job}")}">{c}</button>' for c in choices)


def actions(waiting, blocked, due, interviews):
    groups = [
        ("Approve or skip", waiting, "score", "Score"),
        ("Blocked - apply yourself", blocked, "notes", "Why"),
        (f"Follow up - no reply in {FOLLOW_UP_DAYS}+ days", due, "date_applied", "Applied on"),
        ("Interviews and offers", interviews, "next_step", "Next step"),
    ]
    html = ""
    for name, items, key, header in groups:
        if items:
            rows = [[escape(r.get("company", "")), link(r), escape(r.get(key, ""))] for r in items]
            headers = ["Company", "Role", header]
            choices = {"score": ["Apply", "Tailor resume", "Skip"], "notes": ["Tailor resume", "Skip"]}.get(key)
            if choices:
                headers.append("Actions")
                rows = [cells + [buttons(r, choices)] for cells, r in zip(rows, items)]
            html += f"<h3>{name} ({len(items)})</h3>" + table(headers, rows, "")
    return html or '<div class="muted">Nothing needs you right now.</div>'


def insights(rows, applied, sources, today):
    if not rows:
        return ["No jobs yet. Insights appear after the first run."]
    result = []
    dates = [day(r.get("date_applied", "")) for r in applied]
    this_week = sum(bool(d) and 0 <= (today - d).days < 7 for d in dates)
    last_week = sum(bool(d) and 7 <= (today - d).days < 14 for d in dates)
    result.append(f"{this_week} applications in the last 7 days, {last_week} in the 7 days before.")
    if len(applied) < MIN_SAMPLE:
        result.append(f"Reply rates mean little until you have at least {MIN_SAMPLE} applications.")
        return result
    result.append(f"{percent(sum(map(heard_back, applied)), len(applied))} of applications got any answer; "
                  f"{percent(sum(map(is_positive, applied)), len(applied))} got a positive one.")
    ranked = [(sum(map(is_positive, v)) / len(v), k) for k, v in
              ((k, [r for r in group if is_applied(r)]) for k, group in sources.items()) if len(v) >= MIN_SAMPLE]
    if ranked and max(ranked)[0] > 0:
        rate, name = max(ranked)
        result.append(f"Best source so far: {escape(name)}, with {100 * rate:.0f}% positive replies.")
    return result


def build(rows):
    today = date.today()
    applied = [r for r in rows if is_applied(r)]
    positive = [r for r in rows if is_positive(r)]
    interviews = [r for r in rows if status(r) in ("interview", "offer")]
    offers = [r for r in rows if status(r) == "offer"]
    rejected = [r for r in rows if status(r) == "rejected"]
    waiting = sorted((r for r in rows if status(r) == "found"), key=lambda r: r.get("score", "").zfill(3), reverse=True)
    blocked = [r for r in rows if status(r) == "blocked"]
    due = [r for r in rows if status(r) == "applied" and (d := day(r.get("date_applied", ""))) and (today - d).days >= FOLLOW_UP_DAYS]
    sources = {}
    for r in rows:
        sources.setdefault(r.get("source") or "unknown", []).append(r)

    tiles = [
        ("Jobs found", len(rows)),
        ("Waiting for you", len(waiting)),
        ("Applied today", sum(day(r.get("date_applied", "")) == today for r in rows)),
        ("Applied total", len(applied)),
        ("Interviews", len(interviews)),
        ("Rejections", len(rejected)),
        ("Blocked", len(blocked)),
        ("Answer rate", percent(sum(map(heard_back, applied)), len(applied))),
    ]
    tile_html = "".join(f'<section><span class="muted">{n}</span><b>{v}</b></section>' for n, v in tiles)

    stages = [("Found", len(rows)), ("Applied", len(applied)), ("Positive reply", len(positive)),
              ("Interview", len(interviews)), ("Offer", len(offers))]
    funnel = bars([(n, v, str(v)) for n, v in stages], len(rows))

    per_day = Counter(day(r.get("date_applied", "")) for r in rows)
    days = [today - timedelta(d) for d in range(DAYS - 1, -1, -1)]
    peak = max([per_day[d] for d in days] + [1])
    columns = "".join(
        f'<div class="col" title="{d:%d %b}: {per_day[d]} applied">{per_day[d] or ""}'
        f'<i style="height:{100 * per_day[d] / peak:.0f}px"></i>{d.day}</div>'
        for d in days
    )

    source_rows = []
    for name, group in sorted(sources.items(), key=lambda item: -len(item[1])):
        sent = [r for r in group if is_applied(r)]
        source_rows.append([escape(name), len(group), len(sent), sum(map(is_positive, sent)),
                            sum(status(r) == "rejected" for r in group), sum(status(r) == "blocked" for r in group),
                            percent(sum(map(is_positive, sent)), len(sent))])
    source_bars = bars([(n, len(g), str(len(g))) for n, g in sorted(sources.items(), key=lambda i: -len(i[1]))],
                       max(map(len, sources.values()), default=1))

    def listing(items, key, header, empty):
        return table(["Company", "Role", "Source", header],
                     [[escape(r.get("company", "")), link(r), escape(r.get("source", "")), escape(r.get(key, ""))] for r in items], empty)

    ordered = sorted(rows, key=lambda r: max(r.get("date_applied", ""), r.get("date_found", "")), reverse=True)
    all_rows = "".join(
        f'<tr data-s="{escape(status(r))}">' + "".join(f"<td>{c}</td>" for c in [
            escape(r.get("date_found", "")), escape(r.get("company", "")), link(r), escape(r.get("location", "")),
            escape(r.get("source", "")), escape(r.get("score", "")), escape(status(r)), escape(r.get("next_step", "")),
        ]) + "</tr>"
        for r in ordered
    )
    options = "".join(f"<option>{escape(s)}</option>" for s in sorted({status(r) for r in rows} - {""}))
    insight_html = "".join(f"<li>{i}</li>" for i in insights(rows, applied, sources, today))

    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Job hunt progress</title><style>{CSS}</style></head><body>
<h1>Job hunt progress</h1><div class="muted">Updated {datetime.now():%d %b %Y, %H:%M} - last search run: {last_run()}</div>
<div class="tiles">{tile_html}</div>
<section><h2>What needs you</h2><p class="muted">Buttons copy a message. Paste it into the Claude chat.</p>{actions(waiting, blocked, due, interviews)}</section>
<section><h2>Insights</h2><ul>{insight_html}</ul></section>
<div class="two">
<section><h2>Pipeline</h2>{funnel}</section>
<section><h2>Jobs found by site</h2>{source_bars or '<div class="muted">No jobs yet.</div>'}</section>
</div>
<section><h2>Applications per day, last {DAYS} days</h2><div class="cols">{columns}</div></section>
<section><h2>Job site breakdown</h2>{table(["Site", "Found", "Applied", "Positive", "Rejected", "Blocked", "Positive rate"], source_rows, "No jobs yet.")}</section>
<section><h2>Blocked jobs</h2>{listing(blocked, "notes", "Why", "Nothing blocked.")}</section>
<section><h2>Rejections</h2>{listing(rejected, "notes", "Notes", "No rejections.")}</section>
<section id="jobs"><h2>All jobs</h2><input id="q" type="search" placeholder="Search company, role, place" aria-label="Search jobs">
<select id="s" aria-label="Status"><option value="">All statuses</option>{options}</select><span id="n" class="muted"></span>
<table><thead><tr><th>Found</th><th>Company</th><th>Role</th><th>Location</th><th>Site</th><th>Score</th><th>Status</th><th>Next step</th></tr></thead><tbody>{all_rows}</tbody></table></section>
<div id="toast" role="status" hidden></div>
<script>{SCRIPT}</script></body></html>"""


if __name__ == "__main__":
    TARGET.write_text(build(load()), encoding="utf-8")
    print(TARGET)

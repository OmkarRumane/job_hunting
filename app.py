"""Local job hunt app: the dashboard plus resume tailoring. Run `python app.py`."""
import argparse
import html
import os
import secrets
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlsplit

import dashboard
import tailor

TOKEN = secrets.token_urlsafe(24)
STYLE = """textarea{width:100%;min-height:220px;font:inherit;padding:8px;background:var(--bg);color:var(--ink);border:1px solid var(--line);border-radius:6px}
article{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:24px}
.center{text-align:center}article h1{text-align:center}.warn{border:2px solid #d9822b;border-radius:8px;padding:12px}
form.inline{display:inline}button[disabled]{opacity:.5}"""
SCRIPT = """document.addEventListener('click',e=>{const b=e.target.closest('button[data-msg]');if(!b||!b.dataset.msg.startsWith('Tailor'))return;
e.stopImmediatePropagation();location.href='/tailor?url='+encodeURIComponent(b.dataset.url)},true);"""


def page(title, body):
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{html.escape(title)}</title><style>{dashboard.CSS}{STYLE}</style></head><body>"
            f'<p><a href="/">Back to dashboard</a></p><h1>{html.escape(title)}</h1>{body}</body></html>')


def hidden(url):
    return f'<input type="hidden" name="token" value="{TOKEN}"><input type="hidden" name="url" value="{html.escape(url)}">'


def tailor_form(url, job_text="", error=""):
    row = tailor.job(url)
    options = "".join(
        f'<option value="{key}">{p["label"]}{" - key found" if os.environ.get(p["key"]) else " - no key"}</option>'
        for key, p in sorted(tailor.PROVIDERS.items(), key=lambda item: not os.environ.get(item[1]["key"])))
    notice = f'<p class="warn">{html.escape(error)}</p>' if error else ""
    return page(f"Tailor resume: {row['title']} at {row['company']}", f"""{notice}
<p class="muted">Your resume text and this job description are sent to the provider you pick. Name, email, phone and links are removed first.
On Gemini's free tier Google may use what you send to improve its products.</p>
<form method="post" action="/tailor" onsubmit="const b=this.querySelector('button');b.disabled=true;b.textContent='Writing, this can take a minute...'">
{hidden(url)}<p><label>Job description<br><textarea name="job" required>{html.escape(job_text or tailor.description(url))}</textarea></label></p>
<select name="provider" aria-label="Provider">{options}</select> <button type="submit">Create draft</button></form>""")


def review(url):
    row = tailor.job(url)
    content = (tailor.OUT / f"{tailor.slug(row)}-preview.html").read_text(encoding="utf-8")
    _, draft = tailor.load_draft(url)
    # A textarea drops one leading newline, so the added one keeps the text unchanged.
    editor = f"""<h2>Edit</h2>
<p class="muted">Start a line with ## for a section, ### for a role or project, or - for a bullet. Delete a line to remove it.</p>
<form method="post" action="/save">{hidden(url)}
<p><label>Name and contact lines<br><textarea name="header" required style="min-height:90px">
{html.escape(chr(10).join(draft["header"]))}</textarea></label></p>
<p><label>Resume<br><textarea name="body" required style="min-height:420px">
{html.escape(tailor.to_text(draft["blocks"]))}</textarea></label></p>
<button type="submit">Save changes</button> <button type="submit" formaction="/approve">Approve this resume</button></form>"""
    reject = f'<form class="inline" method="post" action="/reject">{hidden(url)}<button type="submit">Reject and delete draft</button></form>'
    again = f'<a href="/tailor?url={quote(url, safe="")}">Try again (replaces this draft)</a>'
    return page(f"Draft: {row['title']} at {row['company']}", f"{content}{editor}<p>{reject} {again}</p>")


class Handler(BaseHTTPRequestHandler):
    def reply(self, body, status=HTTPStatus.OK):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(data)

    def redirect(self, location):
        self.send_response(HTTPStatus.SEE_OTHER)
        self.send_header("Location", location)
        self.end_headers()

    def local(self):
        if self.headers.get("Host", "").split(":")[0] in ("localhost", "127.0.0.1"):
            return True
        self.reply(page("Forbidden", ""), HTTPStatus.FORBIDDEN)
        return False

    def do_GET(self):
        if not self.local():
            return
        parts = urlsplit(self.path)
        url = parse_qs(parts.query).get("url", [""])[0]
        try:
            if parts.path == "/":
                self.reply(dashboard.build(dashboard.load())
                           .replace("Buttons copy a message. Paste it into the Claude chat.",
                                    "Tailor resume opens here. Apply and Skip copy a message for the Claude chat.")
                           .replace("</body>", f"<script>{SCRIPT}</script></body>"))
            elif parts.path == "/tailor":
                self.reply(tailor_form(url))
            elif parts.path == "/review":
                self.reply(review(url))
            else:
                self.reply(page("Not found", ""), HTTPStatus.NOT_FOUND)
        except (tailor.TailorError, FileNotFoundError) as error:
            self.reply(page("Something is missing", f"<p>{html.escape(str(error))}</p>"), HTTPStatus.BAD_REQUEST)

    def do_POST(self):
        if not self.local():
            return
        length = min(int(self.headers.get("Content-Length") or 0), 200_000)
        form = {k: v[0] for k, v in parse_qs(self.rfile.read(length).decode("utf-8")).items()}
        if not secrets.compare_digest(form.get("token", "").encode(), TOKEN.encode()):
            self.reply(page("Page expired", "<p>Reload the dashboard and try again.</p>"), HTTPStatus.FORBIDDEN)
            return
        url = form.get("url", "")
        try:
            if self.path == "/tailor":
                try:
                    tailor.tailor(url, form.get("provider", ""), form.get("job", ""))
                except (tailor.TailorError, ImportError) as error:
                    self.reply(tailor_form(url, form.get("job", ""), str(error)))
                    return
                self.redirect(f"/review?url={quote(url, safe='')}")
            elif self.path == "/save":
                tailor.edit(url, form.get("header", ""), form.get("body", ""))
                self.redirect(f"/review?url={quote(url, safe='')}")
            elif self.path == "/approve":
                tailor.edit(url, form.get("header", ""), form.get("body", ""))
                name = tailor.approve(url)
                self.reply(page("Resume approved", f"<p>Saved as private/resume/tailored/{html.escape(name)}. "
                                                   "It has not been sent anywhere.</p>"))
            elif self.path == "/reject":
                tailor.reject(url)
                self.redirect("/")
            else:
                self.reply(page("Not found", ""), HTTPStatus.NOT_FOUND)
        except (tailor.TailorError, OSError) as error:
            self.reply(page("That did not work", f"<p>{html.escape(str(error))}</p>"), HTTPStatus.BAD_REQUEST)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    tailor.load_env()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    address = f"http://localhost:{args.port}/"
    print(f"Job hunt app running at {address} (Ctrl+C to stop)", flush=True)
    if not args.no_browser:
        webbrowser.open(address)
    server.serve_forever()


if __name__ == "__main__":
    main()

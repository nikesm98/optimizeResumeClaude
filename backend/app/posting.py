"""Get the job posting text, from a paste or a link, and strip anything hidden in it."""
import subprocess
import sys
import tempfile
from pathlib import Path

from .render import VENDOR  # also puts vendor/ on the import path


class PostingError(RuntimeError):
    pass


def from_text(raw):
    from posting_guard import guard
    text, findings = guard(raw, "auto")
    return _result(text, findings)


def from_url(url):
    from page_decode import decode_page
    from posting_guard import guard
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        out = Path(tmp) / "page.html"
        run = subprocess.run([sys.executable, str(VENDOR / "fetch_page.py"), url, "--out", str(out)],
                             capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        if run.returncode or not out.exists() or "HTTP 200" not in run.stdout:
            raise PostingError("That page could not be read. Paste the job description text instead.")
        text, findings = guard(decode_page(out.read_bytes()), "html")
    return _result(text, findings)


def _result(text, findings):
    if len(text.split()) < 40:
        raise PostingError("There is too little text to analyze. Paste the full job description.")
    if len(text) > 60000:
        raise PostingError("That is too long for one job description. Paste only the posting.")
    return {"text": text, "suspicious": findings["instruction_like"] + findings["invisible_text"],
            "verdict": findings["verdict"]}

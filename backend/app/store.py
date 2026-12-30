"""Everything the app remembers, as plain JSON files under data/."""
import json
import os
import re
import tempfile
import threading
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("RESUME_DATA", ROOT / "data"))
LOCK = threading.RLock()

DEFAULT_SETTINGS = {
    "provider": "codex",  # "codex" or "ollama"
    "codex_model": "",  # empty = whatever Codex CLI uses by default
    "ollama_model": "",
    "ollama_url": "http://127.0.0.1:11434",
}
EMPTY_PROFILE = {
    "identity": {"name": "", "phone": "", "email": "", "linkedin": "", "github": "", "location": ""},
    "entries": [], "facts": [], "skills": [], "known_gaps": [], "do_not_claim": [],
    "education": [], "certifications": [],
}


def read_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return json.loads(json.dumps(default))


def write_json(path, value):
    """Write to a temp file and swap it in, so a crash cannot leave half a file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def settings():
    saved = read_json(DATA / "settings.json", {})
    if saved.get("provider") == "claude":
        saved["provider"] = "codex"
    return {key: saved.get(key, default) for key, default in DEFAULT_SETTINGS.items()}


def save_settings(value):
    write_json(DATA / "settings.json", value)


def profile():
    return {**json.loads(json.dumps(EMPTY_PROFILE)), **read_json(DATA / "profile.json", {})}


def save_profile(value):
    write_json(DATA / "profile.json", value)


def approved_facts(prof):
    return [f for f in prof["facts"] if f.get("status") == "approved"]


def next_id(prefix, existing):
    used = [int(m.group(1)) for x in existing if (m := re.fullmatch(prefix + r"(\d+)", x))]
    return f"{prefix}{max(used, default=0) + 1}"


# --- applications -----------------------------------------------------------
STATUSES = ["analyzed", "drafted", "applied", "interview", "offer", "rejected", "withdrawn"]


def slugify(text):
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", text.lower())).strip("_")[:80]


def app_dir(app_id):
    if not re.fullmatch(r"[a-z0-9_]+", app_id):
        raise KeyError(app_id)
    return DATA / "applications" / app_id


def new_app(company, role):
    with LOCK:
        base = slugify(f"{company} {role}") or "application"
        app_id, n = base, 2
        while app_dir(app_id).exists():
            app_id, n = f"{base}_{n}", n + 1
        app_dir(app_id).mkdir(parents=True)
    return {"id": app_id, "company": company, "role": role, "date": date.today().isoformat(),
            "status": "analyzed", "notes": ""}


def load_app(app_id):
    path = app_dir(app_id) / "app.json"
    if not path.exists():
        raise KeyError(app_id)
    return read_json(path, {})


def save_app(app):
    write_json(app_dir(app["id"]) / "app.json", app)


def list_apps():
    folder = DATA / "applications"
    apps = [read_json(p, {}) for p in folder.glob("*/app.json")] if folder.exists() else []
    keys = ("id", "company", "role", "location", "date", "status", "score", "notes", "imported")
    rows = [{k: a.get(k) for k in keys} for a in apps]
    return sorted(rows, key=lambda a: (a["date"] or "", a["id"]), reverse=True)


# --- learning from edits ----------------------------------------------------
def remember_edits(pairs):
    if not pairs:
        return
    DATA.mkdir(parents=True, exist_ok=True)
    with LOCK, open(DATA / "learning.jsonl", "a", encoding="utf-8") as handle:
        for before, after in pairs:
            handle.write(json.dumps({"before": before, "after": after}, ensure_ascii=False) + "\n")


def recent_edits(limit=12):
    path = DATA / "learning.jsonl"
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()[-limit:] if x.strip()]

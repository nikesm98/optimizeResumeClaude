"""The local web server. Listens on this computer only."""
import logging
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import llm, pipeline, posting, render, scan, store

app = FastAPI(title="Resume Builder", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
workers = ThreadPoolExecutor(2)
jobs = {}
busy = set()
EXPECTED = (llm.LLMError, posting.PostingError, render.RenderError, scan.ScanError)


@app.middleware("http")
async def own_page_only(request: Request, call_next):
    """Other websites open in the browser cannot send this header, so they cannot change anything here."""
    if request.method not in ("GET", "HEAD") and request.headers.get("x-resume-app") != "1":
        return JSONResponse({"detail": "Request refused."}, 403)
    return await call_next(request)


def start(work, *args, key=None):
    """Run slow work in the background. `key` allows one job at a time per application."""
    with store.LOCK:
        if key in busy:
            raise HTTPException(409, "This application is already being worked on.")
        if key:
            busy.add(key)
    job_id = uuid.uuid4().hex
    jobs[job_id] = {"state": "running"}

    def run():
        try:
            jobs[job_id] = {"state": "done", "result": work(*args)}
        except EXPECTED as exc:
            jobs[job_id] = {"state": "failed", "error": str(exc)}
        except Exception as exc:
            logging.exception("job failed")
            jobs[job_id] = {"state": "failed", "error": f"Something went wrong: {exc}"}
        finally:
            busy.discard(key)

    workers.submit(run)
    return {"job": job_id}


def found(app_id):
    try:
        return store.load_app(app_id)
    except KeyError:
        raise HTTPException(404, "Application not found.")


@app.get("/api/jobs/{job_id}")
def job(job_id: str):
    if job_id not in jobs:
        raise HTTPException(404, "The app was restarted while this was running. Try again.")
    return jobs[job_id]


class Settings(BaseModel):
    provider: Literal["codex", "ollama"]
    codex_model: str = Field("", max_length=80, pattern=r"^[\w.\-\[\]]*$")
    ollama_model: str = Field("", max_length=120)
    ollama_url: str = "http://127.0.0.1:11434"


@app.get("/api/settings")
def get_settings():
    return {**store.settings(), "codex_found": bool(llm.codex_path())}


@app.put("/api/settings")
def put_settings(body: Settings):
    store.save_settings(body.model_dump())
    return get_settings()


# --- profile ----------------------------------------------------------------
class NewFact(BaseModel):
    entry: str
    text: str = Field(min_length=5, max_length=600)


class FactChange(BaseModel):
    text: Optional[str] = Field(None, min_length=5, max_length=600)
    status: Optional[Literal["approved", "pending"]] = None


class NewEntry(BaseModel):
    type: Literal["job", "internship", "student", "project"]
    title: str = Field(min_length=2, max_length=120)
    org: str = ""
    subtitle: str = ""
    location: str = ""
    dates: str = Field(min_length=4, max_length=60)
    stack: list[str] = []


class Skill(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    used: str = Field("", max_length=200)
    entry: str = ""


@app.get("/api/profile")
def get_profile():
    return store.profile()


class Identity(BaseModel):
    name: str
    email: str = ""
    phone: str = ""
    linkedin: str = ""
    github: str = ""
    location: str = ""


@app.put("/api/profile/identity")
def save_identity(body: Identity):
    with store.LOCK:
        prof = store.profile()
        prof["identity"].update(body.model_dump())
        store.save_profile(prof)
        return prof


@app.post("/api/profile/facts")
def add_fact(body: NewFact):
    with store.LOCK:
        prof = store.profile()
        if body.entry not in {"general"} | {e["id"] for e in prof["entries"]}:
            raise HTTPException(400, "Choose which job or project this belongs to.")
        prof["facts"].append({"id": store.next_id("f", [f["id"] for f in prof["facts"]]), "entry": body.entry,
                              "text": body.text.strip(), "status": "approved", "source": "Added by you"})
        store.save_profile(prof)
    return prof


@app.patch("/api/profile/facts/{fact_id}")
def change_fact(fact_id: str, body: FactChange):
    with store.LOCK:
        prof = store.profile()
        for fact in prof["facts"]:
            if fact["id"] == fact_id:
                fact.update({k: v for k, v in body.model_dump().items() if v is not None})
                store.save_profile(prof)
                return prof
    raise HTTPException(404, "Fact not found.")


@app.delete("/api/profile/facts/{fact_id}")
def delete_fact(fact_id: str):
    with store.LOCK:
        prof = store.profile()
        prof["facts"] = [f for f in prof["facts"] if f["id"] != fact_id]
        store.save_profile(prof)
    return prof


@app.post("/api/profile/entries")
def add_entry(body: NewEntry):
    with store.LOCK:
        prof = store.profile()
        entry = {"id": store.slugify(body.org or body.title)[:30] or "entry", **body.model_dump()}
        while entry["id"] in {e["id"] for e in prof["entries"]}:
            entry["id"] += "_2"
        first = 0 if body.type != "project" else len(prof["entries"])
        prof["entries"].insert(first, entry)  # jobs are listed newest first
        store.save_profile(prof)
    return prof


@app.post("/api/profile/skills")
def add_skill(body: Skill):
    with store.LOCK:
        prof = store.profile()
        name = body.name.strip()
        if name.lower() not in {s["name"].lower() for s in prof["skills"]}:
            prof["skills"].append({"name": name, "used": body.used.strip()})
        for entry in prof["entries"]:
            if entry["id"] == body.entry and name.lower() not in {t.lower() for t in entry["stack"]}:
                entry["stack"].append(name)
        prof["known_gaps"] = [g for g in prof["known_gaps"] if g.lower() != name.lower()]
        store.save_profile(prof)
    return prof


@app.delete("/api/profile/skills/{name:path}")
def delete_skill(name: str):
    with store.LOCK:
        prof = store.profile()
        prof["skills"] = [s for s in prof["skills"] if s["name"] != name]
        store.save_profile(prof)
    return prof


# --- project scan -----------------------------------------------------------
class ScanPreview(BaseModel):
    folder: str
    author: str = ""


class ScanSend(BaseModel):
    text: str = Field(min_length=20, max_length=40000)
    entry: str


@app.post("/api/scan/preview")
def scan_preview(body: ScanPreview):
    try:
        return scan.preview(body.folder.strip().strip('"'), body.author or None)
    except scan.ScanError as exc:
        raise HTTPException(400, str(exc))


@app.post("/api/scan/suggest")
def scan_suggest(body: ScanSend):
    return start(scan.suggest, body.text, body.entry)


# --- applications -----------------------------------------------------------
class NewApplication(BaseModel):
    text: str = Field("", max_length=200000)
    url: str = Field("", max_length=2000)


class DraftRequest(BaseModel):
    letter: bool = True


class Edited(BaseModel):
    class Entry(BaseModel):
        class Bullet(BaseModel):
            text: str
            fact_ids: list[str] = []
        entry_id: str
        bullets: list[Bullet]
        tech: list[str]

    class Group(BaseModel):
        label: str
        items: list[str]

    class Letter(BaseModel):
        class Point(BaseModel):
            label: str
            text: str
            fact_ids: list[str] = []
        opening: str
        motivation: str
        bullets: list[Point]
        gaps: str
        closing: str
    headline: str
    summary: str
    entries: list[Entry]
    skills: list[Group]
    letter: Optional[Letter] = None


class AppChange(BaseModel):
    status: Optional[Literal["analyzed", "drafted", "applied", "interview", "offer", "rejected", "withdrawn"]] = None
    notes: Optional[str] = Field(None, max_length=5000)


@app.get("/api/applications")
def applications():
    return store.list_apps()


@app.post("/api/applications")
def create(body: NewApplication):
    if body.url and not body.url.lower().startswith(("http://", "https://")):
        raise HTTPException(400, "Enter a full link starting with https://")
    if not body.url and not body.text.strip():
        raise HTTPException(400, "Paste a job description or a link.")
    return start(pipeline.analyze, body.text, body.url or None)


def current_file(data, name):
    return not data.get("pdf_error") and (
        not name.startswith("letter.") or not data.get("draft") or data["draft"].get("letter")
    )


@app.get("/api/applications/{app_id}")
def application(app_id: str):
    data = found(app_id)
    folder = store.app_dir(app_id)
    data["files"] = [n for n in ("cv.pdf", "letter.pdf", "cv.tex", "letter.tex") if current_file(data, n) and (folder / n).exists()]
    data.pop("ai_draft", None)
    data["entry_names"] = [{"id": e["id"], "name": ", ".join(x for x in (e["title"], e["org"]) if x)}
                           for e in store.profile()["entries"]]
    return data


@app.post("/api/applications/{app_id}/draft")
def make_draft(app_id: str, body: DraftRequest):
    found(app_id)
    return start(pipeline.draft, app_id, body.letter, key=app_id)


@app.post("/api/applications/{app_id}/analyze")
def analyze_again(app_id: str):
    found(app_id)
    return start(pipeline.reanalyze, app_id, key=app_id)


@app.put("/api/applications/{app_id}/draft")
def edit_draft(app_id: str, body: Edited):
    found(app_id)
    return start(pipeline.save_edits, app_id, body.model_dump(exclude_none=True), key=app_id)


@app.patch("/api/applications/{app_id}")
def change(app_id: str, body: AppChange):
    with store.LOCK:
        data = found(app_id)
        data.update({k: v for k, v in body.model_dump().items() if v is not None})
        store.save_app(data)
    return application(app_id)


@app.get("/api/applications/{app_id}/files/{name}")
def file(app_id: str, name: Literal["cv.pdf", "letter.pdf", "cv.tex", "letter.tex"], download: bool = False):
    data = found(app_id)
    path = store.app_dir(app_id) / name
    if not current_file(data, name) or not path.exists():
        raise HTTPException(404, "File not found.")
    who = store.slugify(store.profile()["identity"]["name"]) or "resume"
    nice = f"{who}_{'cover_letter' if name.startswith('letter') else 'cv'}_{store.slugify(data['company'])}{path.suffix}"
    return FileResponse(path, filename=nice, content_disposition_type="attachment" if download else "inline",
                        headers={"Cache-Control": "no-store"})


DIST = store.ROOT / "frontend" / "dist"
if DIST.exists():
    app.mount("/", StaticFiles(directory=DIST, html=True))

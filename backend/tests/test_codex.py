import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import llm, main, pipeline, render, store


class CodexTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(store, "DATA", Path(folder)))
        self.enterContext(patch.object(llm, "codex_path", return_value="codex"))
        self.client = TestClient(main.app, headers={"X-Resume-App": "1"})

    def test_settings(self):
        store.save_settings({"provider": "claude", "claude_model": "old", "ollama_model": "local"})
        settings = self.client.get("/api/settings").json()
        self.assertEqual(settings["provider"], "codex")
        self.assertEqual(settings["codex_model"], "")
        self.assertNotIn("claude_model", settings)
        settings["provider"] = "ollama"
        self.assertEqual(self.client.put("/api/settings", json=settings).status_code, 200)
        with patch.object(llm, "_ollama", return_value={}) as local:
            llm.ask("test", "prompt", {})
            local.assert_called_once()

    def test_cli(self):
        store.save_settings({"codex_model": "custom"})
        schema = pipeline.obj(answer=pipeline.STR)

        def run(args, **options):
            self.assertEqual(args[:2], ["codex", "exec"])
            self.assertIn("custom", args)
            self.assertIn("read-only", args)
            self.assertIn("--ephemeral", args)
            self.assertIn("private data", options["input"])
            self.assertNotIn("private data", str(args))
            spec = Path(args[args.index("--output-schema") + 1])
            self.assertEqual(json.loads(spec.read_text()), schema)
            Path(args[args.index("-o") + 1]).write_text('{"answer":"ok"}')
            return subprocess.CompletedProcess(args, 0, "ignored", "")

        with patch.object(subprocess, "run", side_effect=run) as runner:
            self.assertEqual(llm.ask("instructions", "private data", schema), {"answer": "ok"})
            self.assertFalse(Path(runner.call_args.kwargs["cwd"]).exists())

    def test_failures(self):
        for result in [subprocess.CompletedProcess([], 1, "", "private data"),
                       subprocess.CompletedProcess([], 0), subprocess.TimeoutExpired([], 1)]:
            with patch.object(subprocess, "run", side_effect=[result]):
                with self.assertRaises(llm.LLMError) as error:
                    llm.ask("test", "private data", pipeline.ANALYSIS)
                self.assertNotIn("private data", str(error.exception))

    def test_draft_survives_missing_latex(self):
        response = self.client.put("/api/profile/identity", json={"name": "Test", "email": "private@example.org"})
        self.assertEqual(response.status_code, 200)
        app = store.new_app("Company", "Role")
        app.update(posting={"text": "Build software"}, analysis={"keywords": [
            {"term": "Python", "priority": "required", "status": "partial"}]})
        store.save_app(app)
        (store.app_dir(app["id"]) / "cv.pdf").touch()
        draft = {"headline": "Engineer", "summary": "Software engineer.", "entries": [], "skills": []}
        with patch.object(llm, "ask", return_value=draft) as ask, patch.object(
                render, "compile_tex", side_effect=render.RenderError("No LaTeX")):
            pipeline.draft(app["id"], letter=False)
            self.assertIn("Python", ask.call_args.args[1])
            self.assertNotIn("private@example.org", ask.call_args.args[1])
        url = "/api/applications/" + app["id"]
        data = self.client.get(url).json()
        self.assertEqual(data["draft"]["headline"], "Engineer")
        self.assertEqual(data["files"], [])
        self.assertEqual(self.client.get(url + "/files/cv.pdf").status_code, 404)
        self.assertEqual(data["pdf_error"], "No LaTeX")

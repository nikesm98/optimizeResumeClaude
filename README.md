# Resume Builder

Paste a job description, see how well you fit, and get a one-page resume and cover letter built only from facts you approved.

## Start

1. Install Python 3.11+, Node.js 22.12+ or 24, Git and Codex CLI. The integration targets CLI 0.180.0. Run `codex login` in Terminal if `codex login status` shows you are signed out.
2. From the project root, run `.\start.bat` in Windows PowerShell or Command Prompt, or `zsh ./start.command` in macOS Terminal. You can also double-click the launcher. The app opens at http://127.0.0.1:8765. The initial setup needs internet access. Close the terminal window to stop the app.
3. In **My profile**, save contact details, add work and project entries, then add skills and approved facts. Include concrete outcomes and exact numbers you can defend.
4. In **Settings**, leave the Codex model blank for the CLI default or enter a supported model ID. The app ignores personal CLI configuration and starts an ephemeral read-only session per request. Older Claude settings switch to Codex automatically. Ollama selections are preserved.
5. For PDF export install MacTeX on macOS or MiKTeX on Windows, with LuaLaTeX, XeLaTeX and Poppler's `pdftotext` on PATH. Restart after installation. If LaTeX is missing, you can still review and edit the draft. Use **Edit → Save and rebuild** to retry export.

## How it works

1. **New resume**: the job description is cleaned of hidden text, then compared with your profile. The overall score is calculated in code from four part scores the AI gives.
2. **Write my resume**: the AI drafts from approved facts and must cite a fact for every resume line. Code then rejects numbers or named tools the cited facts do not contain, sends errors back once, and removes resume lines and letter bullets that still fail.
3. **PDF**: LaTeX builds the files, and the app checks page count, layout and the text an ATS would read.
4. **Edit**: you have the final say. Unsupported claims in your own edits are flagged, not removed. Your rewrites are saved and shown to the AI next time as style examples.
5. **Scan my work**: reads commit messages, file types, dependencies and the README of a Git project. You review the text before it is sent, and approve each suggested fact.

The checks cannot catch everything, such as an exaggerated verb. Always read the result before sending it.

## Your data

Everything personal is in `data/`, which Git ignores. **Back this folder up yourself.** The app only listens on this computer. Codex sends prompts to OpenAI. Analysis and drafting include profile evidence, education, skills, exclusions and job text. Drafts can include earlier edits and the fit analysis. Project scans send the reviewed summary, existing entry facts and skill names. Contact fields are excluded, but personal details typed into free text can still be sent.

## Using a local model instead of Codex

Install Ollama, download a model, then choose it in **Settings**. The checks stay the same.

## Code

| Path | What it does |
|---|---|
| `backend/app/pipeline.py` | The analyze and draft steps, and their AI instructions |
| `backend/app/grounding.py` | Checks claims against the profile |
| `backend/app/llm.py` | Codex CLI and Ollama |
| `backend/app/render.py` | LaTeX templates and PDF checks |
| `backend/app/scan.py` | Reads Git projects |
| `backend/vendor/` | Tools from the MIT-licensed ai-job-search project |
| `frontend/src/` | The web page. After changing it, run `npm run build` in `frontend/` |

Tests: `.venv\Scripts\python -m pip install -r requirements-dev.txt`, then `cd backend` and `..\.venv\Scripts\python -m pytest`.


On macOS run `.venv/bin/python -m pip install -r requirements-dev.txt` and then `cd backend && ../.venv/bin/python -m pytest`. The full suite includes real PDF generation. To run the Codex integration tests without TeX or a live account, use `../.venv/bin/python -m unittest discover -s tests -p test_codex.py` from `backend/`.



hey
# Resume Builder

Paste a job description, see how well you fit, and get a one-page resume and cover letter built only from facts you approved.

## Start

Double-click `start.bat`. It opens http://127.0.0.1:8765. Close the black window to stop the app.

Needs Python 3.11+, Node.js, Git, MiKTeX (LaTeX), and Claude Code signed in.

## How it works

1. **New resume**: the job description is cleaned of hidden text, then compared with your profile. The overall score is calculated in code from four part scores the AI gives.
2. **Write my resume**: the AI drafts from approved facts and must cite a fact for every resume line. Code then rejects numbers or named tools the cited facts do not contain, sends errors back once, and removes resume lines and letter bullets that still fail.
3. **PDF**: LaTeX builds the files, and the app checks page count, layout and the text an ATS would read.
4. **Edit**: you have the final say. Unsupported claims in your own edits are flagged, not removed. Your rewrites are saved and shown to the AI next time as style examples.
5. **Scan my work**: reads commit messages, file types, dependencies and the README of a Git project. You review the text before it is sent, and approve each suggested fact.

The checks cannot catch everything, such as an exaggerated verb. Always read the result before sending it.

## Your data

Everything personal is in `data/`, which Git ignores. **Back this folder up yourself.** The app only listens on this computer. The AI you choose receives your approved facts, education, skills and the job description, not your phone number or email.

## Using a local model instead of Claude

Install Ollama, download a model, then choose it in **Settings**. The checks stay the same.

## Code

| Path | What it does |
|---|---|
| `backend/app/pipeline.py` | The analyze and draft steps, and their AI instructions |
| `backend/app/grounding.py` | Checks claims against the profile |
| `backend/app/llm.py` | Claude Code and Ollama |
| `backend/app/render.py` | LaTeX templates and PDF checks |
| `backend/app/scan.py` | Reads Git projects |
| `backend/vendor/` | Tools from the MIT-licensed ai-job-search project |
| `frontend/src/` | The web page. After changing it, run `npm run build` in `frontend/` |

Tests: `.venv\Scripts\python -m pip install -r requirements-dev.txt`, then `cd backend` and `..\.venv\Scripts\python -m pytest`.

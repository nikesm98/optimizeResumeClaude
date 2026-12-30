#!/bin/zsh
set -e
cd "${0:A:h}"
export PATH="/Library/TeX/texbin:/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"
[[ -x .venv/bin/python ]] || python3 -m venv .venv
if ! .venv/bin/python -c 'import fastapi, uvicorn' 2>/dev/null; then
  .venv/bin/python -m pip install -r requirements.txt
elif ! .venv/bin/python -c 'import pypdf' 2>/dev/null && command -v lualatex >/dev/null; then
  .venv/bin/python -m pip install -r requirements.txt
fi
if [[ ! -f frontend/dist/index.html ]] || [[ -n "$(find frontend/src -newer frontend/dist/index.html -print -quit)" ]]; then
  (cd frontend && npm ci && npm run build)
fi
(sleep 2; open http://127.0.0.1:8765) &
exec .venv/bin/python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8765

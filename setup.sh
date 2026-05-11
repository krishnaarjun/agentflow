#!/usr/bin/env bash
set -e

echo ""
echo "  AgentFlow - AI Agent Orchestration Platform"
echo "  --------------------------------------------"
echo ""

# Detect python (Windows uses 'python', Unix uses 'python3')
PYTHON=""
for cmd in python3 python; do
  if command -v "$cmd" &>/dev/null; then
    # Make sure it's actually Python 3
    VER=$("$cmd" -c "import sys; print(sys.version_info.major)" 2>/dev/null || echo "0")
    if [ "$VER" = "3" ]; then
      PYTHON="$cmd"
      break
    fi
  fi
done

if [ -z "$PYTHON" ]; then
  echo "ERROR: Python 3 not found. Install from https://python.org"
  exit 1
fi
echo "  Using Python: $PYTHON ($($PYTHON --version))"

# Check node
if ! command -v node &>/dev/null; then
  echo "ERROR: Node.js not found. Install from https://nodejs.org"
  exit 1
fi
echo "  Using Node:   $(node --version)"
echo ""

# ── Backend ────────────────────────────────────────────────────────────────────
echo "Installing backend dependencies..."
cd backend

if [ ! -f ".env" ]; then
  cp .env.example .env
  echo ""
  echo "  IMPORTANT: Edit backend/.env and fill in:"
  echo "    OPENAI_API_KEY=sk-...   (or ANTHROPIC_API_KEY)"
  echo "    TELEGRAM_BOT_TOKEN=...  (from @BotFather on Telegram)"
  echo ""
fi

# Create venv
$PYTHON -m venv .venv

# Activate venv — handle both Windows Git Bash and Unix
if [ -f ".venv/Scripts/activate" ]; then
  # Windows (Git Bash)
  source .venv/Scripts/activate
else
  # Unix/macOS
  source .venv/bin/activate
fi

pip install -q --upgrade pip
pip install -q -r requirements.txt
cd ..

# ── Frontend ───────────────────────────────────────────────────────────────────
echo "Installing frontend dependencies..."
cd frontend
npm install --silent
cd ..

# ── Done ───────────────────────────────────────────────────────────────────────
echo ""
echo "  Setup complete!"
echo ""

# Detect OS for correct activation instructions
if [ -f "backend/.venv/Scripts/activate" ]; then
  echo "  Windows (Git Bash / PowerShell):"
  echo ""
  echo "    Terminal 1 — Backend:"
  echo "      cd backend"
  echo "      .venv\\Scripts\\activate"
  echo "      uvicorn main:app --reload"
  echo ""
  echo "    Terminal 2 — Frontend:"
  echo "      cd frontend"
  echo "      npm run dev"
  echo ""
  echo "    PowerShell users: if activation is blocked, run:"
  echo "      Set-ExecutionPolicy -Scope CurrentUser RemoteSigned"
else
  echo "  Unix/macOS:"
  echo ""
  echo "    Terminal 1 — Backend:"
  echo "      cd backend && source .venv/bin/activate && uvicorn main:app --reload"
  echo ""
  echo "    Terminal 2 — Frontend:"
  echo "      cd frontend && npm run dev"
  echo ""
fi

echo "  Then open: http://localhost:5173"
echo ""

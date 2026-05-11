@echo off
echo.
echo   AgentFlow - AI Agent Orchestration Platform
echo   --------------------------------------------
echo.

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found. Install from https://python.org
    pause
    exit /b 1
)
for /f "tokens=*" %%i in ('python --version') do echo   Using %%i

:: Check Node
node --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Node.js not found. Install from https://nodejs.org
    pause
    exit /b 1
)
for /f "tokens=*" %%i in ('node --version') do echo   Using Node %%i
echo.

:: Backend
echo Installing backend dependencies...
cd backend

if not exist ".env" (
    copy .env.example .env
    echo.
    echo   IMPORTANT: Edit backend\.env and fill in:
    echo     OPENAI_API_KEY=sk-...   ^(or ANTHROPIC_API_KEY^)
    echo     TELEGRAM_BOT_TOKEN=...  ^(from @BotFather on Telegram^)
    echo.
)

python -m venv .venv
call .venv\Scripts\activate.bat
pip install -q --upgrade pip
pip install -q -r requirements.txt
cd ..

:: Frontend
echo Installing frontend dependencies...
cd frontend
call npm install --silent
cd ..

echo.
echo   Setup complete!
echo.
echo   Open TWO terminals and run:
echo.
echo   Terminal 1 ^(Backend^):
echo     cd backend
echo     .venv\Scripts\activate
echo     uvicorn main:app --reload
echo.
echo   Terminal 2 ^(Frontend^):
echo     cd frontend
echo     npm run dev
echo.
echo   Then open: http://localhost:5173
echo.
pause

@echo off
:: ═══════════════════════════════════════════════════════════════
::  Sigmatic RAGAS Evaluation — Windows Run Script (Playwright)
::  Target: https://staging.sigmatic.ai/dashboard/
:: ═══════════════════════════════════════════════════════════════
title Sigmatic RAGAS Eval

echo.
echo ══════════════════════════════════════════════════════
echo   SIGMATIC RAGAS EVALUATION (Playwright + Dashboard)
echo   Target: staging.sigmatic.ai
echo ══════════════════════════════════════════════════════
echo.
echo What do you want to do?
echo   [1] Run evaluation  (opens browser, captures answer, scores it)
echo   [2] Open dashboard  (view results at http://localhost:8501)
echo   [3] Setup only      (install packages + Playwright browser)
echo.
set /p choice="Enter 1, 2 or 3: "

:: ── Activate or create venv ─────────────────────────────────────────────────
IF NOT EXIST ".venv" (
    echo Creating virtual environment...
    python -m venv .venv
)
call .venv\Scripts\activate.bat

if "%choice%"=="3" goto :setup
if "%choice%"=="2" goto :dashboard
if "%choice%"=="1" goto :run

:setup
echo.
echo [1/2] Installing Python packages...
pip install -r requirements.txt --quiet
echo [2/2] Installing Playwright Chromium browser...
playwright install chromium
echo.
echo Setup complete!
echo Run this file again and choose option 1 to evaluate, or option 2 for the dashboard.
goto :end

:run
echo.
echo NOTE: Make sure your OPENAI_API_KEY is set!
echo       You can set it here:
echo         set OPENAI_API_KEY=sk-your-key-here
echo       OR paste it into config.py under OPENAI_API_KEY.
echo.
echo Starting evaluation against: https://staging.sigmatic.ai/dashboard/
echo Results will be saved to: reports\ragas_report.json
echo Screenshots saved to:     screenshots\
echo.
python sigmatic_ragas_eval.py
echo.
echo Done! Run this file again and choose option 2 to view the dashboard.
goto :end

:dashboard
echo.
echo Opening dashboard at http://localhost:8501
echo Reports are loaded from the reports\ folder automatically.
echo Press Ctrl+C to stop the dashboard.
echo.
streamlit run dashboard.py
goto :end

:end
echo.
pause

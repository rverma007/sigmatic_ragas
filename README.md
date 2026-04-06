# Sigmatic RAGAS Evaluation — Playwright Version

Automated AI quality testing for **Sigmatic Smart Assistance**.  
This tool opens a real browser, logs in to the dashboard, types a question into the AI chat, captures the response, and scores it using **RAGAS** (Retrieval-Augmented Generation Assessment Score) via OpenAI GPT-4o.

> **Target dashboard:** `https://staging.sigmatic.ai/dashboard/`

---

## 📁 Project Structure

```
sigmatic_ragas_eval/
│
├── sigmatic_ragas_eval.py   ← Main evaluation script (Playwright + RAGAS)
├── config.py                ← ⚙️  ALL settings — credentials, URL, API keys, DB
├── logger.py                ← Logging utility (console + file)
├── dashboard.py             ← Streamlit dashboard to visualise results
├── requirements.txt         ← Python package dependencies
├── run_windows.bat          ← Double-click launcher for Windows
├── README.md                ← This file
│
├── reports/                 ← 📊 Auto-created — all output files land here
│   ├── ragas_report.json    ← Latest evaluation result (overwritten each run)
│   ├── ragas_history.json   ← Cumulative history of all past runs
│   └── ragas_eval.log       ← Full debug log of the last run
│
└── screenshots/             ← 🖼️  Auto-created — browser snapshots for debugging
    ├── after_submit.png     ← State after question is submitted
    ├── after_answer.png     ← State when answer is captured
    └── final_state.png      ← Final browser state at end of run
```

> The `reports/` and `screenshots/` folders are created automatically on the first run.

---

## ✅ Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| Python | 3.9+ | [Download](https://python.org) — check **"Add to PATH"** during install |
| OpenAI API Key | — | [Get one here](https://platform.openai.com/api-keys) |
| Internet access | — | Needs to reach the dashboard and OpenAI API |

---

## 🚀 Setup & Run (Step-by-Step)

### Step 1 — Open a terminal in the project folder

In Windows Explorer, navigate into the `sigmatic_ragas_eval/` folder.  
Click the address bar, type `cmd`, press **Enter**.

---

### Step 2 — Create a Python virtual environment

```cmd
python -m venv .venv
```

---

### Step 3 — Activate the virtual environment

```cmd
.venv\Scripts\activate.bat
```

You should see `(.venv)` at the start of your prompt.

---

### Step 4 — Install Python packages

```cmd
pip install -r requirements.txt
```

---

### Step 5 — Install the Playwright browser (one time only)

```cmd
playwright install chromium
```

This downloads a bundled Chromium (~120 MB). You never need to update ChromeDriver manually.

---

### Step 6 — Set your OpenAI API key

**Option A — Environment variable (recommended):**
```cmd
set OPENAI_API_KEY=sk-your-key-here
```

**Option B — Edit `config.py` directly:**
```python
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "sk-paste-your-key-here")
```

---

### Step 7 — Run the evaluation

```cmd
python sigmatic_ragas_eval.py
```

**Or just double-click `run_windows.bat`** — it does all steps automatically and gives you a menu.

---

### Step 8 — View the dashboard

```cmd
streamlit run dashboard.py
```

Open your browser at **http://localhost:8501**.  
The dashboard auto-loads `reports/ragas_report.json`.

---

## 📊 What the Evaluation Does

```
1. Connect to PostgreSQL → fetch live ground truth (count of performing surgeons)
2. Launch Chromium browser
3. Log in to https://staging.sigmatic.ai/dashboard/
4. Navigate to Smart Assistance
5. Type the question: "Give me count of surgeons"
6. Capture the AI's response
7. Run RAGAS scoring against the ground truth
8. Print a report to the console
9. Save results to reports/ragas_report.json and reports/ragas_history.json
```

---

## 📈 RAGAS Metrics Explained

| Metric | What it measures | 🟢 Good | 🟡 OK | 🔴 Poor |
|---|---|---|---|---|
| **Faithfulness** | Are all answer claims grounded in the retrieved context? High = no hallucinations. | ≥ 0.70 | ≥ 0.40 | < 0.40 |
| **Answer Relevancy** | Does the answer directly address the question? | ≥ 0.70 | ≥ 0.40 | < 0.40 |
| **Context Recall** | Does the retrieved context cover the ground truth? | ≥ 0.70 | ≥ 0.40 | < 0.40 |
| **Context Precision** | Is the retrieved context free of noise / irrelevant content? | ≥ 0.70 | ≥ 0.40 | < 0.40 |

The **Overall Average** is the mean of all four metrics.

---

## ⚙️ Configuration Reference (`config.py`)

| Setting | Default | Description |
|---|---|---|
| `URL` | `https://staging.sigmatic.ai/dashboard/` | Dashboard URL to test against |
| `EMAIL` | `admin@sigmatic.ai` | Login email |
| `PASSWORD` | `admin123` | Login password |
| `QUESTION` | `Give me count of surgeons` | Question typed into Smart Assistance |
| `GROUND_TRUTH` | *(fallback string)* | Used only if DB connection fails |
| `DB_HOST` | *(AWS RDS host)* | PostgreSQL server address |
| `DB_NAME` | `sgmtc_stage_db` | Database name |
| `DB_USER` | `stage_user` | DB username |
| `DB_PASSWORD` | *(set via env var)* | DB password |
| `GROUND_TRUTH_SQL` | `COUNT(*) FROM bigsky.dim_physician` | SQL to fetch live ground truth |
| `OPENAI_API_KEY` | *(set via env var)* | OpenAI API key for RAGAS judge |
| `OPENAI_LLM_MODEL` | `gpt-4o` | LLM used as RAGAS judge |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | Embeddings for answer relevancy |
| `HEADLESS` | `False` | `True` = no browser window (silent/CI mode) |
| `ANSWER_TIMEOUT` | `30` | Seconds to wait for the AI response |
| `REPORTS_DIR` | `./reports/` | Where JSON reports and logs are saved |
| `SCREENSHOTS_DIR` | `./screenshots/` | Where browser screenshots are saved |

---

## 📤 Output Files

| File | Description |
|---|---|
| `reports/ragas_report.json` | Latest run — question, answer, ground truth, all scores, average |
| `reports/ragas_history.json` | All historical runs — used by the dashboard for trend charts |
| `reports/ragas_eval.log` | Full debug log including browser events and DB queries |
| `screenshots/after_submit.png` | Browser state after the question is submitted |
| `screenshots/after_answer.png` | Browser state when the AI answer is captured |
| `screenshots/final_state.png` | Browser state at the end of the run |
| `screenshots/error_*.png` | Saved automatically if something goes wrong — useful for debugging |

---

## 🐛 Troubleshooting

| Error | Fix |
|---|---|
| `playwright: command not found` | Run `pip install playwright` then `playwright install chromium` |
| `Login failed` | Check `EMAIL` and `PASSWORD` in `config.py` |
| `No answer captured` | Increase `ANSWER_TIMEOUT` to `120` or `180` in `config.py` |
| `OPENAI_API_KEY` error | Set the key: `set OPENAI_API_KEY=sk-...` or paste into `config.py` |
| `DB connection failed` | Check `DB_HOST`, `DB_USER`, `DB_PASSWORD` in `config.py` — script falls back to `GROUND_TRUTH` automatically |
| Score extraction error | Fixed in current version via `_extract_score()` — check `reports/ragas_eval.log` for details |
| Dashboard shows no report | Make sure `reports/ragas_report.json` exists (run the eval first) |

---

## 💡 Tips

- **Run headless for CI/CD:** Set `HEADLESS = True` in `config.py` to run without a visible browser window.
- **Increase stability:** If the AI is slow to respond, set `ANSWER_TIMEOUT = 120` or higher.
- **Check debug screenshots:** If the run fails, look in `screenshots/error_*.png` to see exactly what the browser saw.
- **Historical trends:** Every run appends to `reports/ragas_history.json`. Open the dashboard after several runs to see the trend chart.
- **Secure credentials:** Use environment variables (`set DB_PASSWORD=...`) instead of hardcoding passwords in `config.py` for shared/production environments.

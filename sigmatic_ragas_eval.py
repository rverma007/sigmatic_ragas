import os
import sys
import json
import math
import time
import re
import traceback
from datetime import datetime
from pathlib import Path

import psycopg2

from playwright.sync_api import (
    sync_playwright,
    Page,
    Browser,
    BrowserContext,
    TimeoutError as PWTimeout,
)

from datasets import Dataset
from ragas import evaluate
from ragas.metrics import (
    Faithfulness,
    AnswerRelevancy,
    ContextRecall,
    ContextPrecision,
)
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from config import (
    URL,
    EMAIL,
    PASSWORD,
    QUESTION,
    GROUND_TRUTH,
    OPENAI_API_KEY,
    HEADLESS,
    ANSWER_TIMEOUT,
    OPENAI_LLM_MODEL,
    OPENAI_EMBEDDING_MODEL,
    DB_HOST,
    DB_PORT,
    DB_NAME,
    DB_USER,
    DB_PASSWORD,
    GROUND_TRUTH_SQL,
    REPORTS_DIR,
    SCREENSHOTS_DIR,
)
from logger import get_logger

# ── Ensure output directories exist ──────────────────────────────────────────
REPORTS_DIR.mkdir(parents=True, exist_ok=True)
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

log = get_logger("sigmatic_eval")


# ══════════════════════════════════════════════════════════════════════════════
# DB — Fetch ground truth live from PostgreSQL
# ══════════════════════════════════════════════════════════════════════════════

def get_ground_truth_from_db() -> str:
    """
    Connects to PostgreSQL, runs GROUND_TRUTH_SQL, and returns a
    natural-language ground truth string.
    Falls back to config.GROUND_TRUTH if anything goes wrong.
    """
    log.info("Fetching ground truth from DB: %s@%s/%s", DB_USER, DB_HOST, DB_NAME)
    try:
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD,
            connect_timeout=10,
        )
        with conn:
            with conn.cursor() as cur:
                cur.execute(GROUND_TRUTH_SQL)
                row = cur.fetchone()
        conn.close()

        if row is None:
            log.warning("DB query returned no rows — using fallback ground truth.")
            return GROUND_TRUTH

        count = row[0]
        ground_truth = (
            f"There are {count} performing surgeons currently registered in the system."
        )
        log.info("✅ Ground truth from DB: %s", ground_truth)
        return ground_truth

    except Exception as exc:
        log.error("❌ DB FAILED — EXACT ERROR: %s", exc)
        print(f"\n❌ DB ERROR: {exc}\n")
        print("→ Using fallback GROUND_TRUTH from config.py\n")
        return GROUND_TRUTH


# ══════════════════════════════════════════════════════════════════════════════
# HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def clean_answer(answer: str) -> str:
    if not answer:
        return ""
    text = answer.strip()
    text = re.sub(r"\b\d{2}-\d{2}-\d{4}\s+\d{1,2}:\d{2}\s?(?:AM|PM)\b", " ", text, flags=re.I)
    text = re.sub(r"\b[A-Z]{2}\b", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def extract_new_text(before_text: str, after_text: str) -> str:
    before_set = {x.strip() for x in before_text.splitlines() if x.strip()}
    new_lines  = [l for l in after_text.splitlines()
                  if l.strip() and l.strip() not in before_set]
    return "\n".join(new_lines).strip()


# ── nav / UI strings that are NEVER a real answer ────────────────────────────
_JUNK_EXACT = {
    "smart assistance",
    "smart assistance.",
    "ai assistant",
    "assistant",
    "send",
    "new chat",
    "chat history",
}

_JUNK_PREFIXES = [
    "template", "description", "category",
    "start with a question", "what can i help you with today",
    "question asked", "ai answer", "ground truth",
    "smart assistance",
    "new chat", "chat history", "sign out", "logout", "settings",
]

_NAV_TOKENS     = ["smart assistance", "new chat", "chat history",
                   "sign out", "logout", "settings", "dashboard"]
_INTERIM_TOKENS = ["thinking", "loading", "typing", "..."]


def clean_captured_answer(candidate: str, question: str) -> str:
    text = candidate.strip()
    if not text:
        return text
    q_lower = question.strip().lower()
    lines = []
    for line in text.splitlines():
        s  = line.strip()
        sl = s.lower()
        if not s:
            continue
        if sl == q_lower:
            continue
        if sl in _JUNK_EXACT:
            continue
        if any(sl.startswith(p) for p in _JUNK_PREFIXES):
            continue
        lines.append(s)
    return clean_answer("\n".join(lines).strip())


# ══════════════════════════════════════════════════════════════════════════════
# STEP 1 — LOGIN
# ══════════════════════════════════════════════════════════════════════════════

def login(page: Page) -> None:
    log.info("Opening: %s", URL)
    page.goto(URL, wait_until="domcontentloaded", timeout=60000)
    email_selectors = [
        "input[type='email']", "input[name='email']",
        "input[placeholder*='email' i]", "input[autocomplete='email']",
    ]
    email_input = None
    for sel in email_selectors:
        try:
            loc = page.locator(sel).first
            loc.wait_for(state="visible", timeout=10000)
            email_input = loc
            break
        except PWTimeout:
            continue
    if email_input is None:
        page.screenshot(path=str(SCREENSHOTS_DIR / "error_login_no_email.png"))
        raise RuntimeError("Email input not found.")
    email_input.click()
    email_input.fill(EMAIL)
    pwd = page.locator("input[type='password']").first
    pwd.wait_for(state="visible", timeout=10000)
    pwd.click()
    pwd.fill(PASSWORD)
    submitted = False
    for sel in ["button[type='submit']", "button:has-text('Login')",
                "button:has-text('Sign in')", "button:has-text('Log in')"]:
        try:
            page.locator(sel).first.click(timeout=5000)
            submitted = True
            break
        except PWTimeout:
            continue
    if not submitted:
        pwd.press("Enter")
    try:
        page.wait_for_url("**/dashboard**", timeout=30000)
    except PWTimeout:
        page.wait_for_load_state("domcontentloaded", timeout=30000)
    time.sleep(2)
    log.info("Login OK → %s", page.url)


# ══════════════════════════════════════════════════════════════════════════════
# STEP 2 — NAVIGATE TO SMART ASSISTANCE
# ══════════════════════════════════════════════════════════════════════════════

def navigate_to_smart_assistance(page: Page) -> None:
    log.info("Navigating to Smart Assistance ...")
    for loc in [
        page.get_by_text("Smart Assistance", exact=True),
        page.get_by_role("link",     name="Smart Assistance"),
        page.get_by_role("button",   name="Smart Assistance"),
        page.get_by_role("menuitem", name="Smart Assistance"),
    ]:
        try:
            loc.first.click(timeout=6000)
            _wait_for_chat_input(page)
            return
        except PWTimeout:
            continue
    for sel in [
        "span:has-text('Smart Assistance')", "a:has-text('Smart Assistance')",
        "li:has-text('Smart Assistance')",   "[class*='nav']:has-text('Smart Assistance')",
        "[class*='sidebar']:has-text('Smart Assistance')",
        "[class*='menu']:has-text('Smart Assistance')",
    ]:
        try:
            page.locator(sel).first.wait_for(state="visible", timeout=5000)
            page.locator(sel).first.click(timeout=5000)
            _wait_for_chat_input(page)
            return
        except PWTimeout:
            continue
    try:
        page.evaluate("""
            const el = Array.from(document.querySelectorAll('*'))
                .find(e => e.innerText && e.innerText.trim() === 'Smart Assistance' && e.offsetParent);
            if (el) el.click(); else throw new Error('Not found');
        """)
        _wait_for_chat_input(page)
        return
    except Exception as e:
        log.error("JS click failed: %s", e)
    page.screenshot(path=str(SCREENSHOTS_DIR / "error_no_smart_assistance.png"))
    raise RuntimeError("Could not click 'Smart Assistance'.")


def _wait_for_chat_input(page: Page) -> None:
    for sel in [
        "input[placeholder*='Ask' i]", "textarea[placeholder*='Ask' i]",
        "input[placeholder*='question' i]", "textarea[placeholder*='question' i]",
        "input[placeholder*='message' i]", "textarea", "input[type='text']",
    ]:
        try:
            page.locator(sel).first.wait_for(state="visible", timeout=10000)
            time.sleep(1)
            return
        except PWTimeout:
            continue
    time.sleep(2)


# ══════════════════════════════════════════════════════════════════════════════
# STEP 3 — ASK QUESTION
# ══════════════════════════════════════════════════════════════════════════════

def ask_question(page: Page, question: str) -> str:
    log.info('Asking: "%s"', question)
    chat_input = None
    for sel in [
        "input[placeholder*='Ask' i]", "textarea[placeholder*='Ask' i]",
        "input[placeholder*='question' i]", "textarea[placeholder*='question' i]",
        "input[placeholder*='message' i]", "textarea", "input[type='text']",
    ]:
        try:
            loc = page.locator(sel).first
            loc.wait_for(state="visible", timeout=8000)
            chat_input = loc
            break
        except PWTimeout:
            continue
    if chat_input is None:
        page.screenshot(path=str(SCREENSHOTS_DIR / "error_no_chat_input.png"))
        raise RuntimeError("Chat input not found.")

    before_text = page.locator("body").inner_text(timeout=5000)

    chat_input.click()
    try:
        chat_input.fill("")
    except Exception:
        pass
    try:
        page.keyboard.press("Control+A")
        page.keyboard.press("Backspace")
    except Exception:
        pass
    page.keyboard.type(question, delay=50)
    time.sleep(1)

    sent = False
    for sel in ["button[type='submit']", "button[aria-label*='send' i]",
                "[aria-label*='send' i]", "button:has-text('Send')", "button"]:
        try:
            locs = page.locator(sel)
            for i in range(min(locs.count(), 8)):
                btn = locs.nth(i)
                try:
                    if not (btn.is_visible() and btn.is_enabled()):
                        continue
                    label = ""
                    try:
                        label = btn.inner_text(timeout=500)
                    except Exception:
                        pass
                    aria = btn.get_attribute("aria-label") or ""
                    if ("send" in label.lower() or "send" in aria.lower()
                            or sel in ["button[type='submit']",
                                       "button[aria-label*='send' i]",
                                       "[aria-label*='send' i]"]):
                        btn.click(timeout=2000)
                        sent = True
                        break
                except Exception:
                    continue
            if sent:
                break
        except Exception:
            continue

    if not sent:
        try:
            page.evaluate("""
                const els = Array.from(document.querySelectorAll('button,[role="button"]'))
                    .filter(e => { const r=e.getBoundingClientRect(); return r.width>0&&r.height>0; });
                let best=null, bestScore=-1;
                for (const e of els) {
                    const txt=(e.innerText||'').toLowerCase();
                    const aria=(e.getAttribute('aria-label')||'').toLowerCase();
                    const r=e.getBoundingClientRect();
                    let s=0;
                    if(aria.includes('send'))s+=100; if(txt.includes('send'))s+=80;
                    if(r.left>window.innerWidth*.65)s+=20; if(r.top>window.innerHeight*.35)s+=20;
                    if(s>bestScore){best=e;bestScore=s;}
                }
                if(best)best.click(); else throw new Error('No send button');
            """)
            sent = True
        except Exception as e:
            log.warning("JS send fallback failed: %s", e)

    if not sent:
        page.keyboard.press("Enter")
        log.info("Submitted via Enter.")

    page.screenshot(path=str(SCREENSHOTS_DIR / "after_submit.png"))
    return before_text


# ══════════════════════════════════════════════════════════════════════════════
# STEP 4 — CAPTURE ANSWER
# ══════════════════════════════════════════════════════════════════════════════

_AI_BUBBLE_SELECTORS = [
    "[class*='assistant' i]",
    "[class*='ai-message' i]",
    "[class*='bot-message' i]",
    "[class*='response' i]",
    "[class*='chat-response' i]",
    "[class*='answer' i]",
    "[data-role='assistant']",
    "[data-sender='assistant']",
    "[aria-label*='assistant' i]",
    "[class*='message']:last-of-type",
    "[class*='bubble']:last-of-type",
]


def capture_answer(page: Page, before_text: str, question: str) -> str:
    log.info("Capturing AI response (timeout=%ds) ...", ANSWER_TIMEOUT)
    start          = time.time()
    last_candidate = ""
    stable_count   = 0

    while time.time() - start < ANSWER_TIMEOUT:

        # ── Strategy 1: target AI bubble directly ────────────────────────────
        candidate = ""
        for sel in _AI_BUBBLE_SELECTORS:
            try:
                for bubble in reversed(page.locator(sel).all()):
                    txt = bubble.inner_text().strip()
                    if not txt:
                        continue
                    if txt.lower() == question.strip().lower():
                        continue
                    if any(nav in txt.lower() for nav in _NAV_TOKENS):
                        continue
                    if len(txt) > 10:
                        candidate = txt
                        break
                if candidate:
                    break
            except Exception:
                continue

        # ── Strategy 2: body-diff fallback ───────────────────────────────────
        if not candidate:
            try:
                after_text = page.locator("body").inner_text(timeout=5000)
                candidate  = extract_new_text(before_text, after_text)
            except Exception:
                time.sleep(1)
                continue

        candidate = clean_captured_answer(candidate, question)

        if not candidate:
            time.sleep(1)
            continue

        if any(tok in candidate.lower() for tok in _INTERIM_TOKENS):
            log.info("Interim state — waiting: %s", candidate[:60])
            time.sleep(2)
            continue

        if len(candidate) <= 15:
            time.sleep(1)
            continue

        log.info("Candidate: %s", candidate[:120])

        if candidate == last_candidate:
            stable_count += 1
            if stable_count >= 2:
                log.info("Answer stabilised ✅")
                page.screenshot(path=str(SCREENSHOTS_DIR / "after_answer.png"))
                return clean_answer(candidate)
        else:
            last_candidate = candidate
            stable_count   = 0

        time.sleep(2)

    log.warning("Timeout — answer not captured.")
    page.screenshot(path=str(SCREENSHOTS_DIR / "error_final_answer.png"))
    return "ERROR: Final answer not captured"


# ══════════════════════════════════════════════════════════════════════════════
# STEP 5 — DATASET BUILD
# ══════════════════════════════════════════════════════════════════════════════

def build_dataset(question: str, answer: str, ground_truth: str) -> Dataset:
    return Dataset.from_dict({
        "question":     [question],
        "answer":       [answer],
        "contexts":     [[ground_truth]],
        "ground_truth": [ground_truth],
    })


# ══════════════════════════════════════════════════════════════════════════════
# STEP 6 — RAGAS
# ══════════════════════════════════════════════════════════════════════════════

def _extract_score(value) -> float:
    if value is None:
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, list):
        valid = [v for v in value
                 if v is not None and not (isinstance(v, float) and math.isnan(v))]
        return float(sum(valid) / len(valid)) if valid else 0.0
    if isinstance(value, dict):
        if "score" in value:
            return _extract_score(value["score"])
        for v in value.values():
            if isinstance(v, (int, float, list, dict)):
                return _extract_score(v)
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def run_ragas(dataset: Dataset) -> dict:
    log.info("Running RAGAS with model=%s ...", OPENAI_LLM_MODEL)
    os.environ["OPENAI_API_KEY"] = OPENAI_API_KEY
    llm        = ChatOpenAI(model=OPENAI_LLM_MODEL, temperature=0)
    embeddings = OpenAIEmbeddings(model=OPENAI_EMBEDDING_MODEL)
    metrics    = [Faithfulness(), AnswerRelevancy(), ContextRecall(), ContextPrecision()]
    result     = evaluate(dataset=dataset, metrics=metrics, llm=llm, embeddings=embeddings)
    log.debug("Raw result: %r", result)
    if hasattr(result, "to_pandas"):
        df  = result.to_pandas()
        raw = {col: df[col].tolist() for col in df.columns}
    elif hasattr(result, "__getitem__"):
        raw = result
    else:
        raw = dict(result)
    scores = {
        "faithfulness":      _extract_score(raw.get("faithfulness",      0.0)),
        "answer_relevancy":  _extract_score(raw.get("answer_relevancy",  0.0)),
        "context_recall":    _extract_score(raw.get("context_recall",    0.0)),
        "context_precision": _extract_score(raw.get("context_precision", 0.0)),
    }
    log.info("Scores: %s", scores)
    return scores


# ══════════════════════════════════════════════════════════════════════════════
# STEP 7 — REPORT
# ══════════════════════════════════════════════════════════════════════════════

METRIC_META = {
    "faithfulness":      ("Faithfulness",     "All claims grounded in context? 1.0 = no hallucinations."),
    "answer_relevancy":  ("Answer Relevancy",  "Answer addresses the question? 1.0 = perfectly on-topic."),
    "context_recall":    ("Context Recall",    "Context covers ground truth? 1.0 = full coverage."),
    "context_precision": ("Context Precision", "Context free of noise? 1.0 = clean signal."),
}


def print_report(question: str, answer: str, ground_truth: str, scores: dict) -> None:
    sep = "═" * 66
    s2  = "─" * 66
    print(f"\n{sep}")
    print("  SIGMATIC SMART ASSISTANCE — RAGAS EVALUATION REPORT")
    print(f"  {datetime.now().strftime('%Y-%m-%d  %H:%M:%S')}")
    print(sep)
    print(f"\n  QUESTION     : {question}")
    print(f"\n  ANSWER       :\n  {answer[:400]}{'...' if len(answer) > 400 else ''}")
    print(f"\n  GROUND TRUTH :\n  {ground_truth}")
    print(f"\n{s2}\n  SCORES\n{s2}")
    total, metric_count = 0.0, 0
    for key, (label, desc) in METRIC_META.items():
        score = scores.get(key)
        if score is None:
            print(f"\n  ⚪  {label}: N/A")
            continue
        total += score
        metric_count += 1
        filled = int(score * 20)
        bar    = "█" * filled + "░" * (20 - filled)
        icon   = "🟢" if score >= 0.7 else ("🟡" if score >= 0.4 else "🔴")
        print(f"\n  {icon}  {label:22s}  {score:.4f}  ({score * 100:.1f}%)")
        print(f"      [{bar}]")
        print(f"      {desc}")
    avg = total / metric_count if metric_count else 0.0
    print(f"\n{s2}")
    print(f"  ⭐  OVERALL AVERAGE : {avg:.4f}  ({avg * 100:.1f}%)")
    print(sep)
    report = {
        "timestamp":    datetime.now().isoformat(),
        "question":     question,
        "answer":       answer,
        "ground_truth": ground_truth,
        "context_used": ground_truth,
        "scores":       scores,
        "average":      avg,
    }
    out = REPORTS_DIR / "ragas_report.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n  💾  Saved → {out.resolve()}\n")


# ══════════════════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════════════════

def main():
    log.info("═══ Sigmatic RAGAS Evaluation ═══")

    if OPENAI_API_KEY == "YOUR_OPENAI_API_KEY_HERE":
        log.error("OPENAI_API_KEY not set!")
        sys.exit(1)

    if not str(GROUND_TRUTH).strip():
        log.error("GROUND_TRUTH is empty in config.py")
        sys.exit(1)

    # ── Fetch live ground truth from PostgreSQL ───────────────────────────────
    ground_truth = get_ground_truth_from_db()
    log.info("Using ground truth: %s", ground_truth)
    # ─────────────────────────────────────────────────────────────────────────

    try:
        with sync_playwright() as pw:
            browser: Browser = pw.chromium.launch(
                headless=HEADLESS, slow_mo=100,
                args=["--start-maximized",
                      "--disable-blink-features=AutomationControlled",
                      "--no-sandbox", "--disable-dev-shm-usage"],
            )
            context: BrowserContext = browser.new_context(
                viewport={"width": 1920, "height": 1080},
                ignore_https_errors=True,
            )
            page: Page = context.new_page()
            page.set_default_timeout(30000)
            page.on("console",   lambda m: log.debug("[browser] %s: %s", m.type, m.text))
            page.on("pageerror", lambda e: log.warning("[page error] %s", e))
            log.info("Chromium launched (headless=%s).", HEADLESS)

            login(page)
            navigate_to_smart_assistance(page)
            before_text = ask_question(page, QUESTION)
            answer      = capture_answer(page, before_text, QUESTION)

            log.info("Captured answer: %s", answer[:200])

            dataset = build_dataset(QUESTION, answer, ground_truth)
            scores  = run_ragas(dataset)
            print_report(QUESTION, answer, ground_truth, scores)

            page.screenshot(path=str(SCREENSHOTS_DIR / "final_state.png"))
            browser.close()

    except Exception as exc:
        log.error("Fatal: %s", exc)
        traceback.print_exc()
        sys.exit(1)

    log.info("═══ Done ═══")


if __name__ == "__main__":
    main()
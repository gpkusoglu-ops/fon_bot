import os
import re
import json
import time
import subprocess
import sys
from pathlib import Path
from datetime import datetime

# ---------------- CONFIG ----------------
# Use environment variables if set, otherwise defaults
MAX_ITERS = int(os.getenv("MAX_ITERS", "6"))
SLEEP_BETWEEN_ITERS_SEC = float(os.getenv("SLEEP_BETWEEN_ITERS_SEC", "0.5"))

# Use sys.executable to ensure we use the same environment
PYTHON = sys.executable
RUN_DRY = [PYTHON, "telegram_bot.py", "--dry-run"]
RUN_SEND = [PYTHON, "telegram_bot.py", "--send"]

# Use absolute paths or relative to the script location
BASE_DIR = Path(__file__).resolve().parent
REPORT_PATH = BASE_DIR / "reports/latest_report.txt"
FIX_PATH = BASE_DIR / "reports/fix_prompt.txt"
CLAUDE_LAST = BASE_DIR / "reports/claude_last.txt"
DIAG_JSON = BASE_DIR / "reports/diagnosis.json"
LOCK_FILE = BASE_DIR / "reports/.prod_loop.lock"

LOG_DIR = BASE_DIR / "logs"
LOG_FILE = LOG_DIR / "prod_loop.log"

# Detailed prompt for Claude Code validation
DIAG_PROMPT = """Sen çok katı bir rapor denetçisisin (Senior Portfolio Manager Auditor).
Aşağıdaki Telegram fon rapor metnini kontrol et ve SADECE şu formatta yanıt ver:

ISSUES:
- <madde 1>
- <madde 2>
(hiç issue yoksa ISSUES: boş olabilir)

SON SATIR:
- Eğer rapor uygunsa: PASS
- Eğer sorun varsa: FIX_PROMPT: <Antigravity'ye verilecek TEK PARÇA talimat>

Kurallar:
- 2H/3H yoksa (– veya 9999) bunları puana dahil etmiş gibi yazamazsın; başlık/puan formülünü düzelt.
- Max Drawdown 0.00 gibi placeholder olamaz; hesap yoksa 'Hesaplanamadı' + sebep yaz.
- FlowRatio negatifken [Smart Money] etiketi verilemez.
- 'Analiz Ediliyor' gibi placeholder metinler yasak.
- Portföy yüzdeleri ~%100 etmeli (±0.3 tolerans).
- Başlık/tablolar çelişmemeli.
- Uydurma metrik üretme; veri yoksa açıkça belirt.
- Momentum sıralamaları (1H, 2H, 3H, 1A) raporda net ve doğru görünmeli.

Rapor:
"""

# ---------------- UTILS ----------------
def log(msg: str) -> None:
    LOG_DIR.mkdir(exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}\n"
    # Append to log file
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line)
    print(line, end="")

def acquire_lock() -> None:
    if LOCK_FILE.exists():
        # Check if the process is still running
        try:
            old_pid = int(LOCK_FILE.read_text().strip())
            os.kill(old_pid, 0) # Throws error if process not found
            raise RuntimeError(f"Lock var: PID {old_pid} çalışıyor. reports/.prod_loop.lock")
        except (ProcessLookupError, ValueError, OSError):
            log(f"Stale lock found (PID {LOCK_FILE.read_text().strip()}). Removing...")
            LOCK_FILE.unlink()

    LOCK_FILE.parent.mkdir(exist_ok=True)
    LOCK_FILE.write_text(str(os.getpid()), encoding="utf-8")

def release_lock() -> None:
    try:
        LOCK_FILE.unlink(missing_ok=True)
    except Exception:
        pass

def run(cmd: list[str]) -> None:
    log(f"RUN: {' '.join(cmd)}")
    subprocess.run(cmd, check=True, cwd=str(BASE_DIR))

def run_claude(report_text: str) -> str:
    # Use the absolute path to claude found earlier
    CLAUDE_BIN = "/Users/alimacpc/.local/bin/claude"
    full_prompt = DIAG_PROMPT + "\n" + report_text
    
    # We pipe "1" to handle the theme selection prompt if it appears
    log("RUN: claude -p <diagnose>")
    process = subprocess.Popen(
        [CLAUDE_BIN, "-p", full_prompt],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=str(BASE_DIR)
    )
    # Send "1" for dark mode if prompted
    stdout, stderr = process.communicate(input="1\n")
    if process.returncode != 0:
        log(f"Claude error: {stderr}")
    return stdout

def parse_claude(out: str) -> dict:
    # Clean output from theme selection text
    clean_out = out.split("Let's get started.")[-1] if "Let's get started." in out else out
    
    # Identify PASS
    is_pass = "PASS" in clean_out.upper().splitlines()[-2:] or "PASS" in clean_out.upper().splitlines()[-1:]
    
    # Identify FIX_PROMPT
    m = re.search(r"FIX_PROMPT:\s*(.*)$", clean_out, flags=re.DOTALL | re.MULTILINE)
    fix = m.group(1).strip() if m else ""
    
    # Identify ISSUES
    issues = []
    if "ISSUES:" in clean_out:
        after = clean_out.split("ISSUES:", 1)[1]
        cut = re.split(r"\n\s*(FIX_PROMPT:|PASS)\s*", after, maxsplit=1)[0]
        for line in cut.splitlines():
            line = line.strip()
            if line.startswith("-"):
                issues.append(line[1:].strip())
    
    return {"pass": is_pass, "issues": issues, "fix_prompt": fix, "raw": out}

def write_fix_prompt(text: str) -> None:
    FIX_PATH.parent.mkdir(exist_ok=True)
    FIX_PATH.write_text(text, encoding="utf-8")
    log("WROTE: reports/fix_prompt.txt")

def clear_fix_prompt() -> None:
    if FIX_PATH.exists():
        FIX_PATH.unlink()
        log("CLEARED: reports/fix_prompt.txt")

def main() -> None:
    acquire_lock()
    try:
        log("=== PROD LOOP START ===")

        for i in range(1, MAX_ITERS + 1):
            log(f"--- ITER {i}/{MAX_ITERS} ---")

            run(RUN_DRY)

            if not REPORT_PATH.exists():
                raise RuntimeError("reports/latest_report.txt bulunamadı. Bot dry-run modunda bunu üretmeli.")

            report_text = REPORT_PATH.read_text(encoding="utf-8")

            out = run_claude(report_text)
            CLAUDE_LAST.write_text(out, encoding="utf-8")

            diag = parse_claude(out)
            DIAG_JSON.write_text(
                json.dumps({k: diag[k] for k in ["pass","issues","fix_prompt"]}, ensure_ascii=False, indent=2),
                encoding="utf-8"
            )

            if diag["pass"]:
                log("✅ PASS. Final rapor gönderiliyor...")
                clear_fix_prompt()
                run(RUN_SEND)
                log("✅ Gönderim tamamlandı.")
                log("=== PROD LOOP DONE ===")
                return

            log("❌ FAIL. Sorunlar bulundu:")
            for issue in diag["issues"][:10]:
                log(f"  - {issue}")
            
            if not diag["fix_prompt"]:
                log("⚠️ Claude FIX_PROMPT üretmedi, ancak PASS da vermedi. Çıkılıyor.")
                break

            write_fix_prompt(diag["fix_prompt"])
            time.sleep(SLEEP_BETWEEN_ITERS_SEC)

        raise RuntimeError("Maksimum deneme sayısına ulaşıldı. Lütfen reports/ dosyalarını kontrol edin.")

    finally:
        release_lock()

if __name__ == "__main__":
    main()

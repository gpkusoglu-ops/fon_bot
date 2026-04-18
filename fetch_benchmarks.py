"""
Benchmark verilerini internetten çeker.

- BIST 30/50/100/Tüm (XU030.IS, XU050.IS, XU100.IS, XUTUM.IS): Yahoo Finance üzerinden
  yfinance ile fiyat verisi alınır; 1 ay, 3 ay, 6 ay, 1 yıl getirileri hesaplanır.
- Faiz/Mevduat: Anthropic (Claude) API kullanılarak TCMB politika faizi alınır ve
  ilgili dönemlere (basit) dönüştürülür. (ANTHROPIC_API_KEY ortam değişkeni gerekir).
- Sonuçlar, "benchmark_config.py" dosyasına python sözlüğü formatında güncellenir.
  (FAIZ, BIST_30, BIST_50, BIST_100, BIST_TUM, vb.)

Kullanım:
  python fetch_benchmarks.py
  → BIST getirileri hesaplanır; config güncellenmez.
  python fetch_benchmarks.py --update-config
  → benchmark_config.py içindeki BIST_30, BIST_50, BIST_100, BIST_TUM güncellenir.
  python fetch_benchmarks.py --guncelle-faiz-gpt
  → Claude'dan TCMB politika faizi alınır; benchmark_config.py FAIZ güncellenir (ANTHROPIC_API_KEY gerekir).
  Pipeline'dan: fetch_benchmarks.guncelle_benchmark_config(sessiz=True)
"""

from __future__ import annotations

import argparse
import re
from datetime import datetime, timedelta

import pandas as pd


def _require_yfinance():
    try:
        import yfinance as yf
        return yf
    except ImportError:
        raise SystemExit("yfinance gerekli: pip install yfinance")  # noqa: B904


def _trading_days_ago(series, n_days: int):
    """Serideki son tarihten n iş günü geriye giden indeksi bulur."""
    if series is None or len(series) == 0:
        return None
    series = series.sort_index()
    if len(series) <= n_days:
        return series.index[0] if len(series) else None
    return series.index[-(n_days + 1)]


def fetch_bist_returns(symbol: str, period: str = "2y") -> dict[str, float] | None:
    """
    Yahoo Finance'tan BIST endeks fiyatlarını çekip 1_ay, 3_ay, 6_ay, 1_yil getirilerini hesaplar.
    symbol: "XU030.IS" veya "XU100.IS"
    period: "1y", "2y" vb.
    """
    yf = _require_yfinance()
    try:
        df = yf.download(symbol, period=period, progress=False, auto_adjust=True, threads=False)
    except Exception:
        return None
    if df is None or df.empty or "Close" not in df.columns:
        return None
    close = df["Close"].dropna()
    if close.empty or len(close) < 5:
        return None
    # MultiIndex olabilir (yfinance bazen Ticker sütunu ekler)
    if isinstance(close.index, pd.MultiIndex):
        close = close.reset_index(level=1, drop=True) if close.index.nlevels > 1 else close
    # İş günü yaklaşık: 1 ay ~21, 3 ay ~63, 6 ay ~126, 1 yıl ~252
    one_month = 21
    three_months = 63
    six_months = 126
    one_year = 252
    last_close = float(pd.Series(close.iloc[-1]).squeeze())
    out = {}
    for name, n in [("1_ay", one_month), ("3_ay", three_months), ("6_ay", six_months), ("1_yil", one_year)]:
        if len(close) <= n:
            continue
        past_idx = _trading_days_ago(close, n)
        if past_idx is None:
            continue
        past_close = float(pd.Series(close.loc[past_idx]).squeeze())
        if past_close and past_close > 0:
            out[name] = (last_close / past_close) - 1.0
    return out if out else None


# Yahoo Finance sembolleri: XU030, XU050, XU100, XUTUM (BIST Tüm)
BIST_SEMBOLLER = {
    "BIST_30": "XU030.IS",
    "BIST_50": "XU050.IS",
    "BIST_100": "XU100.IS",
    "BIST_TUM": "XUTUM.IS",
}


def fetch_faiz_gpt(api_key: str | None = None) -> dict[str, float] | None:
    """
    Claude API ile güncel TCMB politika faizini (yıllık %) alır; 1_ay, 3_ay, 6_ay, 1_yil oranlarına çevirir.
    api_key: ANTHROPIC_API_KEY; verilmezse os.environ.get("ANTHROPIC_API_KEY") kullanılır.
    Returns: {"1_ay": 0.03, "3_ay": 0.09, "6_ay": 0.19, "1_yil": 0.375} gibi (ondalık); hata/API yoksa None.
    """
    import os
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    
    key = (api_key or os.environ.get("ANTHROPIC_API_KEY") or "").strip()
    if not key:
        return None
    try:
        import anthropic
    except ImportError:
        return None
    prompt = (
        "Türkiye Cumhuriyet Merkez Bankası (TCMB) güncel politika faizi (haftalık repo ihale faiz oranı) "
        "yıllık bazda yüzde kaç? Sadece rakamı yaz, virgül yerine nokta kullan. Başka HİÇBİR KELİME YAZMA. Örnek: 50.0"
    )
    try:
        client = anthropic.Anthropic(api_key=key)
        r = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=100,
            system="Sadece sayıyı yanıtla. Başka hiçbir açıklama, tarih veya metin ekleme.",
            messages=[{"role": "user", "content": prompt}],
        )
        text = (r.content[0].text or "").strip()
    except Exception:
        return None
    # Sayıyı bul (örn. 37.5 veya %37,5)
    m = re.search(r"(\d+[,.]?\d*)", text.replace(",", "."))
    if not m:
        return None
    try:
        yillik_pct = float(m.group(1))
    except ValueError:
        return None
    if yillik_pct <= 0 or yillik_pct > 100:
        return None
    yillik = yillik_pct / 100.0  # 37.5 -> 0.375
    # Yıllık faizi 1 ay, 3 ay, 6 ay eşdeğerine yaklaştır (basit oran: yıllık/12, yıllık/4, yıllık/2)
    return {
        "1_ay": round(yillik / 12, 4),
        "3_ay": round(yillik / 4, 4),
        "6_ay": round(yillik / 2, 4),
        "1_yil": round(yillik, 4),
    }


def guncelle_faiz_config(faiz_vals: dict[str, float], config_path: str | None = None) -> bool:
    """benchmark_config.py içindeki FAIZ bloğunu verilen değerlerle günceller."""
    from pathlib import Path
    path = Path(config_path) if config_path else Path(__file__).resolve().parent / "benchmark_config.py"
    if not path.exists():
        return False
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()
    content = _replace_block("FAIZ", faiz_vals, content)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return True


def _replace_block(block_name: str, new_vals: dict[str, float], text: str) -> str:
    start = text.find(f"{block_name} = {{")
    if start == -1:
        return text
    i = start + len(block_name) + 4
    depth = 1
    while i < len(text):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                block = text[start:end]
                for k, v in new_vals.items():
                    block = re.sub(rf'("' + re.escape(k) + r'":\s*)[\d.]+', rf'\g<1>{v:.4f}', block, count=1)
                return text[:start] + block + text[end:]
        i += 1
    return text


def guncelle_benchmark_config(sessiz: bool = False) -> bool:
    """
    BIST endeks getirilerini internetten çekip benchmark_config.py'yi günceller.
    sessiz=True ise print yok (pipeline'dan çağrıldığında).
    Returns: True en az bir endeks güncellendiyse.
    """
    from pathlib import Path
    results = {}
    for block_name, symbol in BIST_SEMBOLLER.items():
        ret = fetch_bist_returns(symbol)
        if ret:
            results[block_name] = ret
        if not sessiz:
            if ret:
                print(f"  {block_name} ({symbol}): {ret}")
            else:
                print(f"  {block_name}: veri alınamadı.")
    if not results:
        return False
    config_path = Path(__file__).resolve().parent / "benchmark_config.py"
    with open(config_path, "r", encoding="utf-8") as f:
        content = f.read()
    for block_name, vals in results.items():
        content = _replace_block(block_name, vals, content)
    with open(config_path, "w", encoding="utf-8") as f:
        f.write(content)
    return True  # noqa: R504


def main():
    parser = argparse.ArgumentParser(description="Benchmark verilerini internetten çek")
    parser.add_argument("--update-config", action="store_true", help="benchmark_config.py içindeki BIST değerlerini güncelle")
    parser.add_argument("--guncelle-faiz-gpt", action="store_true", help="GPT'den TCMB politika faizi al; benchmark_config.py FAIZ güncelle (OPENAI_API_KEY gerekir)")
    args = parser.parse_args()

    if args.guncelle_faiz_gpt:
        print("Claude'dan TCMB politika faizi alınıyor (ANTHROPIC_API_KEY gerekir)...")
        faiz = fetch_faiz_gpt()
        if faiz:
            guncelle_faiz_config(faiz)
            print("FAIZ güncellendi:", {k: f"%{v*100:.2f}" for k, v in faiz.items()})
        else:
            print("Faiz alınamadı (ANTHROPIC_API_KEY kontrol edin veya anthropic paketi: pip install anthropic).")
        return

    print("BIST endeks getirileri (Yahoo Finance) hesaplanıyor...")
    if args.update_config:
        updated = guncelle_benchmark_config(sessiz=False)
        if updated:
            print("benchmark_config.py BIST değerleri güncellendi.")
        else:
            print("Güncellenecek veri alınamadı.")
    else:
        for block_name, symbol in BIST_SEMBOLLER.items():
            ret = fetch_bist_returns(symbol)
            if ret:
                print(f"{block_name} ({symbol}):", ret)
            else:
                print(f"{block_name}: veri alınamadı.")

    print("\nFaiz: python fetch_benchmarks.py --guncelle-faiz-gpt (OPENAI_API_KEY). TÜFE: TÜİK manuel.")


if __name__ == "__main__":
    main()

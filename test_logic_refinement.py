import pandas as pd
import numpy as np
import os
from telegram_bot import analyze_portfolio_report

def get_base_mock(kod="TEST", z=1.0, flow=1.0, shallow=False, ay1=10.0):
    return {
        "Kod": kod,
        "Ad": f"Test {kod}",
        "Şemsiye": "Hisse",
        "FlowRatio": flow,
        "zskor_1ay": z,
        "ema5_trend": 1,
        "vix_signal": 1,
        "1_ay": ay1,
        "1_hafta": 2.0,
        "sharpe_orani": 1.5,
        "momentum_acceleration_score": 1,
        "likidite_dusuk": shallow,
        "smart_money_type": "yok"
    }

def test_flow_ratio_neutral():
    print("Testing FlowRatio Neutr status...")
    # Provide 3 funds to ensure sepet is full. f0 is the highest 1_ay so it will be primary.
    f0 = get_base_mock(kod="FLOW0", flow=0.0, ay1=100.0)
    f1 = get_base_mock(kod="F1", ay1=50.0)
    f2 = get_base_mock(kod="F2", ay1=40.0)
    
    df_all = pd.DataFrame([f0, f1, f2])
    df_mom = df_all.copy()
    df_final = df_all.copy()
    
    report = analyze_portfolio_report(df_all, df_mom, df_final)
    if "⚪ NÖTR (Veri Bekleniyor)" in report:
        print("✅ FlowRatio Neutr works!")
    else:
        print("❌ FlowRatio Neutr FAILED!")
        if "STRATEJİK TEYİT PANELİ" in report:
            print("Panel found, but not the expected string.")
            # Find the line with Para Akışı
            for line in report.split('\n'):
                if "Para Akışı" in line:
                    print(f"Actual line: {line}")
        else:
            print("STRATEJİK TEYİT PANELİ NOT FOUND in report!")

def test_liquidity_cap():
    print("\nTesting Liquidity Cap...")
    # SHAL is shallow. F1 and F2 are not.
    # We give SHAL a very high sharpe to make its Kelly weight high.
    shal = get_base_mock(kod="SHAL", shallow=True, ay1=100.0)
    shal["sharpe_orani"] = 10.0
    shal["momentum_acceleration_score"] = 2
    
    f1 = get_base_mock(kod="F1", ay1=50.0)
    f2 = get_base_mock(kod="F2", ay1=40.0)
    
    df_all = pd.DataFrame([shal, f1, f2])
    df_mom = df_all.copy()
    df_final = df_all.copy()
    
    report = analyze_portfolio_report(df_all, df_mom, df_final)
    
    import re
    match = re.search(r"SHAL</b> \(%([\d\.]+)\)", report)
    if match:
        weight = float(match.group(1))
        print(f"SHAL weight: {weight}%")
        if weight <= 15.1: 
            print("✅ Liquidity Cap works!")
        else:
            print("❌ Liquidity Cap FAILED! (Weight too high)")
    else:
        print("❌ Could not find SHAL in report sepet")

def test_zscore_decisions():
    print("\nTesting Z-Score Decisions...")
    # Case 1: Z > 3.0
    # HOT must be the primary (highest ay1)
    hot = get_base_mock(kod="HOT", z=3.1, ay1=100.0)
    f1 = get_base_mock(kod="F1", ay1=50.0)
    f2 = get_base_mock(kod="F2", ay1=40.0)
    
    df_all = pd.DataFrame([hot, f1, f2])
    df_mom = df_all.copy()
    df_final = df_all.copy()
    report = analyze_portfolio_report(df_all, df_mom, df_final)
    if "🚨 <b>KARAR:</b> ACİL REBALANCE: Aşırı Isınma (Z>3)!" in report:
        print("✅ Z > 3.0 Decision works!")
    else:
        print("❌ Z > 3.0 Decision FAILED!")
        for line in report.split('\n'):
            if "KARAR" in line: print(f"Actual Decision: {line}")

    # Case 2: Z > 2.5
    warm = get_base_mock(kod="WARM", z=2.6, ay1=100.0)
    df_all = pd.DataFrame([warm, f1, f2])
    df_mom = df_all.copy()
    df_final = df_all.copy()
    report = analyze_portfolio_report(df_all, df_mom, df_final)
    if "🟡 <b>KARAR:</b> KADEMELİ KAR AL / REBALANCE" in report:
        print("✅ Z > 2.5 Decision works!")
    else:
        print("❌ Z > 2.5 Decision FAILED!")
        for line in report.split('\n'):
            if "KARAR" in line: print(f"Actual Decision: {line}")

if __name__ == "__main__":
    # Ensure no macro_metrics.json interferes with is_shock logic unless we want it
    if os.path.exists("macro_metrics.json"):
        os.rename("macro_metrics.json", "macro_metrics.json.bak")
    
    try:
        test_flow_ratio_neutral()
        test_liquidity_cap()
        test_zscore_decisions()
    finally:
        if os.path.exists("macro_metrics.json.bak"):
            os.rename("macro_metrics.json.bak", "macro_metrics.json")

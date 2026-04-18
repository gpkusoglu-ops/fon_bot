import re

with open("telegram_bot.py", "r", encoding="utf-8") as f:
    text = f.read()

# I will precisely extract the blocks using regex or string splitting

# Block 1: Up to line 610 (summary.append("💼 <b>SENİN PORTFÖYÜN VE DEĞERLENDİRME</b>"))
part1_end = text.find('summary.append("💼 <b>SENİN PORTFÖYÜN VE DEĞERLENDİRME</b>")')
part1 = text[:part1_end]

remainder = text[part1_end:]

# SENİN PORTFÖYÜN starts at part1_end and ends at KRİTİK BİLGİLENDİRMELER
part2_start = remainder.find('summary.append("⚠️ <b>KRİTİK BİLGİLENDİRMELER</b>")')

# Detailed Analysis Loop Block
detailed_analysis_loop = remainder[:part2_start]

remainder = remainder[part2_start:]

# KRİTİK BİLGİLENDİRMELER starts at part2_start and ends at MODEL PORTFÖY ÖNERİSİ
part3_start = remainder.find('summary.append("⚖️ <b>MODEL PORTFÖY ÖNERİSİ (3\\'LÜ SEPET)</b>")')

# Kritik Bilgilendirmeler + Sepet calculation
kritik_and_sepet_and_end = remainder

# Actually, sepet generation is inside Model Portfoy Önerisi block
# Wait, let's just edit detailed_analysis_loop string to change its header and loop!

detailed_analysis_loop = detailed_analysis_loop.replace('summary.append("💼 <b>SENİN PORTFÖYÜN VE DEĞERLENDİRME</b>")', 'summary.append("�� <b>MODEL PORTFÖY DETAYLI ANALİZİ</b>")')

# Change the loop target from `for kod_raw, tutar in my_funds_map.items():` to `for kod_raw in sepet:`
detailed_analysis_loop = detailed_analysis_loop.replace('for kod_raw, tutar in my_funds_map.items():', 'for kod_raw in sepet:')

# Remove the portfolio table printing 
port_table_str = """
    # NEW: Summary Table of Current Portfolio
    if my_funds_map:
        summary.append(f"💰 <b>Toplam Varlık:</b> {total_portfolio_value:,.0f} TL")
        summary.append("<code>Fon | Tutar | Pay</code>")
        for kod_raw, amt in my_funds_map.items():
            pay = (amt / total_portfolio_value * 100) if total_portfolio_value > 0 else 0
            summary.append(f"{escape_html(kod_raw)} | {amt:,.0f} | %{pay:.1f}")
        summary.append("")
"""
# Since there could be indentation differences, let's do simple line-by-line replace or regex

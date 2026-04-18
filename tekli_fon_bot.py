import os
import glob
import pandas as pd
import numpy as np
from datetime import datetime
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from html import escape

# ----------------- KULLANICI AYARI -----------------
# Buraya @BotFather dan aldığın yeni token'ı tırnak içinde yapıştır.
BOT_TOKEN = "8735391611:AAEb5enKfbC5Atz9aS4ueu66pUdzYBvUYgg" # AliFonTaramaBot
ALLOWED_CHATS = [-1003822975626, 1255767228, -5110099919, 953899902, -5134406240]
# ---------------------------------------------------

def get_scaled_value(val, col_name="", is_percent=False):
    if pd.isna(val) or val is None or str(val).lower() == "nan": 
        return 0.0
    try:
        val = float(val)
    except:
        return 0.0
        
    if "_pct" in str(col_name).lower():
        if abs(val) < 1.0 and abs(val) > 0:
            return val * 100.0
        return val
        
    if abs(val) < 1.0 and abs(val) > 0:
        return val * 100.0
        
    return val

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    welcome_text = (
        "👋 Merhaba! Ben Tekli Fon Analiz Botuyum.\n\n"
        "Bana ilgilendiğin herhangi bir fonun **3 harfli kodunu** (Örn: PHE, TLY, SKZ) yazarsan, "
        "kendi sistemimdeki en güncel 'Model Portföy' röntgenini çekip hemen sana iletirim! 🚀"
    )
    await update.message.reply_text(welcome_text)

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if chat_id not in ALLOWED_CHATS:
        return
        
    text = update.message.text.strip().upper()
    
    # Sadece 3 harf (örn: "PHE", "AFA") olanları kabul et
    if len(text) != 3 or not text.isalpha():
        # Başka sohbetlere cevap vermemek için 3 harften uzunlara sessiz kal
        return
        
    status_msg = await update.message.reply_text(f"🔍 <b>{text}</b> fonu arka planda taratılıyor...", parse_mode="HTML")
    
    # En güncel raporu bul
    directory = "/Users/alimacpc/fon"
    excel_files = glob.glob(os.path.join(directory, "Fintables_Analiz_Raporu_*.xlsx"))
    
    if not excel_files:
        await context.bot.edit_message_text(chat_id=update.effective_chat.id, message_id=status_msg.message_id, 
                                            text="⚠️ Henüz Fintables Analiz raporu (Excel) bulunamadı. Lütfen önce ana bottan /analiz komutunu çalıştırınız.")
        return
        
    latest_excel = max(excel_files, key=os.path.getctime)
    
    try:
        xls = pd.ExcelFile(latest_excel)
        
        # Ana evren HER ZAMAN "Tüm Fonlar" olmalı ki sıralamalar (-/36) gibi kısıtlı çıkmasın!
        if "Tüm Fonlar" not in xls.sheet_names:
            await context.bot.edit_message_text(chat_id=update.effective_chat.id, message_id=status_msg.message_id, 
                                                text="⚠️ Hata: Rapor içinde 'Tüm Fonlar' sayfası bulunamadı.")
            return
        
        df_all = pd.read_excel(xls, "Tüm Fonlar")
        
        # Karar özetlerini 'Model Portföy'den alıp Tüm Fonlara ekle
        if "Model Portföy (Karma)" in xls.sheet_names:
            df_model = pd.read_excel(xls, "Model Portföy (Karma)")
            if "karar_ozeti" in df_model.columns:
                # Model portföydeki kararları tüm fonlara merge et
                kararlar = df_model.set_index("Kod")["karar_ozeti"]
                df_all["karar_ozeti"] = df_all["Kod"].map(kararlar)
        
        # Şimdi fonu Tüm Fonlar'da ara
        f_row = df_all[df_all["Kod"] == text]
        if f_row.empty:
            await context.bot.edit_message_text(chat_id=update.effective_chat.id, message_id=status_msg.message_id, 
                                                text=f"❌ '{text}' kodlu fon sistemdeki en güncel {os.path.basename(latest_excel).split('_')[-1].replace('.xlsx', '')} tarihli raporda bulunamadı.")
            return
        
        r = f_row.iloc[0]
        
        # --- Analytics Parsing Logic (Mirrors telegram_bot.py Portfolio block) ---
        kod = str(r.get("Kod", text))
        
        sharpe = get_scaled_value(r.get("sharpe_orani", 0))
        if sharpe < 0: sh_label = ("Kötü Verim", "🔴")
        elif sharpe < 0.3: sh_label = ("Riskli (Zayıf Verim)", "🔴")
        elif sharpe < 0.6: sh_label = ("Orta Verim", "🟡")
        elif sharpe < 1.3: sh_label = ("İyi Verim", "🔸")
        else: sh_label = ("Mükemmel Verim", "🔥")

        beta = get_scaled_value(r.get("beta_bist100", 0))
        semsiye = str(r.get("Şemsiye", ""))
        
        if semsiye == "Hisse Senedi":
            if beta > 1.2: b_label = f"{beta:.2f} (Agresif)"
            elif 0.8 <= beta <= 1.2: b_label = f"{beta:.2f} (Tam Piyasa Riski - Defansif DEĞİL)"
            elif 0.5 <= beta < 0.8: b_label = f"{beta:.2f} (Defansif / Seçici)"
            elif 0.1 < beta < 0.5: b_label = f"{beta:.2f} (Çok Defansif)"
            else: b_label = "Sistem: Yüksek (Sentetik)"
        else:
            if beta > 1.5: b_label = f"{beta:.2f} (Agresif)"
            elif 0.7 <= beta <= 1.5: b_label = f"{beta:.2f} (Piyasa İle Uyumlu)"
            else: b_label = f"{beta:.2f} (Defansif)"
            
        zskor = get_scaled_value(r.get("zskor_1ay", 0))
        if zskor >= 2.5: z_label = "🔴 Kritik Isınma / Tehlikeli! Kâr Al (Take Profit) düşünülmeli"
        elif zskor >= 2.0: z_label = "🟠 Aşırı Isınma Başlangıcı"
        elif zskor <= -1.5: z_label = "🔵 Aşırı Soğuma (Dip/Fırsat Olabilir)"
        else: z_label = "🟢 Normal / Trend Teyidi (Sağlıklı)"

        max_dd = get_scaled_value(r.get("max_drawdown_1ay_pct", 0))
        m_label = f"%-{max_dd:.2f}" if max_dd > 0 else f"%{max_dd:.2f}"
        if max_dd < -8: m_label += " 🔴 (Yüksek Risk)"
        
        w1_val = get_scaled_value(r.get("1_hafta", 0))
        
        def _fmt_pct(val):
            if pd.isna(val) or val == "" or val is None: return "–"
            try: return f"%{float(val)*100:.2f}"
            except: return "–"
            
        w1_pct = _fmt_pct(r.get("1_hafta"))
        w2_pct = _fmt_pct(r.get("2_hafta"))
        w3_pct = _fmt_pct(r.get("3_hafta"))
        m1_pct = _fmt_pct(r.get("1_ay"))
        w6_pct = _fmt_pct(r.get("6_hafta"))
        
        getiri_str = f"1H: {w1_pct} | 2H: {w2_pct} | 3H: {w3_pct} | 1A: {m1_pct} | 6H: {w6_pct}"
        
        # Fiyat - Canlı Web'den çek
        from telegram_bot import get_fund_tefas_metrics, calculate_macro_correlation
        f_price, f_ema, _ = get_fund_tefas_metrics(kod)
        
        if f_price is not None and f_ema is not None and f_price > 0:
            f_str = f"Güncel {f_price:.4f} ₺ | EMA5 Sınırı {f_ema:.4f} ₺ "
            f_str += "(🟢 Üstünde)" if f_price >= f_ema else "(🔴 Altında - DİKKAT)"
        else:
            # Yedek excel sütunlarından
            e_price = get_scaled_value(r.get("fiyat", 0))
            e_ema = get_scaled_value(r.get("ema_5", 0))
            if e_price > 0 and e_ema > 0:
                f_str = f"Güncel {e_price:.4f} ₺ | EMA5 Sınırı {e_ema:.4f} ₺ "
                f_str += "(🟢 Üstünde)" if e_price >= e_ema else "(🔴 Altında - DİKKAT)"
            else:
                f_str = "Tefas Fiyat Verisi Yok"
        
        # Stopaj Modu
        is_stopaj = r.get("stopaj_var", False)
        stopaj_tag = " ⚡ [Stopaj Hesaplanmış Getiri]" if is_stopaj else ""

        # Fiyat
        f_price = get_scaled_value(r.get("fiyat", 0))
        if f_price == 0:
            f_price = get_scaled_value(r.get("Son_Fiyat", 0))
            
        # Karar Özeti / Aksiyon
        aksiyon = str(r.get("karar_ozeti", ""))
        if pd.isna(r.get("karar_ozeti")) or aksiyon.lower() == "nan" or not aksiyon:
            aksiyon = f"Haftalık %{w1_val*100:.2f} getiri ile takipte."
            
        # Z-Skor Bütünleştirmesi (Telegram'da Görünmesi İçin)
        zskor_str = f"{zskor:.2f}" if pd.notna(zskor) else "?"
        
        # Eğer Karar Özeti boşsa ve Z-Skor yüksekse, Aksiyon Planını Z-Skor riskine göre ez
        if ("takipte" in aksiyon.lower() or not r.get("karar_ozeti")) and pd.notna(zskor):
            if zskor > 4.2:
                aksiyon = f"🔴 AŞIRI ISINMA: Z-Skor ({zskor:.2f}) kritik eşikte! Kâr realizasyonu zorunludur."
            elif zskor > 2.7:
                aksiyon = f"🟡 KÂR AL (TAKE PROFIT): Z-Skor ({zskor:.2f}) 'Isınma' bölgesinde. Kademeli satış."
        

        # --- SIRALAMA MANTIĞI (Karma Sıralama & Tür İçi) ---
        puan = r.get("rank_score_w1_m1", 9999)
        if pd.isna(puan): puan = 9999
        puan = int(puan)
        
        def _fmt_r(val):
            if pd.isna(val) or val == 9999 or val == "–" or (isinstance(val, float) and np.isnan(val)): return "–"
            return str(int(val))
            
        r1_f = _fmt_r(r.get("rank_1hafta"))
        r2_f = _fmt_r(r.get("rank_2hafta"))
        r3_f = _fmt_r(r.get("rank_3hafta"))
        r4_f = _fmt_r(r.get("rank_1ay"))
        
        has_score = (puan < 5000)
        puan_disp = str(puan) if has_score else "Filtre Dışı (Puanlanmadı)"
        score_str = f"{puan_disp} (1H:{r1_f}, 2H:{r2_f}, 3H:{r3_f}, 1A:{r4_f})" if has_score else puan_disp
        
        # Genel Total & Tür Total Standardizasyonu (Format bozulmasını önlemek için sabitliyoruz)
        _genel_total = len(df_all)
        _tur_total = len(df_all[(df_all["Şemsiye"] == semsiye)]) if semsiye else "?"
        
        # Sıralamalar
        def get_rank(col):
            if col in df_all.columns:
                df_g = df_all.dropna(subset=[col]).sort_values(col, ascending=False)
                return df_g.index.get_loc(r.name) + 1 if r.name in df_g.index else "–"
            return "?"
            
        def get_tur_rank(col):
            if col in df_all.columns and semsiye:
                df_t = df_all[(df_all["Şemsiye"] == semsiye)].dropna(subset=[col]).sort_values(col, ascending=False)
                return df_t.index.get_loc(r.name) + 1 if r.name in df_t.index else "–"
            return "?"

        _genel_rank = get_rank("1_ay")
        _tur_rank = get_tur_rank("1_ay")
        _genel_rank_1h = get_rank("1_hafta")
        _tur_rank_1h = get_tur_rank("1_hafta")

        # Rapor Gövdesi (WhatsApp / Telegram Formatında Okunabilir)
        msg = []
        dt_str = datetime.now().strftime('%d.%m.%Y')
        msg.append(f"🔹 <b>Seçim: {kod} ({dt_str} Verisi){stopaj_tag} Analizi ({semsiye})</b>")
        msg.append(f"🏆 <b>Karma Liste Puanı:</b> {score_str}")
        
        # Flow Ratio
        flow_ratio = r.get("FlowRatio")
        if pd.notna(flow_ratio):
            f_val = float(flow_ratio)
            if f_val > 5.0: flow_icon = "🟩 Güçlü Giriş"
            elif f_val > 1.0: flow_icon = "🟢 Giriş"
            elif f_val > -1.0: flow_icon = "🟡 Nötr"
            elif f_val > -5.0: flow_icon = "🔴 Çıkış"
            else: flow_icon = "🟥 Güçlü Çıkış"
            msg.append(f"🖥 <b>Sermaye Akışı (Flow):</b> %{f_val:+.1f} | {flow_icon}")
            
        msg.append(f"🥇 <b>1 Haftalık Getiri Sırası:</b> {_genel_rank_1h} / {_genel_total} | <b>Kendi Türünde:</b> {_tur_rank_1h} / {_tur_total}")
        msg.append(f"🥇 <b>1 Aylık Getiri Sırası:</b> {_genel_rank} / {_genel_total} | <b>Kendi Türünde:</b> {_tur_rank} / {_tur_total}")

        def fmt_pct_long(val): 
            if pd.isna(val) or val == "" or val is None: return "–"
            return f"%{(float(val)*100):+.2f}"
            
        v1h = r.get("1_hafta", 0)
        v1a = r.get("1_ay", 0)
        v3a = r.get("3_ay", 0)
        v6a = r.get("6_ay", 0)
        v1y = r.get("1_yil", 0)
        
        msg.append(f"📈 <b>Getiri Yüzdeleri:</b> 1H: {fmt_pct_long(v1h)} | 1A: {fmt_pct_long(v1a)} | 3A: {fmt_pct_long(v3a)} | 6A: {fmt_pct_long(v6a)} | 1Y: {fmt_pct_long(v1y)}")
        
        # Sermaye Akışı (Cash Flow)
        def fmt_flowz(val): return f"%{(float(val)*100):+.2f}" if pd.notna(val) else "–"
        fw1 = fmt_flowz(r.get("flow_1w_t"))
        fw2 = fmt_flowz(r.get("flow_2w_t"))
        fw3 = fmt_flowz(r.get("flow_3w_t"))
        fm1 = fmt_flowz(r.get("flow_1m_t"))
        
        msg.append(f"🌊 <b>Para Çıkış/Girişi (1H/2H/3H/1A):</b> {fw1} | {fw2} | {fw3} | {fm1}")

        # Mevduat Kıyası
        v1a_val = get_scaled_value(v1a)
        if v1a_val < 2.0: v1a_val = v1a_val * 100 # Güvenlik önlemi
        alfa = v1a_val - 4.0
        if pd.notna(v1a):
             a_icon = "🟢 Yendi" if alfa > 0 else "🔴 Yenildi"
             msg.append(f"▪️ <b>Aylık Mevduat (%4.0) Kıyası:</b> %{alfa:+.2f} Net Fark ({a_icon})")
        
        msg.append(f"▪️ <b>Risk/Getiri Verimi:</b> Sharpe: {sharpe:.2f} ({sh_label[0]}) {sh_label[1]} | Beta: {b_label}")
        msg.append(f"▪️ <b>Max Düşüş (1 Ay):</b> {m_label}")
        
        # Makro Uyum
        corr_data = calculate_macro_correlation(text, semsiye)
        if corr_data:
            corr_val, b_sym = corr_data
            b_name = {"BZ=F":"Petrol (UK)", "CL=F":"Petrol (US)", "GC=F":"Altın", "SI=F":"Gümüş", "^IXIC":"Nasdaq", "^GSPC":"S&P500"}.get(b_sym, "BİST100")
            if pd.notna(corr_val) and not pd.isna(corr_val):
                c_pct = corr_val * 100
                c_icon = "🟢" if c_pct > 70 else ("🟡" if c_pct > 40 else "🔴 (Zayıf/Zıt Uyum)")
                msg.append(f"▪️ <b>Makro Uyum (1 Ay):</b> %{c_pct:.1f} Korelasyon ({b_name} vs {kod}) {c_icon}")

        msg.append(f"▪️ <b>Fiyat Isınması:</b> Z-Skor {zskor_str} | {z_label}")
        
        if is_stopaj:
            msg.append("▪️ 💸 <b>Vergi Notu:</b> Bu fonun kârından ort. %17.5 stopaj kesintisi hesaba katılmıştır.")
            
        msg.append(f"▪️ <b>Fiyat Analizi:</b> {f_str}")
        msg.append(f"▪️ <b>Aksiyon Planı:</b> 🛡️ {aksiyon}")
        
        neden_txt = str(r.get("neden_ilk10", ""))
        if neden_txt and neden_txt.lower() != "nan" and neden_txt.strip():
            msg.append(f"▪️ <b>Analiz Notu:</b> {escape(neden_txt.replace('ㄴ', '').strip())}")

        result_text = "\n".join(msg)
        await context.bot.edit_message_text(chat_id=update.effective_chat.id, message_id=status_msg.message_id, 
                                            text=result_text, parse_mode="HTML")
        
    except Exception as e:
        await context.bot.edit_message_text(chat_id=update.effective_chat.id, message_id=status_msg.message_id, 
                                            text=f"⚠️ Beklenmedik bir hata oluştu: {e}")

if __name__ == "__main__":
    import asyncio
    
    # Kullanıcı Token girmezse uyar
    if BOT_TOKEN == "YENI_BOT_TOKEN_BURAYA":
        print("DIKKAT: Kod içinde BOT_TOKEN değerini değiştirmedin!")
        print("Lütfen @BotFather'dan aldığın token'i 'tekli_fon_bot.py' 10. satırına yapıştır.")
        exit(1)
        
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    print("✅ Tekli Fon Botu çalışıyor... Sistem hazır. Çıkmak için (Ctrl+C).")
    app.run_polling()

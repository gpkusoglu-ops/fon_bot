import os
import re
import json
import logging
import time
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api.formatters import TextFormatter
import google.generativeai as genai

# Ortam değişkenlerini yükle (.env dosyasından)
load_dotenv()

# Loglama ayarları
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
log = logging.getLogger(__name__)

# Bot Token (Kullanıcının ilettiği)
BOT_TOKEN = os.getenv("YOUTUBE_BOT_TOKEN", "8552137406:AAFzllWnBnMIYwaipZsyDbbuCV-9gNDHNew")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    log.warning("GEMINI_API_KEY bulunamadı! LLM kullanılamayacak, lütfen .env dosyasına ekleyiniz.")
else:
    genai.configure(api_key=GEMINI_API_KEY)

# Gemini Modeli
model = genai.GenerativeModel("gemini-2.5-flash")

def get_portfolio_context() -> str:
    """Yerel çalışma dizinindeki portföy dosyalarını okuyarak bağlam metni döndürür."""
    context = []
    base_dir = os.path.dirname(os.path.abspath(__file__))
    
    # 1. portfolio.json
    try:
        p_path = os.path.join(base_dir, "portfolio.json")
        if os.path.exists(p_path):
            with open(p_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                holdings = data.get("holdings", {})
                fondesc = ", ".join([f"{k} ({v.get('shares', 0):.2f} adet)" for k, v in holdings.items()])
                context.append(f"- Geleneksel Portföy (portfolio.json): {fondesc}")
    except Exception as e:
        log.error(f"portfolio.json okunamadı: {e}")

    # 2. mevcut_portfoy.json
    try:
        m_path = os.path.join(base_dir, "mevcut_portfoy.json")
        if os.path.exists(m_path):
            with open(m_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                poz = data.get("pozisyonlar", [])
                p_list = ", ".join([f"{item.get('Kod', '')} ({item.get('Tutar', 0)} TL)" for item in poz])
                context.append(f"- Güncel Mevcut Portföy (mevcut_portfoy.json): {p_list}")
    except Exception as e:
        log.error(f"mevcut_portfoy.json okunamadı: {e}")

    # 3. acik_pozisyonlar.json
    try:
        a_path = os.path.join(base_dir, "acik_pozisyonlar.json")
        if os.path.exists(a_path):
            with open(a_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                a_list = ", ".join([f"{k} (Maliyet: {v.get('maliyet', 0)})" for k, v in data.items()])
                if a_list:
                    context.append(f"- Açık Pozisyonlar (acik_pozisyonlar.json): {a_list}")
    except Exception as e:
        log.error(f"acik_pozisyonlar.json okunamadı: {e}")

    if not context:
        return "Şu anda okunan herhangi bir yerel portföy verisi bulunamadı."
    
    return "\n".join(context)

def extract_video_id(url: str) -> str:
    """YouTube URL'sinden Video ID'sini çıkarır."""
    pattern = r'(?:https?:\/\/)?(?:www\.)?(?:youtube\.com\/(?:[^\/\n\s]+\/\S+\/|(?:v|e(?:mbed)?)\/|\S*?[?&]v=)|youtu\.be\/)([a-zA-Z0-9_-]{11})'
    match = re.search(pattern, url)
    return match.group(1) if match else None

def get_video_transcript(video_id: str) -> str:
    """Video ID'sine göre altyazıları indirir."""
    try:
        # Eski get_transcript sınıfa ait olmadığında fallback sağlayan blok:
        api = YouTubeTranscriptApi()
        transcript_list = api.list(video_id)
        transcript = transcript_list.find_transcript(['tr', 'en'])
        res = transcript.fetch()
        formatter = TextFormatter()
        return formatter.format_transcript(res)
    except Exception as e:
        log.error(f"Altyazı çekilirken hata oluştu: {e}")
        return None

def summarize_with_gemini(text: str, portfolio_context: str) -> str:
    """YouTube deşifresini ve portföy durumunu birleştirerek yorumlar."""
    if not GEMINI_API_KEY:
        return "Gemini API anahtarı tanımlı olmadığı için özetleme yapılamadı. .env dosyasına GEMINI_API_KEY ekleyin."
        
    try:
        prompt = (
            "Sen uzman bir portföy yöneticisi ve finansal tablo analisti yapay zekasın. \n"
            "Aşağıda bir YouTube finans videosunun deşifresi ile bir yatırımcının botlarla yönetilen mevcut portföy durumu yer alıyor.\n\n"
            "Yatırımcının telegram üzerinden yönettiği 4 temel işlem grubu var:\n"
            " - **ETFsearch**: Yabancı ABD ETF'leri, yabancı hisseler ve global teknoloji.\n"
            " - **Tefas Analiz (Mutlak Getiri)**: Mutlak getiri hedefli, daha risksiz veya arbitraj odaklı yerel fonlar.\n"
            " - **Tefas Analiz (Piyasa)**: Borsa İstanbul ve hisse yoğun değişken/Piyasa fonları.\n"
            " - **Kripto Emtia (Alarm)**: Altın, Gümüş, Bakır, Petrol ve tüm Kripto paralar.\n\n"
            "Görevlerin:\n"
            "1. VİDEO ÖZETİ: Videoda vurgulanan piyasa dinamiklerini, hisse, emtia (altın vs.) veya makro beklentileri 2-3 madde ile özetle.\n"
            "2. GRUP VE PORTFÖY BAĞLANTISI: Videodan çıkardığın sonuçları doğrudan yukarıdaki 4 Telegram grubu ve yatırımcının elindeki JSON'dan okunan portföyleriyle eşleştir. Örneğin: 'Bu video ETFsearch grubunu ilgilendiriyor çünkü...' veya 'Kripto Emtia grubunda gümüş alarmı dikkate alınabilir' gibi. Hangi grupta hangi aksiyon alınabileceğine dair stratejiler üret.\n\n"
            f"--- KULLANICININ YEREL PORTFÖYÜ ---\n{portfolio_context}\n\n"
            f"--- YOUTUBE VİDEO DEŞİFRESİ ---\n{text}\n\n"
            "Yanıtını okuması kolay olsun, lütfen telegram uyumlu (Markdown) maddeleme kullanarak ilet."
        )
        
        
        # En fazla 2 kez tekrar dene (Rate limit için)
        for attempt in range(3):
            try:
                response = model.generate_content(prompt)
                return response.text
            except Exception as e:
                err_str = str(e)
                if "429" in err_str or "Quota exceeded" in err_str:
                    if attempt < 2:
                        log.warning("Rate limit aşıldı, 30 saniye bekleniyor...")
                        time.sleep(30)
                        continue
                log.error(f"Gemini API hatası: {e}")
                return f"Özet çıkarılırken bir hata oluştu: {err_str}"
        return "Tüm yeniden denemelere rağmen limit aşıldı. Lütfen 1 dakika sonra tekrar deneyin."
    except Exception as e:
        log.error(f"Genel özetleme hatası: {e}")
        return f"Özet çıkarılırken beklenmeyen bir hata oluştu: {str(e)}"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Bot başlatıldığında gönderilecek mesaj."""
    # Chat ID'yi kaydet ki IDE'den push yapabilelim
    chat_id = update.message.chat_id
    with open("known_chat_ids.txt", "w") as f:
        f.write(str(chat_id))
        
    welcome_text = (
        "👋 Merhaba! Ben Ali LLM Yönetim Asistanı Botu (@AliLLMYorumBot).\n\n"
        "İçinde altyazı bulunan bir YouTube linki gönderdiğinde, "
        "videoyu Google Gemini ile özetlerim ve hemen senin sistemindeki yerel "
        "portföy algoritmalarına (JSON) göre yorumlarım."
    )
    await update.message.reply_text(welcome_text)

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Gelen mesajları kontrol edip YouTube linki varsa işler."""
    if update.message:
        chat_id = update.message.chat_id
        with open("known_chat_ids.txt", "w") as f:
            f.write(str(chat_id))
            
    text = update.message.text
    if not text:
        return

    video_id = extract_video_id(text)
    if not video_id:
        return

    # Link tespit edildiğinde kullanıcıya bilgi verelim
    status_msg = await update.message.reply_text("⏳ YouTube linki algılandı! Altyazı çekiliyor...")

    transcript = get_video_transcript(video_id)
    if not transcript:
        await status_msg.edit_text("❌ Bu videonun altyazısı bulunamadı veya çekilemedi.")
        return

    await status_msg.edit_text("🤖 Altyazı çekildi. Piyasaya soruluyor (ücretsiz limitlere takılırsak bot otomatik olarak 30 saniye bekleyip tekrar deneyecek)...")
    
    port_context = get_portfolio_context()
    summary = summarize_with_gemini(transcript, port_context)
    
    # Telegram mesajları 4096 karakter boyutunda olabilir.
    if len(summary) > 4000:
        summary = summary[:4000] + "\n\n[ÖZET KESİLDİ LİMİTE ULAŞILDI]"

    try:
        await status_msg.edit_text(summary, parse_mode='Markdown')
    except Exception as e:
        log.error(f"Markdown hatası: {e}. Düz metin gönderiliyor.")
        await status_msg.edit_text(summary)

if __name__ == '__main__':
    log.info("AliLLMYorumBot başlatılıyor...")
    
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    
    # Handler'lar
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    # Botu çalıştır
    app.run_polling()

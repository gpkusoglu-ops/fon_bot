# Telegram Bot Kurulum Kılavuzu

Bu belge, fon analiz sisteminin günlük raporlarını Telegram üzerinden alabilmeniz için gereken bot kurulum adımlarını anlatır.

## 1. Bot Oluşturma ve API Token Alma

Bu adımları **Telegram Web** üzerinden de kolayca yapabilirsiniz: [web.telegram.org](https://web.telegram.org)

1.  Telegram uygulamasını veya **Telegram Web**'i açın.
2.  Arama çubuğuna **`@BotFather`** yazın ve bu kullanıcıyı seçin (yanında mavi onay tiki olmalı).
3.  **Start** butonuna basın veya `/start` yazın.
4.  Yeni bir bot oluşturmak için **`/newbot`** komutunu gönderin.
5.  BotFather sizden botunuz için bir **İsim (Name)** isteyecek (örn: `Fon Analiz Botu`). Bir isim girin.
6.  Ardından bir **Kullanıcı Adı (Username)** isteyecek. Bu benzersiz olmalı ve `bot` ile bitmeli (örn: `AliFonAnalizBot`).
7.  Başarılı olduğunda, BotFather size uzun bir mesaj gönderecek. Bu mesajın içinde **HTTP API Token** yer alır (örn: `123456789:ABCdefGHIjklMNOpqrsTUVwxyz`).
8.  Bu token'ı kopyalayın. Bu sizin **`TELEGRAM_BOT_TOKEN`** değerinizdir.

## 2. Chat ID Öğrenme

Botun mesajı kime göndereceğini bilmesi için `Chat ID`'nizi öğrenmemiz gerekiyor.

1.  Oluşturduğunuz botu Telegram'da bulun (verdiğiniz kullanıcı adıyla aratarak).
2.  Botu başlatmak için **Start**'a basın veya bot'a "Merhaba" gibi herhangi bir mesaj gönderin.
3.  Terminalinizi açın ve proje dizininde (`/Users/alimacpc/fon`) şu komutları sırasıyla çalıştırın:
    
    ```bash
    # Token'ınızı buraya yapıştırın
    export TELEGRAM_BOT_TOKEN='BURAYA_TOKENINIZI_YAPISTIRIN'
    
    # Yardımcı betiği çalıştırın
    python3 get_chat_id.py
    ```

4.  Betik başarılı olursa size **`CHAT_ID`** değerini verecektir (örn: `123456789`).

## 3. Sistemi Çalıştırma (Bot Entegrasyonu ile)

Artık Token ve Chat ID'ye sahipsiniz. Sistemi çalıştırmak için bu bilgileri tanımlamanız yeterli.

### Tek Seferlik Çalıştırma

Terminalde şu komutu (kendi bilgilerinizle doldurarak) çalıştırın:

```bash
export TELEGRAM_BOT_TOKEN='TOKENINIZ'
export TELEGRAM_CHAT_ID='CHAT_IDNIZ'
export OPENAI_API_KEY='sk-...' # KAP analizi için (varsa)

python3 telegram_bot.py
```

### Kalıcı Hale Getirme (Otomatik Çalıştırma İçin)

Bu ayarları `daily_run.sh` dosyanızın veya `.zshrc` profilinizin içine ekleyebilirsiniz.

Örnek `daily_run.sh` içeriği:

```bash
#!/bin/bash
cd /Users/alimacpc/fon

# API Anahtarları
export TELEGRAM_BOT_TOKEN='...'
export TELEGRAM_CHAT_ID='...'
export OPENAI_API_KEY='...'

# Sanal ortam varsa aktif edin (opsiyonel)
# source venv/bin/activate

# Botu çalıştır
python3 telegram_bot.py >> daily_run.log 2>&1
```

## Notlar

*   **Veri Çekme**: Sistemi ilk çalıştırdığınızda (veya `--api` moduyla), TEFAS'tan son 400 günlük veriler çekilir. Bu işlem internet hızınıza bağlı olarak birkaç dakika sürebilir. Sonraki çalıştırmalarda, sadece eksik günler tamamlanır.
## 4. Günlük Otomatik Çalıştırma (Cronjob)

Botun her gün belirli bir saate (örneğin piyasa kapandıktan sonra 18:30'da) otomatik çalışması için **Cron** kullanabilirsiniz.

1.  Terminalde şu komutu yazarak zamanlayıcı dosyasını açın:
    ```bash
    env EDITOR=nano crontab -e
    ```
2.  Açılan ekrana şu satırı ekleyin (dosya yollarını kendi kullanıcınıza göre düzenleyin):
    ```bash
    # Her gün saat 18:30'da çalışır
    30 18 * * * cd /Users/alimacpc/fon && ./daily_run.sh
    ```
3.  Kaydetmek için `Ctrl + O`, `Enter`, sonra çıkmak için `Ctrl + X` tuşlarına basın.

**Önemli Notlar:**
*   **Bilgisayar Açık Olmalı:** Bu yöntem sadece bilgisayarınız o saatte açık ve internete bağlıysa çalışır.
*   **Uyku Modu:** Mac'iniz uyku modundaysa çalışmayabilir. "Energy Saver" ayarlarından belirli saatte uyanmasını sağlayabilirsiniz.
*   **Bulut Sunucu (VPS):** Eğer bilgisayarınızı sürekli açık tutmak istemiyorsanız, bu sistemi çok ucuz bir bulut sunucuya (AWS, DigitalOcean, Google Cloud vb.) kurmanız gerekir.

## 5. Manuel Çalıştırma (Elle Tetikleme)

Eğer saat 18:30'da bilgisayarınız kapalıysa veya raporu o an almak istiyorsanız, terminali açıp şu komutu yazmanız yeterlidir:

```bash
cd /Users/alimacpc/fon && ./daily_run.sh
```

Bu komut, o günkü verileri çeker, analizi yapar ve size Telegram'dan güncel raporu gönderir.

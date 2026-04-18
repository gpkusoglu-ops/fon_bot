ETF_UNIVERSE = {
    # 📈 GENİŞ PİYASA & ENDEKSLER (Geniş Piyasa)
    "SPY": "S&P 500", "IVV": "S&P 500", "VOO": "S&P 500", "QQQ": "Nasdaq 100", 
    "QQQM": "Nasdaq 100 (Mini)", "VTI": "Total Stock Mkt", "DIA": "Dow Jones", 
    "IWM": "Russell 2000", "RSP": "S&P 500 Equal Wght", "SCHX": "US Large-Cap", 
    "VV": "Large-Cap Value", "MDY": "S&P MidCap 400", "IJH": "S&P MidCap", 
    "IJR": "S&P SmallCap", "VBR": "Small-Cap Value", "VBK": "Small-Cap Growth", 
    "IWO": "Russell 1000 Val", "IWF": "Russell 1000 Grwth", "ITOT": "Total Market",
    "VT": "Global Total Mkt", "SPYD": "S&P High Yield", "SPYG": "S&P 500 Growth",
    "SPYV": "S&P 500 Value", "IWB": "Russell 1000",
    
    # 💸 BEDELSİZ & TEMETTÜ (Temettü)
    "SCHD": "US Dividend", "VYM": "High Dividend", "VIG": "Dividend Apprec",
    "SDY": "S&P Dividend", "DVY": "Select Dividend", "NOBL": "Dividend Aristocrat",
    "FVD": "First Trust Value", "HDV": "High Div Yield", "DGRO": "Core Dividend",
    "VYMI": "Intl High Div", "DON": "MidCap Dividend", "DES": "SmallCap Dividend",
    "DGRW": "Dividend Growth", "RDIV": "Rev. S&P Dividend",
    
    # 💻 TEKNOLOJİ (Teknoloji)
    "XLK": "Teknoloji (SPDR)", "VGT": "Bilgi Tech.", "IYW": "US Tech", 
    "FTEC": "Internet & Tech", "IXN": "Global Tech", "XNTK": "Tech Trends", 
    "IGV": "Expanded Tech", "ROM": "Robotics & Tech", "TECL": "Tech (Direxion)",
    
    # ⚡ YARI İLETKEN (Çip)
    "SMH": "Çip (VanEck)", "SOXX": "Çip (iShares)", "XSD": "Yarı İletken (SPDR)",
    "PSI": "Yarı İletken (Invesco)", "SOXQ": "Semi (Invesco)", "FTXL": "First Trust Semi",
    
    # 🧬 SAĞLIK & BİYOTEK (Sağlık)
    "XLV": "Sağlık Sektörü", "VHT": "Sağlık", "IBB": "Biyoteknoloji", 
    "XBI": "Biyoteknoloji (SPDR)", "IYH": "US Healthcare", "IHI": "Medical Devices", 
    "PPH": "Pharmaceuticals", "FHLC": "Fidelity Health", "RXD": "Rydex Health",
    "IDNA": "Genomics (iShares)", "XPH": "Pharma (SPDR)",
    
    # 🏦 FİNANS & BANKA (Finans)
    "XLF": "Finans Sektörü", "VFH": "Financials", "KRE": "Bölgesel Bankalar",
    "IYF": "US Financials", "KBE": "Bankalar", "IAI": "Broker/Dealer",
    "XBD": "Bankalar (SPDR)", "FNCL": "Fidelity Financial", "IAT": "US Broker-Dealers",
    "DPST": "Regional Banks",
    
    # 🛢️ ENERJİ (Petrol & Enerji)
    "XLE": "Enerji Sektörü", "VDE": "Enerji", "XOP": "Petrol & Gaz Arama",
    "OIH": "Petrol Hizmetleri", "IYE": "US Energy", "IXC": "Global Energy",
    "FCG": "First Trust Nat Gas", "AMLP": "Alps Alerian MLP", "FENY": "Fidelity Energy",
    "CRAK": "Copper Miners", "PXE": "Oil & Gas Exp.",
    
    # 🏭 ENDÜSTRİ & HAVACILIK (Endüstri)
    "XLI": "Endüstri", "VIS": "Endüstri (Vanguard)", "IYJ": "US Industrials",
    "ITA": "Havacılık & Savunma", "XAR": "Havacılık & Sav.", "PPA": "Havacılık (Invesco)",
    "PAVE": "US Infrastructure", "FIDU": "Fidelity Ind.", "EXI": "Global Industrials",
    
    # 🏢 GAYRİMENKUL & GYO (Real Estate)
    "XLRE": "Gayrimenkul", "VNQ": "Real Estate", "IYR": "Real Estate (US)", 
    "SCHH": "US REITs", "USRT": "Core US REIT", "REZ": "Residential REIT",
    "VNQI": "Global Real Estate", "FREL": "Fidelity Real Est.",
    
    # 🛒 TÜKETİM ÜRÜNLERİ (Tüketim)
    "XLY": "Keyfi Tüketim", "XLP": "Zorunlu Tüketim", "VCR": "Consumer Disc",
    "VDC": "Consumer Staples", "IYC": "US Consumer Serv", "XRT": "S&P Perakende (Retail)",
    "RDI": "Retail (Invesco)", "FDIS": "Fidelity Disc.", "FSTA": "Fidelity Staples",
    
    # 🪨 HAMMADDE (Materials)
    "XLB": "Malzeme (Materials)", "VAW": "Materials", "IYM": "US Basic Materials",
    "GUNR": "Global Upstream", "FMAT": "Fidelity Materials",
    
    # 🥇 EMTİA: ALTIN, GÜMÜŞ, MADEN (Emtia)
    "GLD": "Altın", "IAU": "Altın (iShares)", "SGOL": "Fiziksel Altın",
    "SLV": "Gümüş", "SIVR": "Fiziksel Gümüş", 
    "PDBC": "Geniş Emtia", "GSG": "Emtia Sepeti", "DBC": "Emtia Endeksi",
    "USO": "Petrol (Ham)", "BNO": "Brent Petrol", "UNG": "Doğalgaz",
    "COPX": "Bakır Madenleri", "URNM": "Uranyum Madenleri", "URA": "Uranyum (Global)",
    "GDX": "Altın Madencileri", "GDXJ": "Junior Altın Mad.", "SIL": "Gümüş Madencileri",
    "DBA": "Tarım Emtiaları", "WEAT": "Buğday", "CORN": "Mısır", "DBB": "Baz Metaller",
    
    # ₿ KRİPTO & BLOCKCHAIN (Kripto)
    "IBIT": "Bitcoin (BlackRock)", "FBTC": "Bitcoin (Fidelity)", "ARKB": "Bitcoin (ARK)",
    "BITO": "Bitcoin Vadeli", "BLOK": "Blockchain & Kripto", "WGMI": "Bitcoin Miners",
    "SATO": "Crypto Industry", "BITQ": "Crypto Economy",
    
    # 🚀 İNOVASYON & YENİ NESİL (Tematik)
    "ARKK": "İnovasyon (ARK)", "ARKW": "Web İnovasyon", "ARKG": "Genomik",
    "BOTZ": "Robotik & AI", "ROBO": "Robotik & Otomasyon", "AIQ": "Yapay Zeka (AI)",
    "SKYY": "Bulut Bilişim", "CLOU": "Bulut (Global X)", "CIBR": "Siber Güvenlik",
    "HACK": "Siber Güvenlik", "BUG": "Siber Gvnlk (GlobalX)", "LIT": "Lityum & Batarya",
    "TAN": "Güneş Enerjisi (Solar)", "ICLN": "Temiz Enerji", "PBW": "Temiz Enerji",
    "MOO": "Tarım Otomasyonu", "ARKF": "Fintech (ARK)", "FINX": "Fintech (GlobalX)",
    "KWEB": "Çin İnternet", "CQQQ": "Çin Tech", "CHIQ": "China IT",
    
    # 🌍 GELİŞMİŞ & GELİŞEN PİYASALAR (Global)
    "VEA": "Gelişmiş Piyasalar", "IEFA": "Core MSCI EAFE", "VGK": "Avrupa",
    "EZU": "Avrupa Piyasaları", "EWJ": "Japonya", "EWG": "Almanya", "EWU": "B. Krallık",
    "VWO": "Gelişen Piyasalar (EM)", "IEMG": "Gelişen Piyasa", "EEM": "MSCI Emerging",
    "MCHI": "Çin (MSCI)", "INDA": "Hindistan", "EPI": "Hindistan (WisdomTree)",
    "EWW": "Meksika", "EWZ": "Brezilya", "TUR": "Türkiye (MSCI)", "EWY": "Kore",
    "EWT": "Tayvan", "EWS": "Singapur", "EWA": "Avustralya", "EWC": "Kanada",
    "EFA": "Uluslararası Fon", "AAXJ": "Asya Pasifik",
    
    # 📜 TAHVİL (Bono)
    "BND": "Total Bond Market", "AGG": "Core US Aggregate", "TLT": "20+ Yıl Hazine",
    "IEF": "7-10 Yıl Tahvil", "SHY": "1-3 Yıl Tahvil", "LQD": "Şirket Tahvili",
    "HYG": "Yüksek Getirili (Çöp)", "JNK": "High Yield Bond", "MUB": "Belediye Tahvili",
    "BIL": "1-3 Ay Bonolar", "SHV": "Kısa Vade Hazine", "BNDX": "Uluslararası Tahvil",
    "VCIT": "Intl Corporate", "VMBS": "Tax-Exempt", "GOVT": "US Treasuries"
}

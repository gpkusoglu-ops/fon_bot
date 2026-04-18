import sqlite3
import pandas as pd

def check_january_tefas():
    try:
        conn = sqlite3.connect('tefas_history.db')
        
        # Check available dates in January
        query = "SELECT DISTINCT date FROM fund_prices WHERE date LIKE '2026-01-%' ORDER BY date"
        dates = pd.read_sql_query(query, conn)
        print(f"Ocak ayında bulunan TEFAS fiyat gün sayısı: {len(dates)}")
        if len(dates) > 0:
            print("Örnek günler:")
            print(dates.head(5))
            print("...")
            print(dates.tail(5))
            
        # Check specific funds
        funds = ['TLY', 'AES', 'PBR', 'PHE']
        for f in funds:
            q = f"SELECT count(*) as c FROM fund_prices WHERE kod = '{f}' AND date LIKE '2026-01-%'"
            c = pd.read_sql_query(q, conn)['c'].iloc[0]
            print(f"{f} için Ocak ayı veri sayısı: {c}")
            
    except Exception as e:
        print(f"HATA: {e}")

if __name__ == '__main__':
    check_january_tefas()

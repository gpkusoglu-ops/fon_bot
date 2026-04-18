from tefas import Crawler
from datetime import datetime, timedelta
import pandas as pd

def test():
    crawler = Crawler()
    end_date = datetime.now()
    start_date = end_date - timedelta(days=35)
    
    start_str = start_date.strftime("%Y-%m-%d")
    end_str = end_date.strftime("%Y-%m-%d")
    
    print(f"Fetching from {start_str} to {end_str}...")
    try:
        df = crawler.fetch(start=start_str, end=end_str)
        print(f"Total rows fetched: {len(df)}")
        if not df.empty:
            print("Full Column List:", df.columns.tolist())
            print("First 10 rows (truncated columns):")
            print(df.iloc[:10, :10])
            # Check if any column contains strings like 'PHE', 'PBR', etc.
            sample_codes = ['PHE', 'PBR', 'THF']
            for col in df.columns:
                matches = df[df[col].astype(str).isin(sample_codes)]
                if not matches.empty:
                    print(f"Found fund codes in column: '{col}'")
                    break
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test()

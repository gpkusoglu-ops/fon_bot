
import pykap
import datetime

def test_pykap_v4():
    try:
        print("--- Testing BISTCompany('ADGYO') ---")
        try:
            k = pykap.BISTCompany("ADGYO")
            # Default might be last 1 month or year
            # Let's try to get last 5 disclosures
            # inspect method signature? No, just try default or args
            start_date = (datetime.date.today() - datetime.timedelta(days=10)).strftime("%Y-%m-%d")
            end_date = datetime.date.today().strftime("%Y-%m-%d")
            
            # Signature guess: from_date, to_date
            disclosures = k.get_historical_disclosure_list(from_date=start_date, to_date=end_date)
            
            print(f"ADGYO Disclosures (Last 10 Days): {len(disclosures)}")
            if disclosures:
                print(disclosures[:2]) # Print first 2
        except Exception as e:
            print(f"ADGYO Failed: {e}")

        print("\n--- Testing BISTCompany('PHE') ---")
        try:
            k = pykap.BISTCompany("PHE")
            disclosures = k.get_historical_disclosure_list(from_date=start_date, to_date=end_date)
            
            print(f"PHE Disclosures (Last 10 Days): {len(disclosures)}")
            if disclosures:
                print(disclosures[:2])
            else:
                print("No disclosures found for PHE.")
        except Exception as e:
            print(f"PHE Failed: {e}")

    except Exception as e:
        print(f"General Error: {e}")

if __name__ == "__main__":
    test_pykap_v4()

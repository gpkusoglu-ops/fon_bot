import asyncio
import json

async def main():
    with open('/Users/alimacpc/fon/last_model_portfoy.txt', 'r') as f:
        d = json.load(f)
        
    bolum_2 = d.get("bolum_2", "")
    bolum_3 = d.get("bolum_3", "")
    bolum_4 = d.get("bolum_4", "")
    bolum_5 = d.get("bolum_5", "")

    import us_paper_trader
    paper = us_paper_trader.get_paper_trader_report()
    bolum_1 = paper.get("bolum_1", "")

    final_end_msg = "BAŞLIK\n"
    if bolum_1: final_end_msg += bolum_1 + "\n───────────────\n"
    if bolum_2: final_end_msg += bolum_2 + "\n───────────────\n"
    if bolum_3: final_end_msg += bolum_3 + "\n───────────────\n"
    if bolum_4: final_end_msg += bolum_4 + "\n───────────────\n"
    if bolum_5: final_end_msg += bolum_5 + "\n───────────────\n"
    
    print(final_end_msg)

asyncio.run(main())

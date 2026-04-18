import asyncio
import sys
import os

# Add parent directory to path to absolute import
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import tefas_fon_secici as t

async def run():
    r = await t.analiz_ve_secim_yap('Fintables_Analiz_Raporu_2026-03-11.xlsx')
    with open("test_msg.txt", "w", encoding="utf-8") as f:
        f.write(r.get("msg", ""))

asyncio.run(run())

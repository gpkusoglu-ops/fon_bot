import pandas as pd
import os

df = pd.read_csv('/Users/alimacpc/fon/tum_fon_turleri.csv')

out_path = "/Users/alimacpc/.gemini/antigravity/brain/cebc3d05-d933-43e8-ab69-26aa98627338/tum_fon_turleri.md"

md_content = "# Devasa ABD ETF Kategori Sözlüğü 🇺🇸\n\n"
md_content += "Bu tablo, Amerika piyasasındaki 4801 adet ETF'in bot algoritması tarafından hangi makro sepete yerleştirildiğini gösterir.\n\n"

# Çok uzun olduğu için sekmelere ayırmak en iyisi
for cat, group in df.groupby('Kategori (Sektör Tipi)'):
    md_content += f"## {cat} ({len(group)} Fon)\n\n"
    md_content += "| Ticker | Tür | Fon Adı |\n|:---|:---|:---|\n"
    for _, row in group.iterrows():
        md_content += f"| **{row['Ticker (Sembol)']}** | {cat} | {row['Fon Adı (Name)']} |\n"
    md_content += "\n---\n\n"

with open(out_path, "w", encoding="utf-8") as f:
    f.write(md_content)
    
print(f"MD file created at {out_path}")

import json
import time

import pandas as pd

from coletar import BASE, get, preparar_banco

con = preparar_banco()
con.execute("""
    CREATE TABLE IF NOT EXISTS timelines (
        match_id TEXT PRIMARY KEY,
        dados    TEXT
    )
""")

top_ids = pd.read_csv("minhas_partidas.csv").query("rota == 'TOP'")["match_id"]
ja_salvas = {l[0] for l in con.execute("SELECT match_id FROM timelines")}
faltam = [m for m in top_ids if m not in ja_salvas]
print(f"Já salvas: {len(ja_salvas)} | Faltam: {len(faltam)}")

for n, match_id in enumerate(faltam, start=1):
    dados = get(f"{BASE}/lol/match/v5/matches/{match_id}/timeline")
    con.execute("INSERT INTO timelines VALUES (?, ?)", (match_id, json.dumps(dados)))
    con.commit()
    print(f"{n}/{len(faltam)} {match_id}")
    time.sleep(1.3)

con.close()
print("Concluído.")
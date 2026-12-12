import json
import sqlite3

import pandas as pd

from coletar import BANCO, NOME, TAG, buscar_puuid

puuid = buscar_puuid(NOME, TAG)
con = sqlite3.connect(BANCO)
linhas = []

for match_id, versao, dados in con.execute("SELECT * FROM partidas"):
    info = json.loads(dados)["info"]
    if info["gameDuration"] < 300:  # ignora remakes
        continue

    eu = next(p for p in info["participants"] if p["puuid"] == puuid)
    oponente = next(
        (p for p in info["participants"]
         if p["teamPosition"] == eu["teamPosition"] and p["teamId"] != eu["teamId"]),
        None,
    )
    minutos = info["gameDuration"] / 60

    linhas.append({
        "match_id": match_id,
        "data": pd.to_datetime(info["gameCreation"], unit="ms"),
        "patch": ".".join(versao.split(".")[:2]),
        "rota": eu["teamPosition"],
        "campeao": eu["championName"],
        "oponente": oponente["championName"] if oponente else None,
        "vitoria": eu["win"],
        "abates": eu["kills"],
        "mortes": eu["deaths"],
        "assistencias": eu["assists"],
        "cs_min": round((eu["totalMinionsKilled"] + eu["neutralMinionsKilled"]) / minutos, 1),
        "ouro": eu["goldEarned"],
        "dano": eu["totalDamageDealtToChampions"],
        "duracao_min": round(minutos, 1),
    })

df = pd.DataFrame(linhas).sort_values("data")
df.to_csv("minhas_partidas.csv", index=False)

print(f"{len(df)} partidas extraídas")
print(df["rota"].value_counts())
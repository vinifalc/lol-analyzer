import json
import sqlite3

import pandas as pd

from coletar import BANCO, NOME, TAG, buscar_puuid

puuid = buscar_puuid(NOME, TAG)
con = sqlite3.connect(BANCO)
top = pd.read_csv("minhas_partidas.csv").query("rota == 'TOP'")


def estado(frames, pid, minuto):
    if len(frames) <= minuto:
        return None
    f = frames[minuto]["participantFrames"][str(pid)]
    return {
        "ouro": f["totalGold"],
        "cs": f["minionsKilled"] + f["jungleMinionsKilled"],
        "xp": f["xp"],
    }


linhas = []
for match_id in top["match_id"]:
    partida = json.loads(con.execute(
        "SELECT dados FROM partidas WHERE match_id = ?", (match_id,)).fetchone()[0])
    timeline = json.loads(con.execute(
        "SELECT dados FROM timelines WHERE match_id = ?", (match_id,)).fetchone()[0])

    jogadores = partida["info"]["participants"]
    eu = next(p for p in jogadores if p["puuid"] == puuid)
    op = next((p for p in jogadores if p["teamPosition"] == "TOP"
               and p["teamId"] != eu["teamId"]), None)
    if op is None:
        continue

    frames = timeline["info"]["frames"]
    linha = {"match_id": match_id}

    for minuto in (10, 15):
        meu, dele = estado(frames, eu["participantId"], minuto), estado(frames, op["participantId"], minuto)
        for chave in ("ouro", "cs", "xp"):
            linha[f"dif_{chave}_{minuto}"] = (meu[chave] - dele[chave]) if meu and dele else None
        linha[f"cs_{minuto}"] = meu["cs"] if meu else None

    abates = [e for fr in frames for e in fr["events"]
              if e["type"] == "CHAMPION_KILL" and e["timestamp"] < 600_000]
    linha["mortes_antes_10"] = sum(e["victimId"] == eu["participantId"] for e in abates)
    linha["abates_antes_10"] = sum(e.get("killerId") == eu["participantId"] for e in abates)
    linhas.append(linha)

df = top.merge(pd.DataFrame(linhas), on="match_id")
df.to_csv("top_timeline.csv", index=False)

print(f"{len(df)} partidas com linha do tempo")
colunas = ["dif_ouro_10", "dif_cs_10", "dif_ouro_15", "dif_cs_15", "cs_10", "mortes_antes_10"]
print(df.groupby("vitoria")[colunas].mean().round(1).T)
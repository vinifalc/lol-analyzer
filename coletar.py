import json
import os
import sqlite3
import time
from urllib.parse import quote

import requests
from dotenv import load_dotenv

load_dotenv()
HEADERS = {"X-Riot-Token": os.getenv("RIOT_API_KEY")}
BASE = "https://americas.api.riotgames.com"
BANCO = "lol.db"

NOME = "Vinniboy"
TAG = "BR1"


def get(url):
    """Faz a requisição e espera se a Riot pedir (erro 429)."""
    while True:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        if resp.status_code == 429:
            espera = int(resp.headers.get("Retry-After", 10))
            print(f"Limite atingido, aguardando {espera}s...")
            time.sleep(espera)
            continue
        resp.raise_for_status()
        return resp.json()


def buscar_puuid(nome, tag):
    url = f"{BASE}/riot/account/v1/accounts/by-riot-id/{quote(nome)}/{quote(tag)}"
    return get(url)["puuid"]


def listar_ranqueadas(puuid):
    todas, start = [], 0
    while True:
        url = (f"{BASE}/lol/match/v5/matches/by-puuid/{puuid}/ids"
               f"?queue=420&start={start}&count=100")
        lote = get(url)
        if not lote:
            break
        todas.extend(lote)
        start += 100
        time.sleep(1.2)
    return todas


def preparar_banco():
    con = sqlite3.connect(BANCO)
    con.execute("""
        CREATE TABLE IF NOT EXISTS partidas (
            match_id TEXT PRIMARY KEY,
            versao   TEXT,
            dados    TEXT
        )
    """)
    return con


def baixar_partidas(con, ids):
    ja_salvas = {linha[0] for linha in con.execute("SELECT match_id FROM partidas")}
    faltam = [i for i in ids if i not in ja_salvas]
    print(f"Já salvas: {len(ja_salvas)} | Faltam: {len(faltam)}")

    for n, match_id in enumerate(faltam, start=1):
        dados = get(f"{BASE}/lol/match/v5/matches/{match_id}")
        versao = dados["info"]["gameVersion"]
        con.execute("INSERT INTO partidas VALUES (?, ?, ?)",
                    (match_id, versao, json.dumps(dados)))
        con.commit()
        print(f"{n}/{len(faltam)} {match_id}")
        time.sleep(1.3)  # ~90 requisições a cada 2 min


if __name__ == "__main__":
    puuid = buscar_puuid(NOME, TAG)
    ids = listar_ranqueadas(puuid)
    print("Total de ranqueadas:", len(ids))
    con = preparar_banco()
    baixar_partidas(con, ids)
    con.close()
    print("Concluído.")
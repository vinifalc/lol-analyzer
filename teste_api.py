import os
from urllib.parse import quote

import requests
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("RIOT_API_KEY")
if not API_KEY:
    raise SystemExit("Chave não encontrada. Confira o arquivo .env")

HEADERS = {"X-Riot-Token": API_KEY}
BASE = "https://americas.api.riotgames.com"

# Seu Riot ID: o que aparece como Nome#TAG no jogo
NOME = "Vinniboy"
TAG = "BR1"

# 1) Riot ID -> PUUID
url_conta = f"{BASE}/riot/account/v1/accounts/by-riot-id/{quote(NOME)}/{quote(TAG)}"
resp = requests.get(url_conta, headers=HEADERS)
print("Status conta:", resp.status_code)
if resp.status_code != 200:
    raise SystemExit(f"Erro: {resp.text}")
puuid = resp.json()["puuid"]

# 2) PUUID -> últimas 20 ranqueadas solo/duo
url_partidas = f"{BASE}/lol/match/v5/matches/by-puuid/{puuid}/ids?queue=420&count=20"
partidas = requests.get(url_partidas, headers=HEADERS).json()
print("Partidas encontradas:", len(partidas))
print(partidas[:3])
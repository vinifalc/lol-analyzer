import json
import sqlite3
from pathlib import Path

import pandas as pd
import requests

from coletar import BANCO, NOME, TAG, buscar_puuid

RIO_MIN, RIO_MAX = 14070, 15670  # faixa aproximada do rio (soma x + y no mapa)


def local(posicao, time):
    """Classifica onde aconteceu: seu lado do mapa, rio ou lado inimigo (aproximado)."""
    if not posicao:
        return "desconhecido"
    s = posicao["x"] + posicao["y"]
    if RIO_MIN <= s <= RIO_MAX:
        return "rio"
    lado_azul = s < RIO_MIN
    return "seu lado" if lado_azul == (time == 100) else "lado inimigo"


def carregar_itens():
    """Nomes dos itens em português (Data Dragon), guardados em arquivo após o primeiro download."""
    arquivo = Path("ddragon_items.json")
    if arquivo.exists():
        return json.loads(arquivo.read_text(encoding="utf-8"))
    versao = requests.get("https://ddragon.leagueoflegends.com/api/versions.json",
                          timeout=10).json()[0]
    dados = requests.get(
        f"https://ddragon.leagueoflegends.com/cdn/{versao}/data/pt_BR/item.json",
        timeout=10).json()["data"]
    itens = {}
    for item_id, item in dados.items():
        tags = item.get("tags", [])
        completo = ("into" not in item
                    and item.get("gold", {}).get("total", 0) >= 2000
                    and not {"Boots", "Consumable", "Trinket"} & set(tags))
        itens[item_id] = {"nome": item["name"], "completo": completo}
    arquivo.write_text(json.dumps(itens, ensure_ascii=False), encoding="utf-8")
    return itens


def visao(p):
    return {
        "placar_de_visao": p.get("visionScore"),
        "sentinelas_colocadas": p.get("wardsPlaced"),
        "sentinelas_destruidas": p.get("wardsKilled"),
        "sentinelas_de_controle": p.get("detectorWardsPlaced"),
    }


ITENS = carregar_itens()
puuid = buscar_puuid(NOME, TAG)
con = sqlite3.connect(BANCO)
top_ids = pd.read_csv("minhas_partidas.csv").query("rota == 'TOP'")["match_id"]
detalhes = []

for match_id in top_ids:
    partida = json.loads(con.execute(
        "SELECT dados FROM partidas WHERE match_id = ?", (match_id,)).fetchone()[0])
    linha_tempo = json.loads(con.execute(
        "SELECT dados FROM timelines WHERE match_id = ?", (match_id,)).fetchone()[0])

    info = partida["info"]
    jogadores = info["participants"]
    eu = next(p for p in jogadores if p["puuid"] == puuid)
    op = next((p for p in jogadores if p["teamPosition"] == "TOP"
               and p["teamId"] != eu["teamId"]), None)
    if op is None:
        continue

    nomes = {p["participantId"]: p["championName"] for p in jogadores}
    times = {p["participantId"]: p["teamId"] for p in jogadores}
    eu_id, op_id = eu["participantId"], op["participantId"]
    frames = linha_tempo["info"]["frames"]
    eventos = [e for f in frames for e in f["events"]]

    # ---------- itens completos (lista inteira, usada também no contexto das mortes) ----------
    def itens_completos(pid):
        lista = []
        for e in eventos:
            if e["type"] == "ITEM_PURCHASED" and e.get("participantId") == pid:
                item = ITENS.get(str(e["itemId"]))
                if item and item["completo"]:
                    lista.append({"min": round(e["timestamp"] / 60000, 1),
                                  "item": item["nome"]})
        return lista

    meus_itens = itens_completos(eu_id)
    itens_oponente = itens_completos(op_id)

    # ---------- curva da rota, minuto a minuto ----------
    curva = []
    for m in range(1, len(frames)):
        a = frames[m]["participantFrames"][str(eu_id)]
        b = frames[m]["participantFrames"][str(op_id)]
        curva.append({
            "min": m,
            "dif_ouro": a["totalGold"] - b["totalGold"],
            "dif_cs": (a["minionsKilled"] + a["jungleMinionsKilled"])
                      - (b["minionsKilled"] + b["jungleMinionsKilled"]),
            "dif_nivel": a["level"] - b["level"],
        })

    # ---------- contexto de cada morte ----------
    def pico_de_item(minuto_morte):
        """Itens completos de cada um até a morte e se o oponente fechou um item nos últimos 2 min."""
        meus = sum(1 for i in meus_itens if i["min"] <= minuto_morte)
        dele = sum(1 for i in itens_oponente if i["min"] <= minuto_morte)
        recentes = [i["item"] for i in itens_oponente
                    if minuto_morte - 2 <= i["min"] <= minuto_morte]
        return {
            "itens_a_mais_do_oponente": dele - meus,
            "oponente_completou_item_nos_ultimos_2_min": bool(recentes),
            "item_recente_do_oponente": recentes[-1] if recentes else None,
        }

    def contexto_morte(evento):
        m = int(evento["timestamp"] // 60000)
        if m < 1 or m >= len(frames):
            return {}
        f_eu = frames[m]["participantFrames"][str(eu_id)]
        f_op = frames[m]["participantFrames"][str(op_id)]
        stats = f_eu.get("championStats", {})
        vida = (round(100 * stats["health"] / stats["healthMax"])
                if stats.get("healthMax") else None)

        movimento = None
        antes, depois = f_eu.get("position"), evento.get("position")
        if antes and depois:
            avanco = (depois["x"] + depois["y"]) - (antes["x"] + antes["y"])
            if eu["teamId"] == 200:  # time vermelho avança no sentido contrário
                avanco = -avanco
            movimento = ("avançando" if avanco > 1500
                         else "recuando" if avanco < -1500 else "na mesma área")
        return {
            "vida_no_inicio_do_minuto_pct": vida,
            "ouro_nao_gasto_no_inicio_do_minuto": f_eu.get("currentGold"),
            "movimento_ate_a_morte": movimento,
            "dif_nivel_para_o_oponente": f_eu["level"] - f_op["level"],
        }

    # ---------- posições para o minimapa de cada morte ----------
    def mapa_da_morte(evento, minuto):
        """Ponto da morte, os 10 jogadores no início do minuto e o seu trajeto nos 2 min antes."""
        m = int(evento["timestamp"] // 60000)
        ponto = evento.get("position")
        if not ponto or m >= len(frames):
            return None
        quadro = frames[m]["participantFrames"]
        jogadores_no_mapa = []
        for pid, campeao in nomes.items():
            pos = quadro.get(str(pid), {}).get("position")
            if pos:
                jogadores_no_mapa.append({
                    "campeao": campeao,
                    "time": "aliado" if times[pid] == eu["teamId"] else "inimigo",
                    "eu": pid == eu_id,
                    "x": pos["x"], "y": pos["y"],
                })
        trajeto = []
        for k in range(max(0, m - 2), m + 1):
            pos = frames[k]["participantFrames"][str(eu_id)].get("position")
            if pos:
                trajeto.append({"min": k, "x": pos["x"], "y": pos["y"]})
        return {
            "min": minuto,             # mesmo minuto da morte na lista "mortes"
            "posicoes_do_minuto": m,   # as posições dos jogadores são do início deste minuto
            "morte": {"x": ponto["x"], "y": ponto["y"]},
            "jogadores": jogadores_no_mapa,
            "seu_trajeto": trajeto,
        }

    mortes, abates, mapas = [], [], []
    for e in eventos:
        if e["type"] != "CHAMPION_KILL":
            continue
        minuto = round(e["timestamp"] / 60000, 1)
        ajudantes = e.get("assistingParticipantIds", [])
        if e["victimId"] == eu_id:
            mortes.append({
                "min": minuto,
                "matador": nomes.get(e.get("killerId"), "torre ou tropas"),
                "ajudantes": [nomes[i] for i in ajudantes if i in nomes],
                "solo_do_oponente": e.get("killerId") == op_id and not ajudantes,
                "local": local(e.get("position"), eu["teamId"]),
                **contexto_morte(e),
                **pico_de_item(minuto),
            })
            mapa = mapa_da_morte(e, minuto)
            if mapa:
                mapas.append(mapa)
        elif e.get("killerId") == eu_id or eu_id in ajudantes:
            abates.append({
                "min": minuto,
                "vitima": nomes.get(e["victimId"]),
                "tipo": "abate" if e.get("killerId") == eu_id else "assistência",
            })

    def minuto_nivel_6(pid):
        for e in eventos:
            if e["type"] == "LEVEL_UP" and e.get("participantId") == pid and e.get("level") == 6:
                return round(e["timestamp"] / 60000, 1)
        return None

    def sentinelas_ate_15(pid):
        return sum(1 for e in eventos if e["type"] == "WARD_PLACED"
                   and e.get("creatorId") == pid and e["timestamp"] < 900_000)

    detalhes.append({
        "match_id": match_id,
        "data": pd.to_datetime(info["gameCreation"], unit="ms").strftime("%Y-%m-%d"),
        "campeao": eu["championName"],
        "oponente": op["championName"],
        "vitoria": eu["win"],
        "duracao_min": round(info["gameDuration"] / 60, 1),
        "placar_final": f'{eu["kills"]}/{eu["deaths"]}/{eu["assists"]}',
        "curva_minuto_a_minuto": curva,
        "mortes": mortes,
        "abates_e_assistencias": abates,
        "nivel_6_min": {"seu": minuto_nivel_6(eu_id), "oponente": minuto_nivel_6(op_id)},
        "itens_completos": {"seus": meus_itens[:3], "do_oponente": itens_oponente[:3]},
        "visao": {
            "sua": dict(visao(eu), sentinelas_ate_15_min=sentinelas_ate_15(eu_id)),
            "do_oponente": dict(visao(op), sentinelas_ate_15_min=sentinelas_ate_15(op_id)),
        },
        "placas_de_torre": {
            "suas": sum(1 for e in eventos if e["type"] == "TURRET_PLATE_DESTROYED"
                        and e.get("killerId") == eu_id),
            "do_oponente": sum(1 for e in eventos if e["type"] == "TURRET_PLATE_DESTROYED"
                               and e.get("killerId") == op_id),
        },
        "mapas_das_mortes": mapas,  # só para o minimapa do painel; não vai para o modelo
    })

detalhes.sort(key=lambda d: d["data"], reverse=True)
with open("partidas_detalhe.json", "w", encoding="utf-8") as f:
    json.dump(detalhes, f, ensure_ascii=False, indent=1)

print(f"{len(detalhes)} partidas detalhadas")
exemplo = next(d for d in detalhes if d["campeao"] == "Vayne" and d["oponente"] == "Garen")
print("\nMinimapa da primeira morte (Vayne vs Garen):")
if exemplo["mapas_das_mortes"]:
    mapa = exemplo["mapas_das_mortes"][0]
    print("Morte aos", mapa["min"], "min no ponto", mapa["morte"])
    print("Posições do início do minuto", mapa["posicoes_do_minuto"])
    for j in mapa["jogadores"]:
        marca = " (você)" if j["eu"] else ""
        print(f"  {j['campeao']:<12} {j['time']:<8} x={j['x']:>5} y={j['y']:>5}{marca}")
    print("Seu trajeto:", [(t["min"], t["x"], t["y"]) for t in mapa["seu_trajeto"]])
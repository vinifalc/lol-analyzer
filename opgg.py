import asyncio
import json
import re
from pathlib import Path

import requests
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

URL = "https://mcp-api.op.gg/mcp"
APP = "lol-analyzer/0.1"
AMOSTRA_MINIMA = 30  # abaixo disso, a winrate de uma opção é pouco confiável
ARQUIVO_DESCRICOES = Path("ddragon_itens_descricao.json")


async def _chamar(ferramenta, argumentos):
    async with streamable_http_client(URL) as canais:
        async with ClientSession(canais[0], canais[1]) as sessao:
            await sessao.initialize()
            resultado = await sessao.call_tool(ferramenta, argumentos)
            texto = resultado.content[0].text
            try:
                return json.loads(texto)
            except json.JSONDecodeError:
                return texto  # algumas ferramentas respondem em formato compacto, não JSON


# ---------- números do confronto ----------
def _winrate(opcao):
    return round(opcao["win"] / opcao["play"], 3) if opcao.get("play") else None


def _opcoes(lista, quantas):
    """Transforma a lista do OP.GG em opções com partidas, winrate e taxa de escolha."""
    saida = []
    for o in (lista or [])[:quantas]:
        opcao = {
            "itens": o.get("ids_names"),
            "partidas": o.get("play", 0),
            "winrate": _winrate(o),
            "escolha": round(o.get("pick_rate", 0), 3),
        }
        if opcao["partidas"] < AMOSTRA_MINIMA:
            opcao["amostra_pequena"] = True
        saida.append(opcao)
    return saida


def _winrate_do_confronto(d):
    """Soma partidas e vitórias de todos os itens iniciais.

    Todo jogador começa com algum item inicial, então essa soma cobre
    praticamente todas as partidas do confronto.
    """
    iniciais = d.get("starter_items") or []
    partidas = sum(o.get("play", 0) for o in iniciais)
    vitorias = sum(o.get("win", 0) for o in iniciais)
    if partidas == 0:
        return None
    return {"partidas": partidas, "vitorias": vitorias,
            "winrate": round(vitorias / partidas, 3)}


def _itens_por_ordem(d, quantas):
    """1º, 2º e 3º item completo mais comprados, cada um com sua winrate."""
    blocos = {}
    for bloco in d.get("single_items") or []:
        if 1 <= bloco.get("depth", 0) <= 3:
            blocos[f"item_{bloco['depth']}"] = _opcoes(bloco.get("items"), quantas)
    return blocos


def _combinacoes_de_3(d, quantas):
    for bloco in d.get("combination_items") or []:
        if bloco.get("depth") == 2:  # depth 2 = combinações de 3 itens
            return _opcoes(bloco.get("items"), quantas)
    return []


def _habilidades_ordem(d):
    prioridades = [{
        "prioridade": " > ".join(o.get("ids_names", [])),
        "partidas": o.get("play", 0), "winrate": _winrate(o),
    } for o in (d.get("skill_masteries") or [])[:2]]
    ordens = [{
        "ordem_nivel_1_a_15": o.get("order"),
        "partidas": o.get("play", 0), "winrate": _winrate(o),
    } for o in (d.get("skills") or [])[:2]]
    return {"prioridade_de_maximizar": prioridades, "ordem_mais_usada": ordens}


def _runas(d):
    saida = []
    for o in (d.get("runes") or [])[:3]:
        runa = {
            "arvore_principal": o.get("primary_page_name"),
            "runas_principais": o.get("primary_rune_names"),
            "arvore_secundaria": o.get("secondary_page_name"),
            "runas_secundarias": o.get("secondary_rune_names"),
            "partidas": o.get("play", 0), "winrate": _winrate(o),
        }
        if runa["partidas"] < AMOSTRA_MINIMA:
            runa["amostra_pequena"] = True
        saida.append(runa)
    return saida


def _build(d, completa=True):
    """Build de um lado do confronto. A do adversário vem resumida."""
    if not completa:
        return {
            "itens_por_ordem": _itens_por_ordem(d, 3),
            "botas": _opcoes(d.get("boots"), 2),
            "feiticos": _opcoes(d.get("summoner_spells"), 2),
        }
    return {
        "itens_iniciais": _opcoes(d.get("starter_items"), 3),
        "botas": _opcoes(d.get("boots"), 3),
        "itens_por_ordem": _itens_por_ordem(d, 5),
        "combinacoes_de_3_itens": _combinacoes_de_3(d, 5),
        "feiticos": _opcoes(d.get("summoner_spells"), 3),
        "habilidades": _habilidades_ordem(d),
        "runas": _runas(d),
    }


def _ids_dos_itens(d):
    """Ids de todos os itens citados nas listas usadas acima."""
    ids = set()
    listas = [d.get("starter_items"), d.get("boots")]
    listas += [b.get("items") for b in d.get("single_items") or []]
    listas += [b.get("items") for b in d.get("combination_items") or []]
    for lista in listas:
        for o in lista or []:
            ids.update(str(i) for i in o.get("ids", []))
    return ids


# ---------- descrição oficial dos itens (Data Dragon) ----------
def _texto_limpo(html):
    texto = re.sub(r"<br\s*/?>", " ", html or "")
    texto = re.sub(r"<[^>]+>", " ", texto)
    return re.sub(r"\s+", " ", texto).strip()


def _descricoes_de_itens():
    """Descrição de todos os itens em português; baixa de novo só quando muda o patch."""
    versao = requests.get("https://ddragon.leagueoflegends.com/api/versions.json",
                          timeout=10).json()[0]
    if ARQUIVO_DESCRICOES.exists():
        guardado = json.loads(ARQUIVO_DESCRICOES.read_text(encoding="utf-8"))
        if guardado.get("versao") == versao:
            return guardado["itens"]
    dados = requests.get(
        f"https://ddragon.leagueoflegends.com/cdn/{versao}/data/pt_BR/item.json",
        timeout=10).json()["data"]
    itens = {i: {"nome": item["name"],
                 "preco": item.get("gold", {}).get("total"),
                 "descricao": _texto_limpo(item.get("description"))[:600]}
             for i, item in dados.items()}
    ARQUIVO_DESCRICOES.write_text(json.dumps({"versao": versao, "itens": itens},
                                             ensure_ascii=False), encoding="utf-8")
    return itens


# ---------- consultas ----------
def habilidades(campeao):
    texto = asyncio.run(_chamar("lol_list_champion_details", {
        "champions": [campeao.upper()],
        "lang": "pt_BR",
        "client_app": APP,
        "desired_output_fields": [
            "data.champions[].passive.{description,name}",
            "data.champions[].spells[].{key,name,description,cooldown_burn[]}",
            "data.champions[].{name,enemy_tips[]}",
        ],
    }))
    if isinstance(texto, dict):
        return texto
    # remove as linhas de definição ("class ...") e fica só com o conteúdo
    linhas = [l for l in texto.splitlines() if not l.startswith("class ")]
    return "\n".join(linhas).strip()


def _guia(meu, oponente):
    return asyncio.run(_chamar("lol_get_lane_matchup_guide", {
        "position": "top",
        "my_champion": meu.upper(),
        "opponent_champion": oponente.upper(),
        "lang": "pt_BR",
        "client_app": APP,
    }))


def caminho_natural(meu, oponente):
    bruto = _guia(meu, oponente)
    d = bruto["data"]
    d_adversario = _guia(oponente, meu)["data"]  # o mesmo confronto, do lado dele

    todas = _descricoes_de_itens()
    ids = _ids_dos_itens(d) | _ids_dos_itens(d_adversario)
    descricoes = {todas[i]["nome"]: {"preco": todas[i]["preco"],
                                     "descricao": todas[i]["descricao"]}
                  for i in sorted(ids) if i in todas}

    return {
        "confronto": f"{bruto['my_champion']} vs {bruto['opponent_champion']}",
        "winrate_do_confronto": _winrate_do_confronto(d),
        "vantagem_rota": d.get("lane_advantage_champion"),
        "vantagem_abate_solo": d.get("lane_solo_kill_advantage_champion"),
        "dica": d.get("opponent_champion_tip"),
        "sua_build_no_confronto": _build(d),
        "build_do_adversario_contra_voce": _build(d_adversario, completa=False),
        "descricao_dos_itens": descricoes,
        "suas_habilidades": habilidades(meu),
        "adversario_habilidades_e_dicas": habilidades(oponente),
    }


if __name__ == "__main__":
    r = caminho_natural("Sion", "Garen")
    print("Feitiços do adversário:")
    for o in r["build_do_adversario_contra_voce"]["feiticos"]:
        print(f"  {o['itens']}  {o['partidas']} partidas  winrate {o['winrate']}")
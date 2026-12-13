"""Endereços dos ícones oficiais (Data Dragon) de runas, feitiços, habilidades e itens."""
from functools import lru_cache

import requests

BASE = "https://ddragon.leagueoflegends.com"


@lru_cache(maxsize=1)
def versao():
    return requests.get(f"{BASE}/api/versions.json", timeout=10).json()[0]


def _json(caminho):
    return requests.get(f"{BASE}/cdn/{versao()}/data/pt_BR/{caminho}", timeout=10).json()


def _chave(nome):
    """Compara nomes sem diferenciar maiúsculas e espaços extras."""
    return " ".join(str(nome).lower().split())


# ---------- runas ----------
@lru_cache(maxsize=1)
def _runas():
    """Nome da runa (ou da árvore) -> endereço do ícone."""
    mapa = {}
    for arvore in _json("runesReforged.json"):
        mapa[_chave(arvore["name"])] = f"{BASE}/cdn/img/{arvore['icon']}"
        for linha in arvore["slots"]:
            for runa in linha["runes"]:
                mapa[_chave(runa["name"])] = f"{BASE}/cdn/img/{runa['icon']}"
    return mapa


def icone_runa(nome):
    return _runas().get(_chave(nome))


# ---------- feitiços ----------
@lru_cache(maxsize=1)
def _feiticos():
    dados = _json("summoner.json")["data"]
    return {_chave(f["name"]): f"{BASE}/cdn/{versao()}/img/spell/{f['image']['full']}"
            for f in dados.values()}


def icone_feitico(nome):
    return _feiticos().get(_chave(nome))


# ---------- habilidades do campeão ----------
@lru_cache(maxsize=64)
def habilidades_do_campeao(campeao_id):
    """{"Q": {"nome", "icone"}, "W": ..., "E": ..., "R": ...} pelo id interno (ex.: "Sion")."""
    dados = _json(f"champion/{campeao_id}.json")["data"][campeao_id]
    teclas = ["Q", "W", "E", "R"]
    return {tecla: {"nome": s["name"],
                    "icone": f"{BASE}/cdn/{versao()}/img/spell/{s['image']['full']}"}
            for tecla, s in zip(teclas, dados["spells"])}


# ---------- itens ----------
@lru_cache(maxsize=1)
def _itens():
    """Nome do item -> ícone. Só itens compráveis no Summoner's Rift (mapa 11)."""
    dados = _json("item.json")["data"]
    mapa = {}
    for item_id in sorted(dados, key=int):  # em nomes repetidos, fica o id menor
        item = dados[item_id]
        if not item.get("maps", {}).get("11") or not item.get("gold", {}).get("purchasable"):
            continue
        mapa.setdefault(_chave(item["name"]), f"{BASE}/cdn/{versao()}/img/item/{item_id}.png")
    return mapa


def icone_item(nome):
    return _itens().get(_chave(nome))


if __name__ == "__main__":
    testes = {
        "Runa Aperto dos Mortos-Vivos": icone_runa("Aperto dos Mortos-Vivos"),
        "Runa Reembolso": icone_runa("Reembolso"),
        "Árvore Determinação": icone_runa("Determinação"),
        "Feitiço Flash": icone_feitico("Flash"),
        "Feitiço Teleporte": icone_feitico("Teleporte"),
        "Item Coração de Aço": icone_item("Coração de Aço"),
        "Item Elmo de Doran": icone_item("Elmo de Doran"),
    }
    for rotulo, url in testes.items():
        status = requests.head(url, timeout=10).status_code if url else "NÃO ENCONTRADO"
        print(f"{rotulo:<32} {status}")
    print("\nHabilidades do Sion:")
    for tecla, h in habilidades_do_campeao("Sion").items():
        print(f"  {tecla}: {h['nome']}")
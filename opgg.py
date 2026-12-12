import asyncio
import json

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

URL = "https://mcp-api.op.gg/mcp"


async def _chamar(ferramenta, argumentos):
    async with streamable_http_client(URL) as canais:
        async with ClientSession(canais[0], canais[1]) as sessao:
            await sessao.initialize()
            resultado = await sessao.call_tool(ferramenta, argumentos)
            return json.loads(resultado.content[0].text)


def _mais_escolhido(opcoes):
    if not opcoes:
        return None
    melhor = max(opcoes, key=lambda o: o.get("pick_rate", 0))
    return {"itens": melhor.get("ids_names"), "pick_rate": round(melhor["pick_rate"], 2)}


def caminho_natural(meu, oponente):
    bruto = asyncio.run(_chamar("lol_get_lane_matchup_guide", {
        "position": "top",
        "my_champion": meu.upper(),
        "opponent_champion": oponente.upper(),
        "lang": "pt_BR",
        "client_app": "lol-analyzer/0.1",
    }))
    d = bruto["data"]
    return {
        "confronto": f"{bruto['my_champion']} vs {bruto['opponent_champion']}",
        "vantagem_rota": d.get("lane_advantage_champion"),
        "vantagem_abate_solo": d.get("lane_solo_kill_advantage_champion"),
        "estilo_recomendado": d.get("recommended_play_style"),
        "dica": d.get("opponent_champion_tip"),
        "winrate_por_duracao": {g["game_length"]: round(g["rate"], 3)
                                for g in d.get("game_lengths", [])},
        "item_inicial": _mais_escolhido(d.get("starter_items")),
        "botas": _mais_escolhido(d.get("boots")),
    }


if __name__ == "__main__":
    print(json.dumps(caminho_natural("Sion", "Quinn"), ensure_ascii=False, indent=2))
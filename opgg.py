import asyncio
import json

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

URL = "https://mcp-api.op.gg/mcp"
APP = "lol-analyzer/0.1"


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


def _mais_escolhido(opcoes):
    if not opcoes:
        return None
    melhor = max(opcoes, key=lambda o: o.get("pick_rate", 0))
    return {"itens": melhor.get("ids_names"), "pick_rate": round(melhor["pick_rate"], 2)}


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


def caminho_natural(meu, oponente):
    bruto = asyncio.run(_chamar("lol_get_lane_matchup_guide", {
        "position": "top",
        "my_champion": meu.upper(),
        "opponent_champion": oponente.upper(),
        "lang": "pt_BR",
        "client_app": APP,
    }))
    d = bruto["data"]
    return {
        "confronto": f"{bruto['my_champion']} vs {bruto['opponent_champion']}",
        "vantagem_rota": d.get("lane_advantage_champion"),
        "vantagem_abate_solo": d.get("lane_solo_kill_advantage_champion"),
        "dica": d.get("opponent_champion_tip"),
        "winrate_por_duracao": {g["game_length"]: round(g["rate"], 3)
                                for g in d.get("game_lengths", [])},
        "item_inicial": _mais_escolhido(d.get("starter_items")),
        "botas": _mais_escolhido(d.get("boots")),
        "adversario_habilidades_e_dicas": habilidades(oponente),
    }


if __name__ == "__main__":
    print(json.dumps(caminho_natural("Jax", "Olaf"), ensure_ascii=False, indent=2))
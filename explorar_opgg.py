import asyncio
import json

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

URL = "https://mcp-api.op.gg/mcp"
INTERESSE = ["lol_get_lane_matchup_guide", "lol_get_champion_analysis"]


async def main():
    async with streamable_http_client(URL) as canais:
        leitura, escrita = canais[0], canais[1]
        async with ClientSession(leitura, escrita) as sessao:
            await sessao.initialize()
            resposta = await sessao.list_tools()

            print(f"Ferramentas disponíveis: {len(resposta.tools)}\n")
            for ferramenta in resposta.tools:
                if ferramenta.name in INTERESSE:
                    print("=" * 60)
                    print(ferramenta.name)
                    print(ferramenta.description)
                    print(json.dumps(ferramenta.input_schema, indent=2, ensure_ascii=False))

asyncio.run(main())
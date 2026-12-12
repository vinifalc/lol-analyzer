import asyncio

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

URL = "https://mcp-api.op.gg/mcp"


async def main():
    async with streamable_http_client(URL) as canais:
        leitura, escrita = canais[0], canais[1]
        async with ClientSession(leitura, escrita) as sessao:
            await sessao.initialize()
            resultado = await sessao.call_tool(
                "lol_get_lane_matchup_guide",
                {
                    "position": "top",
                    "my_champion": "SION",
                    "opponent_champion": "QUINN",
                    "lang": "pt_BR",
                    "client_app": "lol-analyzer/0.1",
                },
            )
            for parte in resultado.content:
                print(getattr(parte, "text", parte))


asyncio.run(main())
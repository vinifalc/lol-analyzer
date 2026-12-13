import asyncio

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

URL = "https://mcp-api.op.gg/mcp"


async def main():
    async with streamable_http_client(URL) as canais:
        leitura, escrita = canais[0], canais[1]
        async with ClientSession(leitura, escrita) as sessao:
            await sessao.initialize()
            resposta = await sessao.list_tools()

            print(f"Ferramentas disponíveis: {len(resposta.tools)}\n")
            for ferramenta in resposta.tools:
                if ferramenta.name.startswith("lol_"):
                    print(f"- {ferramenta.name}: {ferramenta.description[:200]}\n")


asyncio.run(main())
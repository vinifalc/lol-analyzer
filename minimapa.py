"""Desenha o minimapa de uma morte: posições dos 10 jogadores, seu trajeto e o ponto da morte."""
from functools import lru_cache

import plotly.graph_objects as go
import requests

# limites do Summoner's Rift nas coordenadas da Riot
MAPA_MIN_X, MAPA_MAX_X = -120, 14870
MAPA_MIN_Y, MAPA_MAX_Y = -120, 14980

COR_ALIADO = "#3B82F6"
COR_INIMIGO = "#FF4B4B"
COR_VOCE = "#FACA2B"
TAMANHO_ICONE = 900  # em unidades do mapa (~22 px num mapa de 420 px)

# nomes da partida que diferem do nome do arquivo de imagem no Data Dragon
CORRECOES_DE_NOME = {"FiddleSticks": "Fiddlesticks"}


@lru_cache(maxsize=1)
def _versao():
    return requests.get("https://ddragon.leagueoflegends.com/api/versions.json",
                        timeout=10).json()[0]


def _url_mapa():
    return f"https://ddragon.leagueoflegends.com/cdn/{_versao()}/img/map/map11.png"


def _url_icone(campeao):
    nome = CORRECOES_DE_NOME.get(campeao, campeao)
    return f"https://ddragon.leagueoflegends.com/cdn/{_versao()}/img/champion/{nome}.png"


def _cor(jogador):
    if jogador["eu"]:
        return COR_VOCE
    return COR_ALIADO if jogador["time"] == "aliado" else COR_INIMIGO


def desenhar_minimapa(mapa, tamanho_px=420):
    fig = go.Figure()

    # fundo: minimapa oficial
    fig.add_layout_image(
        source=_url_mapa(), xref="x", yref="y",
        x=MAPA_MIN_X, y=MAPA_MAX_Y,
        sizex=MAPA_MAX_X - MAPA_MIN_X, sizey=MAPA_MAX_Y - MAPA_MIN_Y,
        xanchor="left", yanchor="top", sizing="stretch", layer="below")

    # seu trajeto nos 2 minutos anteriores, até o ponto da morte
    trajeto = mapa["seu_trajeto"]
    morte = mapa["morte"]
    if trajeto:
        fig.add_trace(go.Scatter(
            x=[t["x"] for t in trajeto] + [morte["x"]],
            y=[t["y"] for t in trajeto] + [morte["y"]],
            mode="lines", line=dict(color=COR_VOCE, width=2, dash="dot"),
            name="Seu trajeto", hoverinfo="skip"))
        ultimo = trajeto[-1]
        fig.add_annotation(
            x=morte["x"], y=morte["y"], ax=ultimo["x"], ay=ultimo["y"],
            xref="x", yref="y", axref="x", ayref="y", text="",
            showarrow=True, arrowhead=2, arrowsize=1.2, arrowwidth=2, arrowcolor=COR_VOCE)

    # anéis coloridos de cada jogador (ficam visíveis em volta dos ícones)
    for jogador in mapa["jogadores"]:
        lado = "você" if jogador["eu"] else jogador["time"]
        fig.add_trace(go.Scatter(
            x=[jogador["x"]], y=[jogador["y"]], mode="markers", showlegend=False,
            marker=dict(size=27, color="rgba(0,0,0,0)",
                        line=dict(width=3, color=_cor(jogador))),
            hovertemplate=f"{jogador['campeao']} ({lado})<extra></extra>"))
        fig.add_layout_image(
            source=_url_icone(jogador["campeao"]), xref="x", yref="y",
            x=jogador["x"], y=jogador["y"], sizex=TAMANHO_ICONE, sizey=TAMANHO_ICONE,
            xanchor="center", yanchor="middle", sizing="contain", layer="above")

    # ponto exato da morte
    fig.add_trace(go.Scatter(
        x=[morte["x"]], y=[morte["y"]], mode="markers", name="Sua morte",
        marker=dict(symbol="x", size=18, color=COR_INIMIGO, line=dict(width=2, color="white")),
        hovertemplate="Ponto da sua morte<extra></extra>"))

    fig.update_layout(
        width=tamanho_px, height=tamanho_px,
        margin=dict(l=0, r=0, t=0, b=0),
        showlegend=False,
        xaxis=dict(range=[MAPA_MIN_X, MAPA_MAX_X], visible=False, fixedrange=True),
        yaxis=dict(range=[MAPA_MIN_Y, MAPA_MAX_Y], visible=False, fixedrange=True,
                   scaleanchor="x"),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


if __name__ == "__main__":
    import json
    import webbrowser
    from pathlib import Path

    with open("partidas_detalhe.json", encoding="utf-8") as f:
        partidas = json.load(f)
    exemplo = next(p for p in partidas if p["campeao"] == "Vayne" and p["oponente"] == "Garen")
    figura = desenhar_minimapa(exemplo["mapas_das_mortes"][0])
    arquivo = Path("minimapa_teste.html")
    figura.write_html(arquivo)
    webbrowser.open(arquivo.resolve().as_uri())
    print("Abri o minimapa de teste no navegador.")
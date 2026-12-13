import base64
import html
import json
import os

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

# Na nuvem, as chaves vêm dos "secrets" do Streamlit; no Mac, do .env
try:
    for chave in ("OPENAI_API_KEY", "OPENAI_MODEL"):
        if chave in st.secrets:
            os.environ[chave] = st.secrets[chave]
except Exception:
    pass

from coach import aconselhar, montar_dados  # noqa: E402 (precisa vir depois das chaves)
from icones import habilidades_do_campeao, icone_feitico, icone_runa  # noqa: E402
from minimapa import desenhar_minimapa  # noqa: E402
from revisao import revisar, ultima_partida_detalhada  # noqa: E402

VERDE = "rgba(33, 195, 84, 0.35)"     # mesmo tom dos quadros de sucesso
VERMELHO = "rgba(255, 75, 75, 0.35)"  # mesmo tom dos quadros de erro
AMARELO = "rgba(250, 202, 43, 0.8)"   # mesmo tom dos avisos
VERDE_FORTE = "rgba(33, 195, 84, 0.75)"
VERMELHO_FORTE = "rgba(255, 75, 75, 0.75)"
COR_ABATE_OPONENTE = "#21C354"
COR_OUTROS_ABATES = "#FFFFFF"
CORES_HABILIDADES = {"Q": "#3B82F6", "W": "#21C354", "E": "#FACA2B", "R": "#FF4B4B"}

st.set_page_config(page_title="Coach de Toplane", page_icon="⚔️")
st.title("Coach de pré-jogo — Toplane")

with open("perfil.json", encoding="utf-8") as f:
    perfil = json.load(f)
with open("historico.json", encoding="utf-8") as f:
    historico = json.load(f)


@st.cache_data(show_spinner=False, ttl=60 * 60 * 24)
def lista_de_campeoes():
    """Id interno da Riot -> nome em português (ex.: "Chogath" -> "Cho'Gath").

    O id é o mesmo que aparece nas suas partidas, então o histórico continua batendo.
    """
    base = "https://ddragon.leagueoflegends.com"
    versao = requests.get(f"{base}/api/versions.json", timeout=10).json()[0]
    dados = requests.get(f"{base}/cdn/{versao}/data/pt_BR/champion.json",
                         timeout=10).json()["data"]
    return {c["id"]: c["name"] for c in dados.values()}


def escolher_campeao(coluna, rotulo, opcoes, padrao, nomes, ajuda):
    indice = opcoes.index(padrao) if padrao in opcoes else 0
    return coluna.selectbox(rotulo, opcoes, index=indice, format_func=nomes.get, help=ajuda)


@st.cache_data(show_spinner=False)
def plano_em_cache(meu, oponente, versao=6):
    # "versao" muda quando o formato do plano muda, para não reaproveitar planos antigos
    dados = montar_dados(meu, oponente)  # uma consulta ao OP.GG serve para os dois
    caminho = dados["caminho_natural"]
    return {
        "plano": aconselhar(meu, oponente, dados),
        "winrate_do_confronto": caminho["winrate_do_confronto"],
        "build_opgg": caminho["sua_build_no_confronto"],
    }


def br(numero, casas=1):
    """46.5 -> '46,5'"""
    return f"{numero:.{casas}f}".replace(".", ",")


def mostrar_winrate(confronto, meu, oponente):
    if not confronto:
        st.caption("O OP.GG não tem partidas suficientes deste confronto para calcular a winrate.")
        return

    minha = confronto["winrate"] * 100
    dele = 100 - minha
    diferenca = minha - 50
    if abs(diferenca) < 1:
        frase = f"Confronto equilibrado: {br(minha)}% de vitória para {meu}."
    elif diferenca > 0:
        frase = f"{meu} é favorito: {br(minha)}% de vitória ({br(diferenca, 1)} p.p. acima de 50%)."
    else:
        frase = (f"{meu} é desfavorecido: {br(minha)}% de vitória "
                 f"({br(abs(diferenca), 1)} p.p. abaixo de 50%).")
    st.markdown(f"**{frase}**")

    fig = go.Figure()
    fig.add_trace(go.Bar(
        y=[""], x=[minha], orientation="h", name=meu, marker_color=VERDE_FORTE,
        text=[f"{meu} {br(minha)}%"], textposition="inside", insidetextanchor="start",
        hovertemplate=f"{meu}: {br(minha)}%<extra></extra>"))
    fig.add_trace(go.Bar(
        y=[""], x=[dele], orientation="h", name=oponente, marker_color=VERMELHO_FORTE,
        text=[f"{br(dele)}% {oponente}"], textposition="inside", insidetextanchor="end",
        hovertemplate=f"{oponente}: {br(dele)}%<extra></extra>"))
    fig.add_vline(x=50, line_dash="dash", line_color="rgba(255, 255, 255, 0.7)",
                  annotation_text="50%", annotation_position="top")
    fig.update_layout(
        barmode="stack", height=120, showlegend=False,
        margin=dict(l=10, r=10, t=25, b=10),
        xaxis=dict(range=[0, 100], visible=False), yaxis=dict(visible=False),
    )
    st.plotly_chart(fig, use_container_width=True, theme="streamlit")
    st.caption(f"Fonte: OP.GG, {confronto['partidas']} partidas de {meu} contra {oponente} no top.")


# ---------- ícones ----------
def _img(url, titulo, tamanho=36, redondo=False):
    """Ícone em HTML; sem ícone, mostra o nome em texto pequeno."""
    titulo = html.escape(str(titulo), quote=True)
    if not url:
        return f"<span style='font-size:12px;margin-right:6px'>{titulo}</span>"
    raio = "50%" if redondo else "6px"
    return (f"<img src='{url}' title='{titulo}' alt='{titulo}' width='{tamanho}' "
            f"height='{tamanho}' style='border-radius:{raio};margin:0 4px 4px 0;"
            f"vertical-align:middle'>")


def _amostra(opcao):
    texto = f"{opcao['partidas']} partidas · {br(opcao['winrate'] * 100)}% de vitória"
    if opcao.get("amostra_pequena"):
        texto += " · ⚠️ pouco testado"
    return texto


def mostrar_runas(runas):
    if not runas:
        st.caption("Sem runas registradas para este confronto.")
        return
    r = runas[0]  # a página mais usada
    principal = [_img(icone_runa(r["arvore_principal"]), r["arvore_principal"], 26, True)]
    principal += [_img(icone_runa(nome), nome, 44 if i == 0 else 32, True)
                  for i, nome in enumerate(r["runas_principais"])]
    secundaria = [_img(icone_runa(r["arvore_secundaria"]), r["arvore_secundaria"], 26, True)]
    secundaria += [_img(icone_runa(nome), nome, 32, True) for nome in r["runas_secundarias"]]
    separador = "<span style='margin:0 10px;opacity:0.4'>│</span>"
    st.markdown("".join(principal) + separador + "".join(secundaria), unsafe_allow_html=True)
    st.caption(f"{r['runas_principais'][0]} + {r['arvore_secundaria']} · {_amostra(r)}")


def mostrar_feiticos(feiticos):
    if not feiticos:
        return
    f = feiticos[0]
    st.markdown("".join(_img(icone_feitico(n), n, 40) for n in f["itens"]),
                unsafe_allow_html=True)
    st.caption(f"{' + '.join(f['itens'])} · {_amostra(f)}")


def mostrar_prioridade(habilidades, info):
    prioridades = habilidades.get("prioridade_de_maximizar") or []
    if not prioridades:
        return
    p = prioridades[0]
    teclas = [t.strip() for t in p["prioridade"].split(">")]
    seta = "<span style='margin:0 6px;opacity:0.6'>›</span>"
    st.markdown(seta.join(_img(info.get(t, {}).get("icone"), f"{t} – {info.get(t, {}).get('nome', t)}", 40)
                          for t in teclas), unsafe_allow_html=True)
    st.caption(f"Maximizar {p['prioridade']} · {_amostra(p)}")


def mostrar_grade_de_habilidades(habilidades, info):
    ordens = habilidades.get("ordem_mais_usada") or []
    if not ordens:
        return
    ordem = ordens[0]["ordem_nivel_1_a_15"]
    celula = ("border:1px solid rgba(163,168,184,0.25);width:24px;height:24px;"
              "padding:0;text-align:center")
    cabecalho = "<th></th>" + "".join(
        f"<th style='{celula};font-weight:400;opacity:0.7'>{n}</th>"
        for n in range(1, len(ordem) + 1))
    linhas = ""
    for tecla in ["Q", "W", "E", "R"]:
        h = info.get(tecla, {})
        rotulo = _img(h.get("icone"), f"{tecla} – {h.get('nome', tecla)}", 24) + f"<b>{tecla}</b>"
        celulas = "".join(
            f"<td style='{celula};background:{CORES_HABILIDADES[tecla]};color:#0E1117;"
            f"font-weight:700'>{tecla}</td>" if t == tecla else f"<td style='{celula}'></td>"
            for t in ordem)
        linhas += (f"<tr><td style='padding:2px 8px 2px 0;white-space:nowrap'>{rotulo}</td>"
                   f"{celulas}</tr>")
    st.markdown(
        f"<div style='overflow-x:auto'><table style='border-collapse:collapse;font-size:12px'>"
        f"<tr>{cabecalho}</tr>{linhas}</table></div>", unsafe_allow_html=True)
    st.caption(f"Ordem mais usada nos níveis 1 a {len(ordem)} · {_amostra(ordens[0])}")


def mostrar_antes_da_partida(build_opgg, campeao_id):
    st.markdown("### Antes da partida")
    try:
        info = habilidades_do_campeao(campeao_id)
    except Exception:
        info = {}
    with st.container(border=True):
        st.markdown("**Runas**")
        mostrar_runas(build_opgg.get("runas"))
        col_a, col_b = st.columns(2)
        with col_a:
            st.markdown("**Feitiços**")
            mostrar_feiticos(build_opgg.get("feiticos"))
        with col_b:
            st.markdown("**Prioridade de habilidades**")
            mostrar_prioridade(build_opgg.get("habilidades", {}), info)
        st.markdown("**Ordem de habilidades**")
        mostrar_grade_de_habilidades(build_opgg.get("habilidades", {}), info)


def mostrar_forca(texto, meu, oponente):
    """Quadro verde se você está mais forte, vermelho se é o adversário, azul se equilibrado."""
    inicio = texto.strip().lower()
    if inicio.startswith(oponente.lower()) or inicio.startswith("o adversário"):
        st.error(f"**Mais forte:** {texto}")
    elif inicio.startswith(meu.lower()) or inicio.startswith(("você", "o jogador")):
        st.success(f"**Mais forte:** {texto}")
    else:
        st.info(f"**Mais forte:** {texto}")


def mostrar_plano(plano, meu, oponente):
    # ---- build ----
    st.markdown("### Build")
    build = plano["build"]
    col_a, col_b = st.columns(2)
    with col_a.container(border=True):
        st.markdown(f"**Itens iniciais:** {build['itens_iniciais']['itens']}")
        st.caption(build["itens_iniciais"]["por_que"])
    with col_b.container(border=True):
        st.markdown(f"**Botas:** {build['botas']['itens']}")
        st.caption(build["botas"]["por_que"])

    st.markdown("**Caminho padrão**")
    for passo in sorted(build["caminho_padrao"], key=lambda p: p["ordem"]):
        with st.container(border=True):
            st.markdown(f"**{passo['ordem']}º item — {passo['item']}**")
            st.caption(passo["por_que"])

    if build["situacoes"]:
        st.markdown("**Situações durante a partida**")
        for s in build["situacoes"]:
            with st.container(border=True):
                st.markdown(f"**Se** {s['se']}  \n→ **Então** {s['entao']}")
                st.caption(s["por_que"])

    # ---- itens do adversário ----
    if plano["itens_do_adversario"]:
        st.markdown(f"### Itens de {oponente} contra você")
        for item in plano["itens_do_adversario"]:
            with st.container(border=True):
                st.markdown(f"**{item['item']}** — {item['o_que_muda']}")
                st.markdown(f"*Como responder:* {item['como_responder']}")

    # ---- fases do jogo ----
    st.markdown("### Fases do jogo")
    fases = plano["fases"]
    for aba, fase in zip(st.tabs([f["fase"] for f in fases]), fases):
        with aba:
            st.markdown(f"**Objetivo:** {fase['objetivo']}")
            mostrar_forca(fase["quem_esta_mais_forte"], meu, oponente)
            for acao in fase["fazer"]:
                st.markdown(f"✅ {acao}")
            for acao in fase["evitar"]:
                st.markdown(f"⛔ {acao}")

    # ---- você neste confronto ----
    st.markdown("### Você neste confronto")
    st.info(plano["historico"])

    st.markdown("**Sua última partida neste confronto**")
    if plano["ultima_partida"].startswith("Sem partida anterior"):
        st.caption(plano["ultima_partida"])
    else:
        st.success(plano["ultima_partida"])

    if plano["alertas_pessoais"]:
        st.markdown("**Alertas pessoais**")
        for alerta in plano["alertas_pessoais"]:
            st.warning(alerta)

    with st.expander("Fontes usadas"):
        for fonte in plano["fontes"]:
            st.markdown(f"- {fonte}")


@st.cache_data(show_spinner=False)
def revisao_em_cache(meu, oponente, versao=4):
    return revisar(meu, oponente)


def mm_ss(minuto):
    """5.4 -> '5:24'"""
    return f"{int(minuto)}:{round((minuto % 1) * 60):02d}"


def imagem_espada(cor):
    """Espada única (lâmina, guarda, cabo e pomo) em SVG, pronta para o Plotly."""
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
  <g fill="{cor}" stroke="#0E1117" stroke-width="0.9" stroke-linejoin="round">
    <polygon points="12,0.8 14.8,4 14.8,15 9.2,15 9.2,4"/>
    <rect x="5.5" y="15" width="13" height="2.8" rx="0.8"/>
    <rect x="10.6" y="17.8" width="2.8" height="3.6"/>
    <circle cx="12" cy="22.2" r="1.6"/>
  </g>
</svg>"""
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def _espadas(fig, abates, x, y, nome, cor, tamanho_x, tamanho_y):
    """Desenha uma espada na linha de ouro em cada abate e cria a entrada da legenda."""
    # entrada da legenda (o Plotly só aceita símbolos próprios ali: um traço na cor certa)
    fig.add_trace(go.Scatter(
        x=[None], y=[None], mode="markers", name=nome,
        marker=dict(symbol="line-ns", size=14, line=dict(width=4, color=cor))))
    if not abates:
        return
    ax = [a["min"] for a in abates]
    ay = np.interp(ax, x, y)
    fonte = imagem_espada(cor)
    for xi, yi in zip(ax, ay):
        fig.add_layout_image(
            source=fonte, xref="x", yref="y", x=xi, y=yi,
            sizex=tamanho_x, sizey=tamanho_y, sizing="contain",
            xanchor="center", yanchor="middle", layer="above")
    # pontos invisíveis por cima das espadas, só para o texto ao passar o mouse
    fig.add_trace(go.Scatter(
        x=ax, y=ay, mode="markers", showlegend=False,
        marker=dict(size=20, opacity=0),
        customdata=[f"Abate aos {mm_ss(a['min'])} em {a['vitima']}" for a in abates],
        hovertemplate="%{customdata}<extra></extra>"))


def grafico_ouro(partida):
    curva = pd.DataFrame(partida["curva_minuto_a_minuto"])
    x, y = curva["min"], curva["dif_ouro"]
    adversario = partida["oponente"]

    # eixos fixos, para as espadas terem sempre o mesmo tamanho na tela
    folga = max(300, (y.max() - y.min()) * 0.12)
    faixa_y = [min(y.min(), 0) - folga, max(y.max(), 0) + folga]
    faixa_x = [x.min(), x.max()]
    tamanho_x = (faixa_x[1] - faixa_x[0]) * 0.035   # ~3,5% da largura
    tamanho_y = (faixa_y[1] - faixa_y[0]) * 0.10    # ~10% da altura

    fig = go.Figure()
    # áreas: verde quando você está à frente, vermelho quando é o adversário
    fig.add_trace(go.Scatter(x=x, y=y.clip(lower=0), fill="tozeroy", mode="none",
                             fillcolor=VERDE, name="Você à frente", hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=x, y=y.clip(upper=0), fill="tozeroy", mode="none",
                             fillcolor=VERMELHO, name=f"{adversario} à frente",
                             hoverinfo="skip"))
    # linha da diferença
    fig.add_trace(go.Scatter(
        x=x, y=y, mode="lines", name="Diferença de ouro",
        line=dict(width=2, color="#A3A8B8"),
        hovertemplate="Minuto %{x}<br>%{y:+,} de ouro<extra></extra>"))

    # seus abates (sem assistências): verde no oponente do top, branco nos demais
    abates = [a for a in partida["abates_e_assistencias"] if a["tipo"] == "abate"]
    _espadas(fig, [a for a in abates if a["vitima"] == adversario], x, y,
             f"Abates em {adversario}", COR_ABATE_OPONENTE, tamanho_x, tamanho_y)
    _espadas(fig, [a for a in abates if a["vitima"] != adversario], x, y,
             "Outros abates", COR_OUTROS_ABATES, tamanho_x, tamanho_y)

    # suas mortes
    mortes = partida["mortes"]
    if mortes:
        mx = [m["min"] for m in mortes]
        fig.add_trace(go.Scatter(
            x=mx, y=np.interp(mx, x, y), mode="markers", name="Suas mortes",
            marker=dict(symbol="x", size=11, color="#FF4B4B", line=dict(width=1)),
            text=[f"Morte aos {mm_ss(m['min'])} para {m['matador']}" for m in mortes],
            hovertemplate="%{text}<extra></extra>"))

    # itens completos do adversário
    for item in partida["itens_completos"]["do_oponente"]:
        fig.add_vline(x=item["min"], line_dash="dot", line_color=AMARELO,
                      annotation_text=item["item"], annotation_position="top left",
                      annotation_font_size=10, annotation_font_color=AMARELO)

    fig.add_hline(y=0, line_color="rgba(163, 168, 184, 0.4)")
    fig.update_layout(
        height=380,
        margin=dict(l=10, r=10, t=30, b=10),
        legend=dict(orientation="h", y=-0.2),
        xaxis=dict(title="Minuto", range=faixa_x),
        yaxis=dict(title="Diferença de ouro", range=faixa_y),
        hovermode="closest",
    )
    st.plotly_chart(fig, use_container_width=True, theme="streamlit")
    st.caption(f"Acima de zero, você tinha mais ouro que {adversario}; abaixo, ele tinha mais. "
               "Linhas amarelas: itens completos do adversário.")


def mapa_do_erro(partida, erro):
    """Mapa da morte ligada ao erro, ou None se o erro não é sobre uma morte."""
    minuto = erro.get("minuto_da_morte")
    if minuto is None:
        return None
    for mapa in partida.get("mapas_das_mortes", []):
        if abs(mapa["min"] - minuto) < 0.05:
            return mapa
    return None


def mostrar_minimapa(mapa):
    try:
        figura = desenhar_minimapa(mapa)
    except Exception:
        st.caption("Não consegui carregar o minimapa desta morte.")
        return
    st.plotly_chart(figura, use_container_width=False, theme=None,
                    config={"displayModeBar": False})
    m = mapa["posicoes_do_minuto"]
    st.caption(f"Anéis: amarelo = você, azul = aliados, vermelho = inimigos. "
               f"Posições no início do minuto ({m}:00); o ✕ é o ponto exato da morte aos "
               f"{mm_ss(mapa['min'])}. O que cada um fez entre esses dois momentos não é "
               "registrado pela Riot.")


# ---------- Escolha do confronto ----------
col1, col2 = st.columns(2)
try:
    nomes = lista_de_campeoes()
except Exception:
    nomes = None

if nomes:
    todos = sorted(nomes, key=nomes.get)
    # os campeões que você mais joga aparecem primeiro na sua lista
    jogados = sorted((c for c in historico["por_campeao"] if c in nomes),
                     key=lambda c: -historico["por_campeao"][c]["partidas"])
    seus = jogados + [c for c in todos if c not in jogados]
    meu = escolher_campeao(col1, "Seu campeão", seus, "Sion", nomes,
                           "Digite para filtrar. Os que você mais joga vêm primeiro.")
    oponente = escolher_campeao(col2, "Adversário", todos, "Garen", nomes,
                                "Digite para filtrar.")
else:
    # sem internet para buscar a lista: volta para a digitação
    st.caption("Não consegui carregar a lista de campeões; digite o nome.")
    meu = col1.text_input("Seu campeão", "Sion").strip()
    oponente = col2.text_input("Adversário", "Garen").strip()
    nomes = {}

nome_do_meu = nomes.get(meu, meu)
nome_do_oponente = nomes.get(oponente, oponente)

aba_plano, aba_revisao = st.tabs(["Plano de pré-jogo", "Revisão da última partida"])

# ---------- Plano de pré-jogo ----------
with aba_plano:
    if st.button("Gerar plano", type="primary"):
        with st.spinner("Consultando o OP.GG e montando o plano (pode levar até 1 minuto)..."):
            try:
                resultado = plano_em_cache(meu, oponente)
            except Exception as erro:
                st.error(f"Não consegui gerar o plano: {erro}")
                st.stop()
        plano = resultado["plano"]

        st.subheader(plano["resumo"])
        mostrar_winrate(resultado["winrate_do_confronto"], nome_do_meu, nome_do_oponente)
        mostrar_antes_da_partida(resultado["build_opgg"], meu)
        mostrar_plano(plano, nome_do_meu, nome_do_oponente)

# ---------- Revisão da última partida ----------
with aba_revisao:
    st.caption("Leia com calma antes de entrar na fila: o que deu errado na última vez "
               "contra este adversário e como evitar.")
    if st.button("Revisar última partida"):
        partida = ultima_partida_detalhada(meu, oponente)
        if partida is None:
            st.info(f"Você ainda não tem partida registrada contra {nome_do_oponente}.")
            st.stop()

        with st.spinner("Analisando a linha do tempo da partida..."):
            try:
                rev = revisao_em_cache(meu, oponente)
            except Exception as erro:
                st.error(f"Não consegui revisar a partida: {erro}")
                st.stop()

        resultado = "Vitória" if partida["vitoria"] else "Derrota"
        st.caption(f"{partida['campeao']} vs {partida['oponente']} · {resultado} · "
                   f"{partida['placar_final']} · {partida['duracao_min']} min")

        st.subheader("Resumo")
        st.write(rev["resumo"])

        st.markdown("**Diferença de ouro na partida**")
        grafico_ouro(partida)

        st.markdown("**Momento decisivo**")
        st.error(rev["momento_decisivo"])

        st.markdown("**Erros, do mais para o menos decisivo**")
        for erro in rev["erros"]:
            with st.container(border=True):
                st.markdown(f"**⏱ {erro['minuto']}** — {erro['o_que_aconteceu']}")
                st.markdown(f"*Por que importou:* {erro['por_que_importou']}")
                st.markdown(f"*Como evitar:* {erro['como_evitar']}")
                mapa = mapa_do_erro(partida, erro)
                if mapa:
                    mostrar_minimapa(mapa)

        if rev["acertos"]:
            st.markdown("**O que funcionou**")
            for acerto in rev["acertos"]:
                st.success(acerto)

        st.markdown("**Prioridade para a próxima partida**")
        st.warning(rev["prioridade_proxima_partida"])
        st.caption(f"Limites desta análise: {rev['limites_da_analise']}")

# ---------- Perfil ----------
st.divider()
st.header("Seu perfil")
st.caption(f"Baseado em {perfil['partidas_top']} partidas ranqueadas no top.")
colunas = st.columns(len(perfil["tendencias"]))
for coluna, t in zip(colunas, perfil["tendencias"]):
    coluna.metric(t["metrica"], t["sua_media"], f"ref.: {t['referencia']}",
                  delta_color="off")


# ---------- Histórico ----------
def tabela(dados, minimo):
    df = pd.DataFrame(dados).T
    df = df[df["partidas"] >= minimo].copy()
    df["winrate (%)"] = (df["vitorias"] / df["partidas"] * 100).round(1)
    return df


st.header("Seus campeões")
st.dataframe(tabela(historico["por_campeao"], 3).sort_values("partidas", ascending=False))

st.header("Piores confrontos")
st.caption("Adversários enfrentados pelo menos 3 vezes.")
st.dataframe(tabela(historico["por_adversario"], 3).sort_values("winrate (%)").head(8))
import json
import os

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# Na nuvem, as chaves vêm dos "secrets" do Streamlit; no Mac, do .env
try:
    for chave in ("OPENAI_API_KEY", "OPENAI_MODEL"):
        if chave in st.secrets:
            os.environ[chave] = st.secrets[chave]
except Exception:
    pass

from coach import aconselhar  # noqa: E402 (precisa vir depois das chaves)
from revisao import revisar, ultima_partida_detalhada  # noqa: E402

VERDE = "rgba(33, 195, 84, 0.35)"     # mesmo tom dos quadros de sucesso
VERMELHO = "rgba(255, 75, 75, 0.35)"  # mesmo tom dos quadros de erro
AMARELO = "rgba(250, 202, 43, 0.8)"   # mesmo tom dos avisos

st.set_page_config(page_title="Coach de Toplane", page_icon="⚔️")
st.title("Coach de pré-jogo — Toplane")

with open("perfil.json", encoding="utf-8") as f:
    perfil = json.load(f)
with open("historico.json", encoding="utf-8") as f:
    historico = json.load(f)


@st.cache_data(show_spinner=False)
def plano_em_cache(meu, oponente, versao=2):
    # "versao" muda quando o formato do plano muda, para não reaproveitar planos antigos
    return aconselhar(meu, oponente)


@st.cache_data(show_spinner=False)
def revisao_em_cache(meu, oponente, versao=3):
    return revisar(meu, oponente)


def mm_ss(minuto):
    """5.4 -> '5:24'"""
    return f"{int(minuto)}:{round((minuto % 1) * 60):02d}"


def grafico_ouro(partida):
    curva = pd.DataFrame(partida["curva_minuto_a_minuto"])
    x, y = curva["min"], curva["dif_ouro"]
    adversario = partida["oponente"]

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
        height=360,
        margin=dict(l=10, r=10, t=30, b=10),
        legend=dict(orientation="h", y=-0.2),
        xaxis_title="Minuto",
        yaxis_title="Diferença de ouro",
        hovermode="closest",
    )
    st.plotly_chart(fig, use_container_width=True, theme="streamlit")
    st.caption(f"Acima de zero, você tinha mais ouro que {adversario}; abaixo, ele tinha mais. "
               "Linhas amarelas: itens completos do adversário.")


# ---------- Escolha do confronto ----------
col1, col2 = st.columns(2)
meu = col1.text_input("Seu campeão", "Sion").strip()
oponente = col2.text_input("Adversário", "Garen").strip()

aba_plano, aba_revisao = st.tabs(["Plano de pré-jogo", "Revisão da última partida"])

# ---------- Plano de pré-jogo ----------
with aba_plano:
    if st.button("Gerar plano", type="primary"):
        with st.spinner("Consultando o OP.GG e montando o plano..."):
            try:
                plano = plano_em_cache(meu, oponente)
            except Exception as erro:
                st.error(f"Não consegui gerar o plano: {erro}")
                st.stop()

        st.subheader(plano["resumo"])
        st.markdown(f"**Início da partida:** {plano['inicio_da_partida']}")

        st.markdown("**Fase de rotas**")
        for item in plano["fase_de_rotas"]:
            st.markdown(f"- {item}")

        st.markdown(f"**Plano de jogo:** {plano['plano_de_jogo']}")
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

# ---------- Revisão da última partida ----------
with aba_revisao:
    st.caption("Leia com calma antes de entrar na fila: o que deu errado na última vez "
               "contra este adversário e como evitar.")
    if st.button("Revisar última partida"):
        partida = ultima_partida_detalhada(meu, oponente)
        if partida is None:
            st.info(f"Você ainda não tem partida registrada contra {oponente}.")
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
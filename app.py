import json
import os

import pandas as pd
import streamlit as st

# Na nuvem, as chaves vêm dos "secrets" do Streamlit; no Mac, do .env
try:
    for chave in ("OPENAI_API_KEY", "OPENAI_MODEL"):
        if chave in st.secrets:
            os.environ[chave] = st.secrets[chave]
except Exception:
    pass

from coach import aconselhar  # noqa: E402 (precisa vir depois das chaves)
from revisao import revisar  # noqa: E402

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
def revisao_em_cache(meu, oponente, versao=2):
    return revisar(meu, oponente)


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
        with st.spinner("Analisando a linha do tempo da partida..."):
            try:
                rev = revisao_em_cache(meu, oponente)
            except Exception as erro:
                st.error(f"Não consegui revisar a partida: {erro}")
                st.stop()

        if rev is None:
            st.info(f"Você ainda não tem partida registrada contra {oponente}.")
        else:
            st.subheader("Resumo")
            st.write(rev["resumo"])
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
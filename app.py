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

st.set_page_config(page_title="Coach de Toplane", page_icon="⚔️")
st.title("Coach de pré-jogo — Toplane")

with open("perfil.json", encoding="utf-8") as f:
    perfil = json.load(f)
with open("historico.json", encoding="utf-8") as f:
    historico = json.load(f)


@st.cache_data(show_spinner=False)
def plano_em_cache(meu, oponente):
    return aconselhar(meu, oponente)


# ---------- Coach ----------
st.header("Plano para a próxima partida")
col1, col2 = st.columns(2)
meu = col1.text_input("Seu campeão", "Sion")
oponente = col2.text_input("Adversário", "Garen")

if st.button("Gerar plano", type="primary"):
    with st.spinner("Consultando o OP.GG e montando o plano..."):
        try:
            plano = plano_em_cache(meu.strip(), oponente.strip())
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
    if plano["alertas_pessoais"]:
        st.markdown("**Alertas pessoais**")
        for alerta in plano["alertas_pessoais"]:
            st.warning(alerta)
    with st.expander("Fontes usadas"):
        for fonte in plano["fontes"]:
            st.markdown(f"- {fonte}")

# ---------- Perfil ----------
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
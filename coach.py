import json
import os

from dotenv import load_dotenv
from openai import OpenAI

from opgg import caminho_natural

load_dotenv()
cliente = OpenAI()  # lê a OPENAI_API_KEY do .env
MODELO = os.getenv("OPENAI_MODEL")
if not MODELO:
    raise SystemExit("Defina OPENAI_MODEL no .env")

INSTRUCOES = """Você é um coach de League of Legends para a rota do topo.
Recebe dois blocos de dados: o caminho natural do confronto (do OP.GG) e o perfil do jogador.
No perfil, cada tendência traz a média do jogador ("sua_media") e um valor de referência ("referencia").
Regras:
- Use SOMENTE os dados recebidos. Não invente números, itens nem mecânicas.
- Escreva em português do Brasil, direto, para ser lido em 30 segundos antes da partida.
- Não repita a mesma orientação em seções diferentes.
- Se "winrate_por_duracao" mostrar que o campeão do jogador vence mais em partidas longas, diga isso no plano de jogo; se mostrar o contrário, também.
- Escolha até 3 tendências do perfil para os alertas: primeiro as que mais se relacionam com este confronto, depois as mais distantes da referência.
- Cada alerta deve citar a média do jogador, a referência e uma ação concreta para este confronto.
- Responda em JSON com as chaves:
  "resumo" (1 frase com o plano geral),
  "inicio_da_partida" (itens iniciais e botas recomendados, se houver nos dados),
  "fase_de_rotas" (lista de até 3 orientações para os primeiros 10 minutos),
  "plano_de_jogo" (1 ou 2 frases sobre como a partida tende a evoluir),
  "alertas_pessoais" (lista de até 3 itens no formato "tendência (sua média x referência) → ação"),
  "fontes" (lista dizendo de qual bloco veio cada informação)."""

def aconselhar(meu, oponente):
    confronto = caminho_natural(meu, oponente)
    with open("perfil.json", encoding="utf-8") as f:
        perfil = json.load(f)

    resposta = cliente.chat.completions.create(
        model=MODELO,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": INSTRUCOES},
            {"role": "user", "content": json.dumps(
                {"caminho_natural": confronto, "perfil_do_jogador": perfil},
                ensure_ascii=False)},
        ],
    )
    return json.loads(resposta.choices[0].message.content)


if __name__ == "__main__":
    plano = aconselhar("Sion", "Quinn")
    print(json.dumps(plano, ensure_ascii=False, indent=2))
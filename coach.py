import json
import os
from datetime import date

from dotenv import load_dotenv
from openai import OpenAI

from opgg import caminho_natural

load_dotenv()
cliente = OpenAI()
MODELO = os.getenv("OPENAI_MODEL")
if not MODELO:
    raise SystemExit("Defina OPENAI_MODEL no .env")

INSTRUCOES = """Você é um coach de League of Legends para a rota do topo. O texto será lido em 30 segundos, antes da partida.

Você recebe quatro blocos:
- caminho_natural: vantagens do confronto, dica do OP.GG, vitória por duração da partida, itens e as habilidades e dicas oficiais contra o adversário.
- perfil_do_jogador: tendências do jogador, cada uma com a média dele ("sua_media") e uma referência.
- historico_pessoal: vitórias e derrotas do jogador com este campeão e contra este adversário.
- ultima_partida_no_confronto: a partida mais recente do jogador contra este adversário (com o mesmo campeão, se houver), com "ha_quanto_tempo" e "antiga", ou "nenhuma".

REGRAS DE CONTEÚDO
1. Use SOMENTE os dados recebidos. Não invente números, itens nem mecânicas.
2. Quem tem a vantagem decide o tom: se for o campeão do jogador, ensine como aproveitá-la; se for o adversário, como sobreviver e limitar o prejuízo; se estiver equilibrado, onde está a janela de troca.
3. Toda orientação precisa citar algo específico deste confronto (uma habilidade, uma vantagem, uma dica). É proibido dar dica que serviria para qualquer confronto.
4. Ao reescrever a dica do OP.GG, preserve a mecânica. Se as habilidades do adversário mostrarem uma exceção (imunidade a controle, escudo, cura, invulnerabilidade), diga quando a dica NÃO funciona.
5. "alertas_pessoais": SOMENTE tendências do perfil, até 3, cada uma no formato "tendência (sua média x referência) → ação neste confronto". Se uma tendência não tiver relação com este confronto, omita-a.
6. Vitória por duração: interprete em UMA frase (o campeão cresce ou cai em partidas longas, e o que fazer). Cite no máximo um número.
7. Histórico pessoal: cite o resultado com o campeão e contra o adversário. Se houver menos de 10 partidas, diga que a amostra é pequena. Se o confronto favorece o jogador mas o histórico é ruim, aponte que o problema está na execução.
8. "ultima_partida": UMA frase no formato "Na última vez, [ha_quanto_tempo], [com qual campeão, se diferente], [resultado e no máximo 2 números] → [ação neste confronto]". Trate como um caso, nunca como tendência. Se "antiga" for verdadeiro, avise que o jogo pode ter mudado. Se não houver partida, escreva "Sem partida anterior contra este adversário."

REGRAS DE LINGUAGEM
9. Português do Brasil. Habilidades pela tecla e pelo nome em português (ex.: "R (Ragnarok)"); feitiços em português (ex.: Incendiar, Flash).
10. Traduza rótulos internos (EVEN = equilibrado). Nunca escreva "dados", "taxa", "bloco", "dica do OP.GG" nem nomes de campos para o jogador, exceto na chave "fontes".
11. Não repita a mesma orientação em seções diferentes. Frases curtas."""

ESQUEMA = {
    "name": "plano_pre_jogo",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "required": ["resumo", "inicio_da_partida", "fase_de_rotas", "plano_de_jogo",
                     "historico", "ultima_partida", "alertas_pessoais", "fontes"],
        "properties": {
            "resumo": {"type": "string"},
            "inicio_da_partida": {"type": "string"},
            "fase_de_rotas": {"type": "array", "items": {"type": "string"}},
            "plano_de_jogo": {"type": "string"},
            "historico": {"type": "string"},
            "ultima_partida": {"type": "string"},
            "alertas_pessoais": {"type": "array", "items": {"type": "string"}},
            "fontes": {"type": "array", "items": {"type": "string"}},
        },
    },
}


def _historico(meu, oponente):
    with open("historico.json", encoding="utf-8") as f:
        h = json.load(f)
    resultado = {}
    for rotulo, chave, nome in (("com_o_campeao", "por_campeao", meu),
                                ("contra_o_adversario", "por_adversario", oponente)):
        registro = h[chave].get(nome)
        if registro:
            registro = dict(registro, amostra_pequena=registro["partidas"] < 10)
        resultado[rotulo] = registro or "sem partidas registradas"
    return resultado


def _tempo_desde(data_iso):
    dias = (date.today() - date.fromisoformat(data_iso)).days
    if dias < 31:
        texto = f"há {dias} dias"
    elif dias < 365:
        texto = f"há {dias // 30} meses"
    else:
        anos, meses = divmod(dias // 30, 12)
        texto = f"há {anos} ano(s)" + (f" e {meses} mes(es)" if meses else "")
    return texto, dias > 180  # mais de 6 meses = antiga


def _ultima_partida(meu, oponente):
    """Última partida contra o adversário; prefere a que foi com o mesmo campeão."""
    with open("partidas.json", encoding="utf-8") as f:
        partidas = json.load(f)  # já está da mais recente para a mais antiga
    contra = [p for p in partidas if p["oponente"] == oponente]
    mesmo_campeao = [p for p in contra if p["campeao"] == meu]
    escolhida = (mesmo_campeao or contra or [None])[0]
    if escolhida is None:
        return "nenhuma"
    texto, antiga = _tempo_desde(escolhida["data"])
    registro = {k: v for k, v in escolhida.items() if k != "data"}
    return dict(registro, ha_quanto_tempo=texto, antiga=antiga,
                mesmo_campeao=escolhida["campeao"] == meu)


def montar_dados(meu, oponente):
    with open("perfil.json", encoding="utf-8") as f:
        perfil = json.load(f)
    return {
        "caminho_natural": caminho_natural(meu, oponente),
        "perfil_do_jogador": perfil,
        "historico_pessoal": _historico(meu, oponente),
        "ultima_partida_no_confronto": _ultima_partida(meu, oponente),
    }


def aconselhar(meu, oponente, dados=None):
    dados = dados or montar_dados(meu, oponente)
    resposta = cliente.chat.completions.create(
        model=MODELO,
        response_format={"type": "json_schema", "json_schema": ESQUEMA},
        messages=[
            {"role": "system", "content": INSTRUCOES},
            {"role": "user", "content": json.dumps(dados, ensure_ascii=False)},
        ],
    )
    return json.loads(resposta.choices[0].message.content)


if __name__ == "__main__":
    plano = aconselhar("Jax", "Olaf")
    print(json.dumps(plano, ensure_ascii=False, indent=2))
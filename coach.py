import json
import os

from dotenv import load_dotenv
from openai import OpenAI

from opgg import caminho_natural

load_dotenv()
cliente = OpenAI()
MODELO = os.getenv("OPENAI_MODEL")
if not MODELO:
    raise SystemExit("Defina OPENAI_MODEL no .env")

INSTRUCOES = """Você é um coach de League of Legends para a rota do topo. O texto será lido em 30 segundos, antes da partida.

Você recebe três blocos:
- caminho_natural: vantagens do confronto, dica do OP.GG, vitória por duração da partida, itens e as habilidades e dicas oficiais contra o adversário.
- perfil_do_jogador: tendências do jogador, cada uma com a média dele ("sua_media") e uma referência.
- historico_pessoal: vitórias e derrotas do jogador com este campeão e contra este adversário.

REGRAS DE CONTEÚDO
1. Use SOMENTE os dados recebidos. Não invente números, itens nem mecânicas.
2. Quem tem a vantagem decide o tom: se for o campeão do jogador, ensine como aproveitá-la; se for o adversário, como sobreviver e limitar o prejuízo; se estiver equilibrado, onde está a janela de troca.
3. Toda orientação precisa citar algo específico deste confronto (uma habilidade, uma vantagem, uma dica). É proibido dar dica que serviria para qualquer confronto.
4. Ao reescrever a dica do OP.GG, preserve a mecânica. Se as habilidades do adversário mostrarem uma exceção (imunidade a controle, escudo, cura, invulnerabilidade), diga quando a dica NÃO funciona.
5. Alertas pessoais: até 3, cada um no formato "tendência (sua média x referência) → ação neste confronto". Se uma tendência não tiver relação com este confronto, omita-a.
6. Vitória por duração: interprete em UMA frase (o campeão cresce ou cai em partidas longas, e o que fazer). Cite no máximo um número.
7. Histórico pessoal: cite o resultado com o campeão e contra o adversário. Se houver menos de 10 partidas, diga que a amostra é pequena. Se o confronto favorece o jogador mas o histórico é ruim, aponte que o problema está na execução.

REGRAS DE LINGUAGEM
8. Português do Brasil. Habilidades pela tecla e pelo nome em português (ex.: "R (Ragnarok)"); feitiços em português (ex.: Incendiar, Flash).
9. Traduza rótulos internos (EVEN = equilibrado). Nunca escreva "dados", "taxa", "bloco", "dica do OP.GG" nem nomes de campos para o jogador, exceto na chave "fontes".
10. Não repita a mesma orientação em seções diferentes. Frases curtas."""

ESQUEMA = {
    "name": "plano_pre_jogo",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "required": ["resumo", "inicio_da_partida", "fase_de_rotas", "plano_de_jogo",
                     "historico", "alertas_pessoais", "fontes"],
        "properties": {
            "resumo": {"type": "string"},
            "inicio_da_partida": {"type": "string"},
            "fase_de_rotas": {"type": "array", "items": {"type": "string"}},
            "plano_de_jogo": {"type": "string"},
            "historico": {"type": "string"},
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


def aconselhar(meu, oponente):
    with open("perfil.json", encoding="utf-8") as f:
        perfil = json.load(f)
    dados = {
        "caminho_natural": caminho_natural(meu, oponente),
        "perfil_do_jogador": perfil,
        "historico_pessoal": _historico(meu, oponente),
    }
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
    plano = aconselhar("Quinn", "Garen")
    print(json.dumps(plano, ensure_ascii=False, indent=2))
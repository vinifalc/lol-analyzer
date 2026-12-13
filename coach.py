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

FASES = ["Níveis 1 a 3", "Até o nível 6", "Rota até os 14 min",
         "Meio de jogo (14 a 25 min)", "Fim de jogo (25 min ou mais)"]

INSTRUCOES = f"""Você é um coach de League of Legends para a rota do topo. O jogador vai ler este guia antes da partida para saber exatamente o que fazer em cada momento e o que comprar.

Você recebe quatro blocos:
- caminho_natural: winrate do confronto; vantagens de rota e de abate solo; dica do confronto; a build do jogador neste confronto (itens iniciais, botas, 1º/2º/3º item, combinações de 3 itens, feitiços, ordem de habilidades e runas, cada opção com partidas e winrate); a build que o adversário costuma fazer contra este campeão; a descrição oficial de cada item citado; as habilidades dos dois campeões.
- perfil_do_jogador: tendências do jogador, cada uma com a média dele ("sua_media") e uma referência.
- historico_pessoal: vitórias e derrotas do jogador com este campeão e contra este adversário.
- ultima_partida_no_confronto: a partida mais recente do jogador contra este adversário, com "ha_quanto_tempo" e "antiga", ou "nenhuma".

REGRAS GERAIS
1. Use SOMENTE os dados recebidos. Não invente números, itens, runas nem mecânicas.
2. A winrate do confronto decide o tom: acima de 51% → como aproveitar a vantagem; abaixo de 49% → como sobreviver e chegar ao momento em que o campeão do jogador fica forte; entre os dois → onde está a janela de troca.
3. Toda orientação precisa citar algo específico deste confronto: uma habilidade (tecla e nome), um item do adversário, o nível 6 de um dos dois ou uma vantagem. É proibido dar dica que serviria para qualquer confronto.
4. Preserve as mecânicas das habilidades. Se uma habilidade do adversário anula a dica (imunidade a controle, escudo, cura, invulnerabilidade), diga quando ela NÃO funciona.

BUILD
5. Cite SOMENTE itens que aparecem na build do jogador, na build do adversário ou em descricao_dos_itens.
6. Caminho padrão: para o 1º, 2º e 3º item, escolha a opção com pelo menos 30 partidas e a melhor winrate entre elas. Se a mais comprada tiver winrate pior que uma alternativa com amostra suficiente, recomende a alternativa e diga isso.
7. Opção com "amostra_pequena" nunca é a escolha principal. Pode aparecer como "pouco testado" numa situação, se fizer sentido.
8. Cada "por_que" de item precisa ligar um efeito da descrição oficial do item a algo do adversário (tipo de dano, cura, habilidade, item dele). Sem descrição que justifique, não recomende.
9. "situacoes": de 3 a 5 regras "se → então", cada uma com uma condição que o jogador consegue ver na partida (estar à frente ou atrás, o adversário fechar um item específico da build dele, o adversário vencer as trocas). Use os itens da build do adversário para as condições.
10. "itens_do_adversario": os 2 ou 3 itens mais comprados por ele neste confronto, o que cada um muda na rota (pela descrição oficial) e como responder.
11. Runas e ordem de habilidades: recomende a mais usada. Se a amostra for pequena, avise que é pouco testado.

FASES DO JOGO
12. "fases" tem exatamente 5 itens, nesta ordem: {", ".join(FASES)}.
13. Em cada fase: "objetivo" (1 frase), "fazer" (até 3 ações), "evitar" (até 2) e "quem_esta_mais_forte" (o jogador, o adversário ou equilibrado, com o motivo: nível 6, item fechado, habilidade).
14. As fases precisam ser coerentes com a build: se o adversário costuma fechar um item que muda a rota, a fase em que isso acontece precisa citar esse item.

PERFIL, HISTÓRICO E ÚLTIMA PARTIDA
15. "alertas_pessoais": SOMENTE tendências do perfil, até 3, cada uma no formato "tendência (sua média x referência) → ação neste confronto". Se uma tendência não tiver relação com este confronto, omita-a.
16. Histórico pessoal: cite o resultado com o campeão e contra o adversário. Se houver menos de 10 partidas, diga que a amostra é pequena. Se o confronto favorece o jogador mas o histórico é ruim, aponte que o problema está na execução.
17. "ultima_partida": UMA frase no formato "Na última vez, [ha_quanto_tempo], [com qual campeão, se diferente], [resultado e no máximo 2 números] → [ação neste confronto]". Trate como um caso, nunca como tendência. Se "antiga" for verdadeiro, avise que o jogo pode ter mudado. Se não houver partida, escreva "Sem partida anterior contra este adversário."

LINGUAGEM
18. Português do Brasil. Habilidades pela tecla e pelo nome em português (ex.: "R (Ragnarok)"); feitiços e runas em português.
19. Winrate escrita como porcentagem com uma casa (ex.: 48,7%). Traduza rótulos internos (EVEN = equilibrado). Nunca escreva "dados", "taxa", "bloco", "OP.GG" nem nomes de campos para o jogador, exceto na chave "fontes".
20. Não repita a mesma orientação em seções diferentes. Frases curtas e diretas."""

_TEXTO = {"type": "string"}
_LISTA_DE_TEXTOS = {"type": "array", "items": _TEXTO}


def _objeto(campos):
    """Objeto do esquema estrito: todos os campos obrigatórios, nenhum extra."""
    return {"type": "object", "additionalProperties": False,
            "required": list(campos), "properties": campos}


ESQUEMA = {
    "name": "plano_pre_jogo",
    "strict": True,
    "schema": _objeto({
        "resumo": _TEXTO,
        "runas_feiticos_e_habilidades": _objeto({
            "runas": _TEXTO, "feiticos": _TEXTO, "ordem_de_habilidades": _TEXTO,
        }),
        "build": _objeto({
            "itens_iniciais": _objeto({"itens": _TEXTO, "por_que": _TEXTO}),
            "botas": _objeto({"itens": _TEXTO, "por_que": _TEXTO}),
            "caminho_padrao": {"type": "array", "items": _objeto({
                "ordem": {"type": "integer"}, "item": _TEXTO, "por_que": _TEXTO,
            })},
            "situacoes": {"type": "array", "items": _objeto({
                "se": _TEXTO, "entao": _TEXTO, "por_que": _TEXTO,
            })},
        }),
        "itens_do_adversario": {"type": "array", "items": _objeto({
            "item": _TEXTO, "o_que_muda": _TEXTO, "como_responder": _TEXTO,
        })},
        "fases": {"type": "array", "items": _objeto({
            "fase": {"type": "string", "enum": FASES},
            "objetivo": _TEXTO,
            "fazer": _LISTA_DE_TEXTOS,
            "evitar": _LISTA_DE_TEXTOS,
            "quem_esta_mais_forte": _TEXTO,
        })},
        "historico": _TEXTO,
        "ultima_partida": _TEXTO,
        "alertas_pessoais": _LISTA_DE_TEXTOS,
        "fontes": _LISTA_DE_TEXTOS,
    }),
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
    plano = aconselhar("Sion", "Garen")
    print(json.dumps(plano, ensure_ascii=False, indent=2))
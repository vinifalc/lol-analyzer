import json

from coach import MODELO, cliente
from opgg import habilidades

INSTRUCOES = """Você é um analista de League of Legends revisando a última partida do jogador na rota do topo, para ele entender onde errou e o que fez bem.

Você recebe:
- partida: curva da rota minuto a minuto (diferença de ouro, CS e nível contra o oponente); cada morte com minuto, quem matou, quem ajudou, local aproximado, o contexto do início daquele minuto (vida %, ouro não gasto, movimento até a morte, diferença de nível) e o pico de item (itens completos a mais do oponente e se ele completou um item nos 2 minutos anteriores); abates e assistências; minuto do nível 6 de cada um; itens completos de cada um; visão comparada; placas de torre.
- habilidades_do_adversario: habilidades e dicas oficiais contra o oponente.
- medias_do_jogador: tendências médias do jogador, para comparar.

REGRAS GERAIS
1. Use SOMENTE os dados recebidos. Cite o minuto (formato 5:24) e os números que sustentam cada ponto.
2. Separe fato de inferência. Causa provável vem marcada com "provavelmente".
3. No máximo 4 erros, do mais para o menos decisivo, cada um com: o que aconteceu, por que importou (efeito na curva) e como evitar na próxima. Até 2 acertos.
4. Não repita a mesma orientação em erros diferentes nem na prioridade.
5. Em cada erro, "minuto_da_morte": se o erro é sobre uma morte do jogador, copie exatamente o valor "min" dessa morte na lista de mortes (ex.: 25.7). Se o erro não é sobre uma morte (farm, visão, rotação), use null.

COMO LER CADA MORTE
6. O contexto (vida, ouro, nível) é uma foto do INÍCIO daquele minuto, até 59 segundos antes da morte. Diga "no início daquele minuto", nunca "no momento da morte".
7. Vida abaixo de 40% → provavelmente devia ter voltado à base antes. Vida baixa + "avançando" é erro grave e deve aparecer entre os erros.
8. Ouro não gasto acima de 1300 → morreu com um item no bolso; devia ter voltado para comprar.
9. Se vida e ouro estavam bons, o erro provavelmente foi aceitar a troca: procure a janela que explica (oponente com nível 6 antes, item recente do oponente, nível abaixo, emboscada do caçador). Seja preciso sobre a janela.
10. Pico de item: se o oponente completou um item nos 2 minutos anteriores à morte, cite o nome do item e trate como provável causa da troca perdida ("ele tinha acabado de completar X"). A contagem de itens a mais é aproximada; dê mais peso ao item recente.
11. O conselho precisa ser coerente com o local e o movimento. Morte "no seu lado" não é avanço: aponte permanência na rota, troca aceita ou falta de recuo. "Avançando" + "lado inimigo" = avanço sem informação.

VISÃO E PLACAS
12. Visão: compare com o oponente. Só trate a visão como causa se for claramente pior que a dele ou se houver emboscada do caçador. Zero sentinelas de controle pode ser citado como ponto de melhoria.
13. Placas de torre: só como indicador de pressão na rota.

LINGUAGEM
14. "limites_da_analise": 1 frase sobre o que os dados não permitem saber.
15. Português do Brasil, direto. Habilidades pela tecla e pelo nome em português. Nunca escreva nomes de campos."""

ESQUEMA = {
    "name": "revisao_partida",
    "strict": True,
    "schema": {
        "type": "object",
        "additionalProperties": False,
        "required": ["resumo", "momento_decisivo", "erros", "acertos",
                     "prioridade_proxima_partida", "limites_da_analise"],
        "properties": {
            "resumo": {"type": "string"},
            "momento_decisivo": {"type": "string"},
            "erros": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["minuto", "minuto_da_morte", "o_que_aconteceu",
                                 "por_que_importou", "como_evitar"],
                    "properties": {
                        "minuto": {"type": "string"},
                        "minuto_da_morte": {"type": ["number", "null"]},
                        "o_que_aconteceu": {"type": "string"},
                        "por_que_importou": {"type": "string"},
                        "como_evitar": {"type": "string"},
                    },
                },
            },
            "acertos": {"type": "array", "items": {"type": "string"}},
            "prioridade_proxima_partida": {"type": "string"},
            "limites_da_analise": {"type": "string"},
        },
    },
}

SO_PARA_O_PAINEL = {"mapas_das_mortes"}  # campos que não vão para o modelo


def ultima_partida_detalhada(meu, oponente):
    """Última partida contra o adversário; prefere a que foi com o mesmo campeão."""
    with open("partidas_detalhe.json", encoding="utf-8") as f:
        partidas = json.load(f)  # da mais recente para a mais antiga
    contra = [p for p in partidas if p["oponente"] == oponente]
    mesmo_campeao = [p for p in contra if p["campeao"] == meu]
    return (mesmo_campeao or contra or [None])[0]


def revisar(meu, oponente):
    partida = ultima_partida_detalhada(meu, oponente)
    if partida is None:
        return None
    with open("perfil.json", encoding="utf-8") as f:
        medias = json.load(f)["tendencias"]
    dados = {
        "partida": {k: v for k, v in partida.items() if k not in SO_PARA_O_PAINEL},
        "habilidades_do_adversario": habilidades(oponente),
        "medias_do_jogador": medias,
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
    revisao = revisar("Vayne", "Garen")
    for erro in revisao["erros"]:
        print(f"{erro['minuto']:<14} minuto_da_morte = {erro['minuto_da_morte']}")
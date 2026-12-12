import json
import re
from pathlib import Path

from coach import aconselhar, montar_dados

CONFRONTOS = [
    ("Sion", "Quinn"), ("Sion", "Garen"), ("Sion", "Teemo"), ("Sion", "Darius"),
    ("Quinn", "Garen"), ("Quinn", "Teemo"),
    ("Jax", "Darius"), ("Jax", "Olaf"),
]
TIPOS = {
    "resumo": str, "inicio_da_partida": str, "fase_de_rotas": list,
    "plano_de_jogo": str, "historico": str, "ultima_partida": str,
    "alertas_pessoais": list, "fontes": list,
}
PROIBIDAS = ["dados", "taxa", "bloco", "caminho_natural", "perfil_do_jogador", "EVEN"]
NUMERO = re.compile(r"-?\d+(?:[.,]\d+)?")


def numeros(texto):
    return {float(n.replace(",", ".")) for n in NUMERO.findall(texto)}


def numero_existe(n, permitidos):
    return any(abs(n - p) < 0.06 or abs(n - p * 100) < 0.06 for p in permitidos)


Path("avaliacao").mkdir(exist_ok=True)
resultados = []

for meu, op in CONFRONTOS:
    dados = montar_dados(meu, op)          # mesmos dados que o coach recebe
    plano = aconselhar(meu, op, dados)
    entrada = json.dumps(dados, ensure_ascii=False)

    texto_jogador = json.dumps({k: v for k, v in plano.items() if k != "fontes"},
                               ensure_ascii=False)
    alertas = plano.get("alertas_pessoais", [])
    ultima = plano.get("ultima_partida", "")
    tem_ultima = dados["ultima_partida_no_confronto"] != "nenhuma"

    resultados.append({
        "confronto": f"{meu} vs {op}",
        "tipos_ok": all(isinstance(plano.get(k), t) for k, t in TIPOS.items()),
        "alertas_ok": len(alertas) <= 3 and all(" x " in a and "→" in a for a in alertas),
        "ultima_ok": (ultima.lower().startswith("na última vez") and "→" in ultima)
                     if tem_ultima else ultima.startswith("Sem partida anterior"),
        "palavras_proibidas": [p for p in PROIBIDAS if p.lower() in texto_jogador.lower()],
        "numeros_inventados": sorted(n for n in numeros(texto_jogador)
                                     if not numero_existe(n, numeros(entrada))),
    })
    Path(f"avaliacao/{meu}_vs_{op}.json").write_text(
        json.dumps(plano, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{meu} vs {op}: ok")

for r in resultados:
    print(r)

total = len(resultados)
print(f"\nTipos corretos: {sum(r['tipos_ok'] for r in resultados)}/{total}")
print(f"Alertas no padrão: {sum(r['alertas_ok'] for r in resultados)}/{total}")
print(f"Última partida no padrão: {sum(r['ultima_ok'] for r in resultados)}/{total}")
print(f"Sem palavras proibidas: {sum(not r['palavras_proibidas'] for r in resultados)}/{total}")
print(f"Sem números inventados: {sum(not r['numeros_inventados'] for r in resultados)}/{total}")
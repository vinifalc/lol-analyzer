"""Mostra como o OP.GG entrega itens, runas, habilidades e feitiços do confronto."""
import asyncio
import json

from opgg import APP, _chamar

guia = asyncio.run(_chamar("lol_get_lane_matchup_guide", {
    "position": "top", "my_champion": "SION", "opponent_champion": "GAREN",
    "lang": "pt_BR", "client_app": APP,
}))
d = guia["data"]

for parte in ("starter_items", "core_items", "last_items", "single_items",
              "combination_items", "boots", "summoner_spells", "skill_masteries",
              "skills", "rune_pages", "runes", "trends", "game_lengths"):
    valor = d.get(parte)
    print(f"\n===== {parte} =====")
    if isinstance(valor, list):
        print(f"({len(valor)} itens na lista; mostrando os 2 primeiros)")
        for item in valor[:2]:
            print(json.dumps(item, ensure_ascii=False)[:700])
    else:
        print(json.dumps(valor, ensure_ascii=False)[:700])

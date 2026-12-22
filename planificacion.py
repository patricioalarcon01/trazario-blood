"""Planificación semanal determinista, sin alterar el inventario."""

from collections import deque
from datetime import date
from math import ceil

from banco import GR, MINIMO


def proyectar(banco, demanda):
    with banco.transaccion() as (db, t):
        return calcular(db, t, demanda)


def calcular(db, t, demanda):
    if any(
        g not in MINIMO or type(n) is not int or n < 0 or n > 100000
        for g, n in demanda.items()
    ):
        raise ValueError(
            "Se requieren grupos válidos y cantidades semanales enteras entre 0 y 100000"
        )
    filas = db.execute(
        "SELECT grupo,vence,estado FROM unidades WHERE componente=? AND estado IN ('disponible','reservada') ORDER BY vence",
        (GR,),
    ).fetchall()
    planes = {}
    for g, minimo in MINIMO.items():
        dias = [
            (date.fromisoformat(u["vence"]) - t.date()).days
            for u in filas
            if u["grupo"] == g and u["estado"] == "disponible"
        ]
        reservadas = sum(u["grupo"] == g and u["estado"] == "reservada" for u in filas)
        base = demanda.get(g, 0)
        escenarios = {}
        for nombre, total in [
            ("conservador", 0),
            ("esperado", base),
            ("elevado", ceil(1.5 * base)),
        ]:
            stock = deque(dias)
            vencidas = 0
            for dia in range(7):
                # Consumo acumulado uniforme redondeado hacia arriba. El día de vencimiento es utilizable.
                consumo = ceil((dia + 1) * total / 7) - ceil(dia * total / 7)
                for _ in range(min(consumo, len(stock))):
                    stock.popleft()
                while stock and stock[0] <= dia:
                    vencidas += 1
                    stock.popleft()
            escenarios[nombre] = {
                "demanda": total,
                "vencen_sin_uso": vencidas,
                "pedir": max(0, minimo + total + vencidas - len(dias)),
            }
        planes[g] = {
            "disponibles": len(dias),
            "reservadas_excluidas": reservadas,
            "minimo": minimo,
            "escenarios": escenarios,
        }
    return {
        "fecha": t.date().isoformat(),
        "horizonte_dias": 7,
        "supuesto": "Demanda semanal ingresada por el usuario. Los grupos omitidos tienen demanda cero. Sin sustituciones entre grupos.",
        "grupos": planes,
    }

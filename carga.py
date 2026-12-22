"""Prueba de contención contra el servicio de dominio con una barrera de salida."""

import json
import os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from math import ceil
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from time import perf_counter

from banco import GR, Banco
from laboratorio import esquema_temporal

CASOS = [(10, 1, False), (50, 30, False), (100, 1, False), (100, 100, True)]


def competir(b, clientes, stock, mismo_id):
    for i in range(stock):
        b.donar(
            unidad_id=f"U-{i}", grupo="O-", fecha_extraccion="2026-12-12", componente=GR
        )
    inicio = Barrier(clientes)

    def solicitar(i):
        inicio.wait(timeout=45)
        t = perf_counter()
        r = b.pedir("R" if mismo_id else f"R-{i}", "O-", 1, "P")
        return r, 1000 * (perf_counter() - t)

    with ThreadPoolExecutor(max_workers=clientes) as pool:
        datos = list(pool.map(solicitar, range(clientes)))
    tiempos = sorted(ms for _, ms in datos)
    totales = Counter("reintentos" if r["repetida"] else r["estado"] for r, _ in datos)
    historial = [x for x in b.consultar("historial") if x["nuevo"] == "reservada"]
    ids = [x["unidad_id"] for x in historial]
    n = 1 if mismo_id else min(stock, clientes)
    esperado = Counter(
        reservada=n,
        rechazada=0 if mismo_id else clientes - n,
        reintentos=clientes - 1 if mismo_id else 0,
    )
    disponibles = b.alertas()["grupos"]["O-"]["disponibles"]
    if (
        totales != esperado
        or len(ids) != n
        or len(set(ids)) != n
        or disponibles != stock - n
    ):
        raise AssertionError((totales, esperado, ids, disponibles))
    return {
        "clientes": clientes,
        "stock": stock,
        "mismo_id": mismo_id,
        "reservas": n,
        "rechazos": totales["rechazada"],
        "reintentos": totales["reintentos"],
        "doble_asignacion": len(ids) - len(set(ids)),
        "stock_restante": disponibles,
        "p50_ms": round(tiempos[ceil(0.5 * clientes) - 1], 2),
        "p95_ms": round(tiempos[ceil(0.95 * clientes) - 1], 2),
    }


def ejecutar():
    url = os.getenv("PG_PRUEBAS")
    resultados = []
    for caso in CASOS:
        with (
            TemporaryDirectory() as d,
            esquema_temporal(url) if url else nullcontext(Path(d) / "b.db") as ruta,
        ):
            resultados.append(competir(Banco(ruta, cargar=False), *caso))
    return {"motor": "PostgreSQL" if url else "SQLite", "casos": resultados}


if __name__ == "__main__":
    print(json.dumps(ejecutar(), indent=2))

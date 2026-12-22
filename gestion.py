"""Indicadores agregados e impacto contrafactual para el ejercicio UC."""

import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from banco import DATOS, GR, MINIMO, REF, Banco


def porcentaje(n, d):
    return round(100 * n / d, 2) if d else None


def indicadores(b):
    with b.transaccion() as (db, t):
        unidades = {u["unidad_id"]: u for u in db.execute("SELECT * FROM unidades")}
        pedidos = [
            (json.loads(s["firma"])[0], json.loads(s["respuesta"]))
            for s in db.execute("SELECT firma,respuesta FROM solicitudes")
        ]
        vencidas = db.execute("SELECT COUNT(*) AS n FROM incidentes").fetchone()["n"]
        liberadas = db.execute(
            "SELECT COUNT(*) AS n FROM historial WHERE motivo='reserva caducada'"
        ).fetchone()["n"]
    disponibles = Counter(
        u["grupo"]
        for u in unidades.values()
        if u["estado"] == "disponible" and u["componente"] == GR
    )
    aceptadas = sum(p["estado"] == "reservada" for _, p in pedidos)
    solicitadas = sum(p["solicitadas"] for _, p in pedidos)
    asignadas = sum(p["reservadas"] for _, p in pedidos)
    destino = Counter(
        g for g, p in pedidos for uid in p["unidades"] if unidades[uid]["grupo"] == "O-"
    )
    return {
        "corte": t.isoformat(),
        "alcance": "Acumulado desde la carga. Se cuenta cada solicitud original una vez, incluso si su reserva terminó. Porcentajes sin denominador se muestran como null.",
        "pedidos_unicos": len(pedidos),
        "pedidos_atendidos": aceptadas,
        "rechazos": len(pedidos) - aceptadas,
        "atencion_pct": porcentaje(aceptadas, len(pedidos)),
        "unidades_solicitadas": solicitadas,
        "unidades_asignadas": asignadas,
        "sin_asignar": solicitadas - asignadas,
        "cobertura_unidades_pct": porcentaje(asignadas, solicitadas),
        "asignaciones_o_negativo": sum(destino.values()),
        "o_negativo_a_otros_grupos": sum(n for g, n in destino.items() if g != "O-"),
        "liberaciones_24h": liberadas,
        "unidades_registradas": len(unidades),
        "descartes_por_vencimiento": vencidas,
        "vencidas_sobre_registradas_pct": porcentaje(vencidas, len(unidades)),
        "stock_gr": {
            g: {
                "disponibles": disponibles[g],
                "minimo": m,
                "brecha": max(0, m - disponibles[g]),
            }
            for g, m in MINIMO.items()
        },
    }


def escenario(ruta, grupo, extra):
    reloj = REF
    b = Banco(ruta, lambda: reloj)
    for i in range(extra):
        b.donar(
            unidad_id=f"SIM-{i}",
            grupo=grupo,
            componente=GR,
            fecha_extraccion=REF.date().isoformat(),
        )
    ids = []
    for linea in (DATOS / "solicitudes.jsonl").read_text(encoding="utf8").splitlines():
        solicitud = json.loads(linea)
        reloj = datetime.fromisoformat(solicitud["fecha_hora"])
        r = b.pedir(**solicitud)
        if r["estado"] == "rechazada" and not r["repetida"]:
            ids.append(r["request_id"])
    return dict(indicadores(b), pedidos_rechazados=ids)


def impacto(grupo="O-", extra=1):
    if grupo not in MINIMO or not 0 <= extra <= 100:
        raise ValueError("Grupo inválido o aporte fuera de 0 a 100")
    with TemporaryDirectory() as d:
        base = escenario(Path(d) / "base", grupo, 0)
        alternativa = escenario(Path(d) / "alternativa", grupo, extra)
    return {
        "supuesto": "Mismos 40 mensajes UC. Se agregan glóbulos rojos ficticios al inicio del día. No predice demanda futura.",
        "grupo": grupo,
        "adicionales": extra,
        "rechazos_evitados_netos": base["rechazos"] - alternativa["rechazos"],
        "asignaciones_adicionales": alternativa["unidades_asignadas"]
        - base["unidades_asignadas"],
        "base": base,
        "alternativa": alternativa,
    }


def apoyo(pedido=30, local=12, externo=20, minimo_externo=10):
    brecha = max(0, pedido - local)
    excedente = max(0, externo - minimo_externo)
    aporte = min(brecha, excedente)
    return {
        "supuesto": "Ejercicio hipotético de O−. Solo se considera el excedente sobre el mínimo de otra sede. Sin traslados ni reservas reales.",
        "solicitadas": pedido,
        "disponibles_locales": local,
        "faltan": brecha,
        "excedente_externo": excedente,
        "aporte_posible": aporte,
        "deficit_tras_apoyo": brecha - aporte,
        "pedido_completo_factible": brecha == aporte,
    }

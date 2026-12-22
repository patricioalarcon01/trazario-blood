"""Recorrido reproducible de la pauta UC. Cada ejecución usa bases temporales."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier

from banco import DATOS, GR, REF, VIDA, Banco
from demo import simular

TAG = "1 · Evaluación UC · Sin modificar el inventario"


def alta(b, uid, grupo="O-", dia="2026-12-15", tipo=GR):
    return b.donar(unidad_id=uid, grupo=grupo, componente=tipo, fecha_extraccion=dia)


def criterios():
    casos = json.loads((DATOS / "ejemplos_aceptacion.json").read_text(encoding="utf8"))
    resultados = {}

    def anotar(clave, titulo, esperado, obtenido):
        resultados[clave] = {
            "criterio": titulo,
            "cumple": esperado == obtenido,
            "esperado": esperado,
            "obtenido": obtenido,
        }

    with TemporaryDirectory() as carpeta:

        def base(k):
            return Banco(Path(carpeta) / k, cargar=False)

        for k in ["CA1", "CA2", "CA3"]:
            b = base(k)
            c = casos[k]
            for u in c["unidades"]:
                dia = date.fromisoformat(u["vence"]) - timedelta(days=VIDA[GR])
                alta(b, u["unidad_id"], u["grupo"], dia.isoformat())
            r = b.pedir(k, c["receptor"], 1, "PAC")
            if k == "CA1":
                anotar(k, "Primero en vencer", [c["esperado_reserva"]], r["unidades"])
            if k == "CA2":
                secuencia = (
                    r["unidades"]
                    + b.pedir("S2", "A+", 1, "PAC")["unidades"]
                    + b.pedir("S3", "A+", 1, "PAC")["unidades"]
                )
                anotar(
                    k,
                    "Orden de reserva y protección de O−",
                    [c["esperado_reserva"], "U-301", c["queda_para_el_final"]],
                    secuencia,
                )
            if k == "CA3":
                anotar(
                    k,
                    "Rechazo por incompatibilidad",
                    c["esperado"],
                    r["estado"] + ": " + r.get("motivo", ""),
                )
        b = base("CA4")
        c = casos["CA4"]
        gr = alta(b, "GR", "A+", c["glóbulos_rojos_extraidos"])
        pl = alta(b, "PL", "A+", c["plaquetas_extraidas"], "plaquetas")
        aviso = next(
            (x["aviso"] for x in b.alertas()["por_vencer"] if x["unidad_id"] == "PL"),
            None,
        )
        anotar(
            "CA4",
            "Vencimientos y alerta",
            {
                "rojos": c["esperado_vence"],
                "plaquetas": c["plaquetas_esperado_vence"],
                "aviso": c["esperado_alerta_plaquetas_en_fecha_referencia"],
            },
            {"rojos": gr["vence"], "plaquetas": pl["vence"], "aviso": aviso},
        )
        b = base("CA5")
        c = casos["CA5"]
        alta(b, "X")
        alta(b, "Y")
        for _ in range(c["enviada_veces"]):
            b.pedir(c["request_id"], "O-", 1, "PAC")
        anotar(
            "CA5",
            "Reservas ante dos envíos del mismo pedido",
            c["esperado_reservas"],
            sum(e["nuevo"] == "reservada" for e in b.consultar("historial")),
        )
        reloj = REF
        b = Banco(Path(carpeta) / "CA6", lambda: reloj, cargar=False)
        u = casos["CA6"]["unidad"]
        reloj = REF - timedelta(days=4)
        unidad = alta(b, u["unidad_id"], u["grupo"], u["fecha_extraccion"])
        reloj = REF
        r = b.pedir("S6", "O+", 1, "PAC")
        anotar(
            "CA6",
            "Descarte al evaluar una unidad vencida",
            ["rechazada", "descartada", "2026-12-13"],
            [r["estado"], b.consultar("unidades")[0]["estado"], unidad["vence"]],
        )
        c = casos["CA7"]
        ids = {d["donante_id"] for d in c["donantes"]}
        anotar(
            "CA7",
            "Elegibles entre D-10 y D-11",
            c["esperado_elegibles"],
            [
                d["donante_id"]
                for d in base("CA7").convocar("O-")
                if d["donante_id"] in ids
            ],
        )
    return {
        "aprobados": sum(r["cumple"] for r in resultados.values()),
        "total": len(resultados),
        "resultados": resultados,
    }


def defensa():
    with TemporaryDirectory() as carpeta:
        b = Banco(Path(carpeta) / "defensa", cargar=False)
        for i in range(12):
            alta(b, f"UC-{i:02}")
        r = b.pedir("R30", "O-", 30, "PAC")
        repetida = b.pedir("R30", "O-", 30, "PAC")
        a = b.alertas()
        return {
            "grupo": "O-",
            "solicitadas": 30,
            "disponibles": r["compatibles"],
            "faltan": r["faltan"],
            "reservadas": len(r["unidades"]),
            "estado": r["estado"],
            "stock_despues": a["grupos"]["O-"]["disponibles"],
            "reintento_detectado": repetida["repetida"],
            "alertas_de_rechazo": len(a["rechazos_del_dia"]),
            "decision": "El hospital puede emitir una solicitud nueva por 12. La disponibilidad se verifica de nuevo.",
        }


def simultaneas():
    with TemporaryDirectory() as carpeta:
        b = Banco(Path(carpeta) / "concurrencia", cargar=False)
        alta(b, "UNICA")
        barrera = Barrier(2)

        def pedir(rid):
            barrera.wait(5)
            return b.pedir(rid, "O-", 1, "PAC-" + rid)

        with ThreadPoolExecutor(max_workers=2) as pool:
            rr = list(pool.map(pedir, ["A", "B"]))
        return {
            "reservas": sum(len(r["unidades"]) for r in rr),
            "solicitudes": rr,
            "historial": b.consultar("historial"),
        }


def lote():
    with TemporaryDirectory() as carpeta:
        d = simular(Path(carpeta) / "lote")
        return {
            "mensajes": len(d["detalle"]),
            "resultado": d["conteo"],
            "unidades_por_estado": d["estados"],
            "vencidas_detectadas": len(d["incidentes"]),
            "pedir_esta_semana": {g: v["pedir"] for g, v in d["final"].items()},
            "rechazos": d["rechazos_del_dia"],
            "stock_inicial": d["inicio"],
            "stock_al_cierre": d["final"],
        }


def instalar_evaluacion(app):
    for ruta, funcion, titulo, detalle in [
        (
            "criterios",
            criterios,
            "1. Verificar CA1 a CA7",
            "Ejecuta los casos del archivo oficial y compara lo esperado con lo obtenido.",
        ),
        (
            "defensa",
            defensa,
            "2. Build Day · 30 O− solicitadas y 12 disponibles",
            "La consulta devuelve 200 al ejecutar la demostración. La reserva simulada se rechaza por déficit de 18.",
        ),
        (
            "concurrencia",
            simultaneas,
            "3. Dos solicitudes simultáneas por una unidad",
            "Dos hilos compiten por la misma unidad. Revisa la reserva única y el historial.",
        ),
        (
            "lote",
            lote,
            "4. Procesar los 40 mensajes y calcular la reposición semanal",
            "Se usan los archivos originales de la UC y se muestran los ocho grupos. La base activa queda intacta.",
        ),
    ]:
        app.get("/evaluacion/" + ruta, tags=[TAG], summary=titulo, description=detalle)(
            funcion
        )

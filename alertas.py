"""Bandeja persistente. La transacción exclusiva de Banco serializa cada revisión."""

import json
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from banco import CONFIG, GR, REF, Banco
from planificacion import calcular

PLAZOS = {"critica": 15, "alta": 60, "preventiva": 240, "informativa": 1440}
EVENTOS = {"rechazo", "liberacion"}


def detectar(db, t, demanda):
    for g, p in calcular(db, t, demanda)["grupos"].items():
        n = p["disponibles"]
        riesgo = p["escenarios"]["esperado"]
        if n < p["minimo"] or riesgo["pedir"]:
            yield (
                "stock",
                g,
                "critica" if n == 0 else "preventiva",
                {
                    "grupo": g,
                    "disponibles": n,
                    "minimo": p["minimo"],
                    "motivo": "agotado"
                    if not n
                    else "bajo_minimo"
                    if n < p["minimo"]
                    else "riesgo_7_dias",
                    "demanda_semanal": riesgo["demanda"],
                    "vencen_sin_uso": riesgo["vencen_sin_uso"],
                    "reposicion_sugerida": riesgo["pedir"],
                },
            )
    for u in db.execute(
        "SELECT * FROM unidades WHERE estado IN ('disponible','reservada')"
    ):
        dias = (datetime.fromisoformat(u["vence"]).date() - t.date()).days
        if dias <= CONFIG["alerta_vencimiento_dias"][u["componente"]]:
            yield (
                "vencimiento",
                u["unidad_id"],
                "alta" if dias <= 1 else "preventiva",
                {
                    "grupo": u["grupo"],
                    "componente": u["componente"],
                    "dias": dias,
                    "vence": u["vence"],
                },
            )
    for i in db.execute(
        "SELECT i.* FROM incidentes i LEFT JOIN revisiones r USING(unidad_id) WHERE i.eliminado_en IS NULL OR r.unidad_id IS NULL"
    ):
        yield (
            "incidente",
            i["unidad_id"],
            "alta",
            {
                "detectado": i["deteccion"],
                "eliminacion_confirmada": bool(i["eliminado_en"]),
            },
        )
    for s in db.execute("SELECT * FROM solicitudes"):
        r = json.loads(s["respuesta"])
        if r["estado"] == "rechazada":
            yield (
                "rechazo",
                s["request_id"],
                "critica",
                {
                    "grupo": json.loads(s["firma"])[0],
                    "solicitadas": r["solicitadas"],
                    "disponibles": r["compatibles"],
                    "faltan": r["faltan"],
                    "ocurrio": r["procesada"],
                },
            )
    for h in db.execute(
        "SELECT rowid AS evento,* FROM historial WHERE motivo='reserva caducada'"
    ):
        yield (
            "liberacion",
            str(h["evento"]),
            "informativa",
            {
                "unidad": h["unidad_id"],
                "solicitud": h["request_id"],
                "ocurrio": h["instante"],
            },
        )


def registrar(a, t, accion, autor="sistema", nota=""):
    a["historial"].append(
        {"fecha": t.isoformat(), "accion": accion, "responsable": autor, "nota": nota}
    )


def cerrar(a, t, autor, nota):
    a.update(estado="resuelta", cierre=t.isoformat(), cerrada_por=autor)
    registrar(a, t, "resuelta", autor, nota)


def actualizar(a, t):
    if not a["cierre"] and not a["escalada"] and t.isoformat() >= a["limite"]:
        a["escalada"] = True
        registrar(a, t, "escalada", "sistema", "Requiere revisión de coordinación")


def minutos(inicio, fin):
    return round(
        (datetime.fromisoformat(fin) - datetime.fromisoformat(inicio)).total_seconds()
        / 60,
        2,
    )


def informe(avisos, t, demanda):
    filas = []
    for a in avisos:
        duracion = minutos(a["inicio"], a["cierre"] or t.isoformat())
        respuesta = minutos(a["inicio"], a["atendida"]) if a["atendida"] else None
        filas.append(
            dict(
                a,
                minutos_transcurridos=duracion,
                minutos_primera_atencion=respuesta,
                nivel="resuelta" if a["cierre"] else a["prioridad"],
                destino="archivo"
                if a["cierre"]
                else "coordinacion"
                if a["escalada"]
                else "banco",
            )
        )
    filas.sort(
        key=lambda a: (
            bool(a["cierre"]),
            PLAZOS[a["prioridad"]],
            not a["escalada"],
            a["inicio"],
            a["id"],
        )
    )
    cerradas = [a for a in filas if a["cierre"]]
    respuestas = [a["minutos_primera_atencion"] for a in filas if a["atendida"]]
    return {
        "corte": t.isoformat(),
        "demanda_semanal": demanda,
        "plazos_minutos": PLAZOS,
        "indicadores": {
            "abiertas": len(filas) - len(cerradas),
            "resueltas": len(cerradas),
            "escaladas_activas": sum(a["escalada"] and not a["cierre"] for a in filas),
            "primera_atencion_media_min": round(sum(respuestas) / len(respuestas), 2)
            if respuestas
            else None,
            "resolucion_media_min": round(
                sum(a["minutos_transcurridos"] for a in cerradas) / len(cerradas), 2
            )
            if cerradas
            else None,
            "resueltas_en_plazo_pct": round(
                100 * sum(a["cierre"] <= a["limite"] for a in cerradas) / len(cerradas),
                2,
            )
            if cerradas
            else None,
        },
        "alertas": filas,
    }


def sincronizar(db, t, demanda=None, operacion=None):
    if demanda is not None:
        calcular(db, t, demanda)
        db.execute("DELETE FROM demanda_alertas")
        for g, n in demanda.items():
            db.execute("INSERT INTO demanda_alertas VALUES(?,?)", (g, n))
    else:
        demanda = {
            r["grupo"]: r["cantidad"]
            for r in db.execute("SELECT * FROM demanda_alertas")
        }
    anterior = {r["id"]: r["datos"] for r in db.execute("SELECT * FROM avisos")}
    avisos = {k: json.loads(v) for k, v in anterior.items()}
    ultimos = {}
    for a in avisos.values():
        ultimos[a["clave"]] = max(ultimos.get(a["clave"], 0), a["episodio"])
    vigentes = set()
    for tipo, ref, nivel, detalle in detectar(db, t, demanda):
        clave = f"{tipo}:{ref}"
        numero = ultimos.get(clave, 0)
        a = avisos.get(f"{clave}:{numero}")
        limite = (t + timedelta(minutes=PLAZOS[nivel])).isoformat()
        if a and a["cierre"] and tipo in EVENTOS:
            continue
        if not a or a["cierre"]:
            inicio = datetime.fromisoformat(
                detalle.get("ocurrio", detalle.get("detectado", t.isoformat()))
            )
            limite = (inicio + timedelta(minutes=PLAZOS[nivel])).isoformat()
            uid = f"{clave}:{numero + 1}"
            a = avisos[uid] = {
                "id": uid,
                "clave": clave,
                "episodio": numero + 1,
                "tipo": tipo,
                "prioridad": nivel,
                "estado": "pendiente",
                "inicio": inicio.isoformat(),
                "limite": limite,
                "escalada": False,
                "atendida": None,
                "responsable": None,
                "cierre": None,
                "historial": [],
            }
            registrar(a, inicio, "apertura", nota=nivel)
        if nivel != a["prioridad"]:
            a.update(prioridad=nivel, limite=min(limite, a["limite"]))
            registrar(a, t, "cambio_prioridad", nota=nivel)
        a["detalle"] = detalle
        vigentes.add(a["id"])
    for a in avisos.values():
        if not a["cierre"] and a["id"] not in vigentes:
            cerrar(a, t, "sistema", "La condición dejó de estar activa")
        actualizar(a, t)
    if operacion:
        uid, accion, autor, nota = operacion
        a = avisos.get(uid)
        if not a:
            raise KeyError(uid)
        if accion == "atender" and not a["responsable"] and not a["cierre"]:
            a.update(responsable=autor, atendida=t.isoformat(), estado="en_gestion")
            registrar(a, t, accion, autor, nota)
        elif (
            accion == "resolver"
            and a["tipo"] in EVENTOS
            and a["responsable"] == autor
            and not a["cierre"]
        ):
            cerrar(a, t, autor, nota)
        else:
            raise ValueError(
                "Comprueba el responsable y el estado. Stock, vencimientos e incidentes se cierran automáticamente al corregir la causa."
            )
    for uid, a in avisos.items():
        datos = json.dumps(a, ensure_ascii=False)
        if datos != anterior.get(uid):
            db.execute(
                "INSERT INTO avisos VALUES(?,?) ON CONFLICT(id) DO UPDATE SET datos=excluded.datos",
                (uid, datos),
            )
    return informe(avisos.values(), t, demanda)


def bandeja(b, **kwargs):
    with b.transaccion() as (db, t):
        return sincronizar(db, t, **kwargs)


def demostracion():
    ahora = REF
    with TemporaryDirectory() as carpeta:
        b = Banco(Path(carpeta) / "demo", lambda: ahora, cargar=False)
        for i in range(12):
            b.donar(
                unidad_id=f"U{i}",
                grupo="O-",
                componente=GR,
                fecha_extraccion="2026-12-15",
            )
        b.pedir("R30", "O-", 30, "PAC")
        uid = "rechazo:R30:1"

        def buscar(**op):
            return next(a for a in bandeja(b, **op)["alertas"] if a["id"] == uid)

        inicio = buscar()
        ahora += timedelta(minutes=5)
        buscar(operacion=(uid, "atender", "TM-1", "Se revisa disponibilidad"))
        ahora += timedelta(minutes=10)
        escalada = buscar()
        ahora += timedelta(minutes=5)
        fin = buscar(
            operacion=(
                uid,
                "resolver",
                "TM-1",
                "Déficit comunicado en la simulación. El pedido sigue rechazado.",
            )
        )
        return {
            "inicio": inicio,
            "escalada": escalada,
            "cierre": fin,
            "stock_intacto": b.alertas()["grupos"]["O-"]["disponibles"],
        }

"""Servicio local para el caso académico UC. Reloj inyectable y una conexión por operación."""

import csv
import json
import re
from collections import Counter
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path

from identificacion import validar_par
from persistencia import SesionPG, sesion

DATOS = Path(__file__).parent / "datos"
CONFIG = json.loads((DATOS / "umbrales.json").read_text(encoding="utf8"))
MINIMO = CONFIG["umbral_stock_disponible_por_grupo"]
GR = "globulos_rojos"
VIDA = {GR: 42, "plaquetas": 5, "plasma": 365}
ABO = {"O": {"O"}, "A": {"A", "O"}, "B": {"B", "O"}, "AB": {"A", "B", "AB", "O"}}
REF = datetime(2026, 12, 16, 8)
CAMBIOS = {
    "disponible": {"reservada", "descartada"},
    "reservada": {"transfundida", "descartada", "disponible"},
}


def filas(nombre, sep=","):
    with (DATOS / nombre).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=sep))


def codigos(nombre):
    return {r["Código"] for r in filas(f"codigos_n231/{nombre}_v1.0.0.csv", ";")}


CENTROS = {int(c["codigo_deis"]): c for c in filas("establecimientos.csv")}
for centro in CENTROS.values():
    for campo, lista in [
        ("region_codigo", "region"),
        ("comuna_codigo", "comuna"),
        ("servicio_salud_codigo", "servicios_salud"),
    ]:
        if centro[campo] not in codigos(lista):
            raise ValueError("Centro con código territorial inválido")
TIPOS = codigos("tipo_identificador")


def validar_id(valor):
    if not isinstance(valor, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}", valor
    ):
        raise ValueError("Identificador inválido")
    return valor


def compatible(donante, receptor):
    return donante[:-1] in ABO[receptor[:-1]] and (
        receptor[-1] == "+" or donante[-1] == "-"
    )


def prioridad(u, receptor):
    nivel = 0 if u["grupo"] == receptor else 2 if u["grupo"] == "O-" else 1
    return nivel, u["vence"], u["unidad_id"]


def registrar(
    db, t, unidad_id, grupo, componente, fecha_extraccion, estado="disponible"
):
    validar_id(unidad_id)
    dia = date.fromisoformat(fecha_extraccion)
    if grupo not in MINIMO or componente not in VIDA or dia > t.date():
        raise ValueError("Donación inválida")
    vence = (dia + timedelta(days=VIDA[componente])).isoformat()
    db.execute(
        "INSERT INTO unidades VALUES(?,?,?,?,?,?,?,NULL)",
        (
            unidad_id,
            grupo,
            componente,
            dia.isoformat(),
            vence,
            estado,
            t.isoformat() if estado == "reservada" else None,
        ),
    )
    db.execute(
        "INSERT INTO historial(unidad_id,instante,anterior,nuevo,motivo,request_id) VALUES(?,?,NULL,?,?,NULL)",
        (unidad_id, t.isoformat(), estado, "registro inicial"),
    )


def cambiar(db, t, u, nuevo, motivo, solicitud=None):
    if nuevo not in CAMBIOS.get(u["estado"], set()):
        raise ValueError("Transición inválida")
    rid = solicitud or u["request_id"]
    reserva = nuevo == "reservada"
    db.execute(
        "UPDATE unidades SET estado=?, desde=?, request_id=? WHERE unidad_id=?",
        (
            nuevo,
            t.isoformat() if reserva else None,
            rid if reserva else None,
            u["unidad_id"],
        ),
    )
    db.execute(
        "INSERT INTO historial(unidad_id,instante,anterior,nuevo,motivo,request_id) VALUES(?,?,?,?,?,?)",
        (u["unidad_id"], t.isoformat(), u["estado"], nuevo, motivo, rid),
    )
    if motivo == "vencimiento":
        db.execute(
            "INSERT INTO incidentes VALUES(?,?,?,NULL,NULL)",
            (u["unidad_id"], t.isoformat(), u["estado"]),
        )


def revisar(db, t):
    consulta = """SELECT * FROM unidades WHERE estado IN ('disponible','reservada')
             AND (vence < ? OR desde <= ?) ORDER BY unidad_id"""
    if isinstance(db, SesionPG):
        consulta += " FOR UPDATE"
    for u in db.execute(
        consulta, (t.date().isoformat(), (t - timedelta(hours=24)).isoformat())
    ).fetchall():
        if u["vence"] < t.date().isoformat():
            cambiar(db, t, u, "descartada", "vencimiento")
        elif u["desde"] and t - datetime.fromisoformat(u["desde"]) >= timedelta(
            hours=24
        ):
            cambiar(db, t, u, "disponible", "reserva caducada")


def seleccionar(db, receptor, cantidad):
    """Espera por la mejor opción en vez de saltarla y consumir O- innecesariamente."""
    while True:
        stock = db.execute(
            "SELECT * FROM unidades WHERE estado='disponible' AND componente=?", (GR,)
        )
        opciones = sorted(
            (u for u in stock if compatible(u["grupo"], receptor)),
            key=lambda u: prioridad(u, receptor),
        )
        if not isinstance(db, SesionPG) or len(opciones) < cantidad:
            return opciones
        ids = [u["unidad_id"] for u in opciones[:cantidad]]
        db.execute("SAVEPOINT seleccion")
        filas = db.execute(
            """SELECT unidad_id FROM unidades
          WHERE unidad_id=ANY(?) AND estado='disponible'
          ORDER BY unidad_id FOR UPDATE""",
            (ids,),
        ).fetchall()
        if len(filas) == cantidad:
            db.execute("RELEASE SAVEPOINT seleccion")
            return opciones
        # Otra solicitud ganó alguna fila. Liberar el resto y recalcular en READ COMMITTED.
        db.execute("ROLLBACK TO SAVEPOINT seleccion")
        db.execute("RELEASE SAVEPOINT seleccion")


class Banco:
    def __init__(self, ruta, reloj=lambda: REF, cargar=True):
        self.ruta, self.reloj = ruta, reloj
        with self.transaccion(iniciar=True) as (db, t):
            if not db.execute("SELECT 1 FROM meta").fetchone():
                if cargar:
                    for u in filas("unidades.csv"):
                        registrar(db, t, **u)
                db.execute("INSERT INTO meta VALUES('inicializado')")
                revisar(db, t)

    @contextmanager
    def transaccion(self, iniciar=False, pedido=None):
        with sesion(self.ruta, iniciar, pedido) as db:
            t = self.reloj()
            revisar(db, t)
            yield db, t

    def donar(self, din=None, producto=None, donante_id=None, **datos):
        validar_par(din, producto)
        if "estado" in datos:
            raise ValueError("Alta solo disponible")
        with self.transaccion() as (db, t):
            registrar(db, t, **datos)
            if donante_id is not None:
                donante = next(
                    (d for d in filas("donantes.csv") if d["donante_id"] == donante_id),
                    None,
                )
                if not donante or donante["grupo"] != datos["grupo"]:
                    raise ValueError("Donante inexistente o grupo distinto")
                db.execute(
                    "INSERT INTO aportes VALUES (?,?,?)",
                    (datos["unidad_id"], donante_id, datos["fecha_extraccion"]),
                )
            if din:
                db.execute(
                    "INSERT INTO etiquetas VALUES(?,?,?)",
                    (datos["unidad_id"], din, producto),
                )
            revisar(db, t)
            return dict(
                db.execute(
                    "SELECT * FROM unidades WHERE unidad_id=?", (datos["unidad_id"],)
                ).fetchone()
            )

    def pedir(
        self,
        request_id,
        receptor_grupo,
        cantidad,
        paciente_id,
        establecimiento_deis=999003,
        tipo_identificador=7,
        componente=GR,
        fecha_hora=None,
    ):
        validar_id(request_id)
        validar_id(paciente_id)
        if (
            receptor_grupo not in MINIMO
            or componente != GR
            or type(cantidad) != int
            or not 1 <= cantidad <= 2147483647
            or establecimiento_deis not in CENTROS
            or str(tipo_identificador) not in TIPOS
            or tipo_identificador != 7
            or not request_id.strip()
            or not paciente_id.strip()
        ):
            raise ValueError("Solicitud inválida")
        firma = json.dumps(
            [
                receptor_grupo,
                cantidad,
                paciente_id,
                establecimiento_deis,
                tipo_identificador,
                componente,
            ]
        )
        with self.transaccion(pedido=request_id) as (db, t):
            previa = db.execute(
                "SELECT * FROM solicitudes WHERE request_id=?", (request_id,)
            ).fetchone()
            if previa:
                if firma != previa["firma"]:
                    return {
                        "estado": "conflicto",
                        "motivo": "request_id reutilizado con otros datos",
                    }
                original = json.loads(previa["respuesta"])
                if original["estado"] == "reservada":
                    activas = [
                        r["unidad_id"]
                        for r in db.execute(
                            "SELECT unidad_id FROM unidades WHERE request_id=? AND estado='reservada' ORDER BY unidad_id",
                            (request_id,),
                        )
                    ]
                    if len(activas) != cantidad:
                        return {
                            "request_id": request_id,
                            "repetida": True,
                            "estado": "no_vigente",
                            "motivo": "La reserva original ya no está íntegramente activa",
                            "unidades": activas,
                            "original": original,
                        }
                return dict(original, repetida=True)
            opciones = seleccionar(db, receptor_grupo, cantidad)
            faltan = max(0, cantidad - len(opciones))
            elegidas = [] if faltan else opciones[:cantidad]
            for u in elegidas:
                cambiar(db, t, u, "reservada", "solicitud", request_id)
            r = {
                "request_id": request_id,
                "estado": "rechazada" if faltan else "reservada",
                "repetida": False,
                "solicitadas": cantidad,
                "reservadas": len(elegidas),
                "compatibles": len(opciones),
                "faltan": faltan,
                "unidades": [u["unidad_id"] for u in elegidas],
                "procesada": t.isoformat(),
            }
            if faltan:
                r["motivo"] = (
                    "sin unidades compatibles"
                    if not opciones
                    else "stock compatible insuficiente"
                )
            db.execute(
                "INSERT INTO solicitudes(request_id,firma,respuesta) VALUES(?,?,?)",
                (request_id, firma, json.dumps(r)),
            )
            return r

    def accion(self, uid, accion, request_id=None):
        with self.transaccion() as (db, t):
            u = db.execute(
                "SELECT * FROM unidades WHERE unidad_id=?", (uid,)
            ).fetchone()
            if not u:
                return {"estado": "inexistente"}
            nuevo = {"transfundir": "transfundida", "baja": "descartada"}.get(accion)
            if nuevo not in CAMBIOS.get(u["estado"], set()):
                return {"estado": "rechazada", "estado_actual": u["estado"]}
            if nuevo == "transfundida" and (
                not request_id or request_id != u["request_id"]
            ):
                return {
                    "estado": "rechazada",
                    "motivo": "Falta la solicitud vigente o no corresponde a la unidad",
                }
            cambiar(db, t, u, nuevo, accion)
            return {"estado": nuevo}

    def investigar(self, uid, responsable, causa, medida):
        if not all(v.strip() for v in (responsable, causa, medida)):
            raise ValueError("Revisión incompleta")
        with self.transaccion() as (db, t):
            n = db.execute(
                """INSERT INTO revisiones SELECT unidad_id,?,?,?,? FROM incidentes WHERE unidad_id=? ON CONFLICT(unidad_id) DO NOTHING""",
                (responsable, causa, medida, t.isoformat(), uid),
            ).rowcount
            return {"registrada": bool(n)}

    def confirmar(self, uid, responsable):
        if not responsable.strip():
            raise ValueError("Falta responsable")
        with self.transaccion() as (db, t):
            n = db.execute(
                "UPDATE incidentes SET eliminado_por=?, eliminado_en=? WHERE unidad_id=? AND eliminado_en IS NULL",
                (responsable, t.isoformat(), uid),
            ).rowcount
            return {"confirmada": bool(n)}

    def consultar(self, seccion):
        consultas = {
            "historial": "SELECT rowid AS evento,unidad_id,instante,anterior,nuevo,motivo,request_id FROM historial ORDER BY rowid",
            "unidades": "SELECT * FROM unidades ORDER BY unidad_id",
            "incidentes": "SELECT i.*,u.grupo,u.componente,u.vence,'vencimiento' AS causa  ,r.responsable,r.causa AS causa_investigada,r.medida,r.instante AS revisada_en FROM incidentes i JOIN unidades u USING(unidad_id) LEFT JOIN revisiones r USING(unidad_id) ORDER BY i.unidad_id",
        }
        with self.transaccion() as (db, _t):
            return [dict(r) for r in db.execute(consultas[seccion])]

    def alertas(self):
        with self.transaccion() as (db, t):
            from alertas import sincronizar

            resumen = sincronizar(db, t)
            stock = Counter()
            proximas = []
            expiran = Counter()
            for u in db.execute(
                "SELECT * FROM unidades WHERE estado IN ('disponible','reservada')"
            ):
                dias = (date.fromisoformat(u["vence"]) - t.date()).days
                if u["componente"] == GR and u["estado"] == "disponible":
                    stock[u["grupo"]] += 1
                    if dias < 7:
                        expiran[u["grupo"]] += 1
                if dias <= CONFIG["alerta_vencimiento_dias"][u["componente"]]:
                    aviso = (
                        "vence hoy"
                        if not dias
                        else "vence en 1 día"
                        if dias == 1
                        else f"vence en {dias} días"
                    )
                    proximas.append(dict(u, aviso=aviso, dias=dias))
            plan = {
                g: {
                    "disponibles": stock[g],
                    "minimo": m,
                    "bajo": stock[g] < m,
                    "vencen_en_semana": expiran[g],
                    "pedir": max(0, m - stock[g] + expiran[g]),
                }
                for g, m in MINIMO.items()
            }
            pendientes = db.execute(
                "SELECT count(*) AS n FROM incidentes WHERE eliminado_en IS NULL"
            ).fetchone()["n"]
            return {
                "fecha": t.isoformat(),
                "grupos": plan,
                "gestion": resumen["indicadores"],
                "por_vencer": sorted(proximas, key=lambda u: u["dias"]),
                "incidentes_pendientes": pendientes,
                "sin_investigar": db.execute(
                    "SELECT count(*) AS n FROM incidentes WHERE unidad_id NOT IN (SELECT unidad_id FROM revisiones)"
                ).fetchone()["n"],
                "rechazos_del_dia": self._rechazos(db, t),
            }

    @staticmethod
    def _rechazos(db, t):
        alertas = []
        for fila in db.execute("SELECT * FROM solicitudes ORDER BY rowid"):
            r = json.loads(fila["respuesta"])
            if (
                r["estado"] == "rechazada"
                and r["procesada"][:10] == t.date().isoformat()
            ):
                grupo, n, *_ = json.loads(fila["firma"])
                alertas.append(
                    {
                        "request_id": fila["request_id"],
                        "grupo": grupo,
                        "cantidad": n,
                        "disponibles_compatibles_al_solicitar": r["compatibles"],
                        "reservadas": len(r["unidades"]),
                        "faltan_al_solicitar": r["faltan"],
                        "hora": r["procesada"],
                    }
                )
        return alertas

    def convocar(self, grupo):
        if grupo not in MINIMO:
            raise ValueError("Grupo inválido")
        with self.transaccion() as (db, t):
            disponibles = db.execute(
                "SELECT count(*) AS n FROM unidades WHERE componente=? AND grupo=? AND estado='disponible'",
                (GR, grupo),
            ).fetchone()["n"]
            if disponibles >= MINIMO[grupo]:
                return []
            limite = (t.date() - timedelta(days=90)).isoformat()
            aportes = {
                r["donante_id"]: r["ultima"]
                for r in db.execute(
                    "SELECT donante_id,max(fecha) AS ultima FROM aportes GROUP BY donante_id"
                )
            }
            elegibles = []
            for d in filas("donantes.csv"):
                ultima = max(
                    d["fecha_ultima_donacion"], aportes.get(d["donante_id"], "")
                )
                if d["grupo"] == grupo and d["diferido"] == "no" and ultima <= limite:
                    elegibles.append(dict(d, fecha_ultima_donacion=ultima))
            return sorted(
                elegibles, key=lambda d: (d["fecha_ultima_donacion"], d["donante_id"])
            )

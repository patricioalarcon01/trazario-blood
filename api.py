import logging
import os
import sqlite3
from contextlib import asynccontextmanager
from datetime import date, datetime
from threading import Event, Thread
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from alertas import bandeja, demostracion
from banco import GR, REF, Banco
from evaluacion import instalar_evaluacion
from gestion import apoyo, impacto, indicadores
from intercambio import instalar, orden
from persistencia import es_pg
from planificacion import proyectar


class Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Donacion(Modelo):
    unidad_id: str = Field(min_length=1)
    grupo: str
    componente: Literal["globulos_rojos", "plaquetas", "plasma"]
    fecha_extraccion: date
    donante_id: str | None = None
    din: str | None = None
    producto: str | None = None


class Pedido(Modelo):
    request_id: str = Field(min_length=1)
    paciente_id: str = Field(min_length=1)
    receptor_grupo: str
    cantidad: int = Field(gt=0, strict=True)
    componente: Literal["globulos_rojos"] = GR
    establecimiento_deis: int = 999003
    tipo_identificador: int = 7
    fecha_hora: datetime | None = None


class Escenario(Modelo):
    demanda_semanal: dict[str, int] = Field(strict=True)
    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        json_schema_extra={
            "example": {
                "demanda_semanal": {
                    "O-": 4,
                    "O+": 10,
                    "A+": 6,
                    "A-": 2,
                    "B+": 3,
                    "B-": 2,
                    "AB+": 1,
                    "AB-": 1,
                }
            }
        },
    )


class GestionAlerta(Modelo):
    responsable: str = Field(min_length=1, max_length=80)
    nota: str = Field(min_length=1, max_length=300)
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "responsable": "TM-1",
                "nota": "Revisión registrada en el ejercicio",
            }
        }
    )


class Confirmacion(Modelo):
    responsable: str = Field(min_length=1)


class Revision(Confirmacion):
    causa: str = Field(min_length=1)
    medida: str = Field(min_length=1)


def crear(banco=None):
    @asynccontextmanager
    async def vida(app):
        b = banco or Banco(
            os.getenv("BANCO_DB", "banco.sqlite"),
            datetime.now if os.getenv("RELOJ") == "real" else lambda: REF,
        )
        app.state.banco = b
        detener = Event()

        def vigilar():
            while not detener.wait(60):
                try:
                    b.alertas()
                except sqlite3.OperationalError:
                    logging.getLogger(__name__).exception(
                        "Revisión pospuesta hasta el siguiente ciclo"
                    )

        hilo = Thread(target=vigilar, daemon=True)
        hilo.start()
        try:
            yield
        finally:
            detener.set()
            hilo.join()

    app = FastAPI(
        title="Trazario Blood • Desafío UC",
        version="4.0",
        lifespan=vida,
        description="**Para revisar la pauta**, abre Evaluación UC y pulsa **Try it out → Execute**. Las cuatro consultas de Evaluación UC son independientes y repetibles. Los POST operativos guardan cambios. Planificación solo simula demanda. Solo datos ficticios. Fecha de referencia 16-12-2026.",
    )

    instalar_evaluacion(app)
    tag = ["5 · Control de gestión"]

    @app.get(
        "/indicadores",
        tags=tag,
        summary="Medir servicio, vencimientos y uso de O− en la base activa",
    )
    def metricas():
        return indicadores(app.state.banco)

    @app.get(
        "/evaluacion/impacto",
        tags=tag,
        summary="Repetir el día UC con una unidad adicional · aislado",
    )
    def comparar(grupo: str = "O-", extra: int = Query(1, ge=0, le=100)):
        return impacto(grupo, extra)

    @app.get(
        "/evaluacion/apoyo",
        tags=tag,
        summary="Estimar apoyo entre dos sedes ficticias · aislado",
    )
    def red(
        pedido: int = Query(30, ge=1),
        local: int = Query(12, ge=0),
        externo: int = Query(20, ge=0),
        minimo_externo: int = Query(10, ge=0),
    ):
        return apoyo(pedido, local, externo, minimo_externo)

    @app.exception_handler(sqlite3.OperationalError)
    async def ocupado(request: Request, exc: sqlite3.OperationalError):
        return JSONResponse(
            {
                "detail": "Persistencia no disponible. Reintenta con el mismo identificador."
            },
            status_code=503,
        )

    @app.get("/salud", summary="Comprobar conexión y motor activo")
    def salud():
        b = app.state.banco
        with b.transaccion() as (db, t):
            db.execute("SELECT 1").fetchone()
            return {
                "estado": "ok",
                "motor": "PostgreSQL" if es_pg(b.ruta) else "SQLite",
                "reloj": t.isoformat(),
            }

    @app.post(
        "/planificacion",
        summary="Simular siete días de demanda por grupo",
        description="Ejemplo hipotético editable. No reserva ni genera compras. Los grupos omitidos usan demanda cero.",
        tags=["4 · Planificación semanal"],
    )
    def planificar(escenario: Escenario):
        return proyectar(app.state.banco, escenario.demanda_semanal)

    @app.exception_handler(ValueError)
    async def invalido(request: Request, exc: ValueError):
        return JSONResponse({"detail": str(exc)}, status_code=422)

    @app.post("/donaciones", status_code=201)
    def donar(d: Donacion):
        try:
            return app.state.banco.donar(**d.model_dump(mode="json"))
        except sqlite3.IntegrityError:
            raise HTTPException(409, "Unidad o identificación ISBT ya registrada")

    @app.post("/solicitudes")
    def solicitar(p: Pedido):
        r = app.state.banco.pedir(**p.model_dump())
        return JSONResponse(r, status_code=200 if r["estado"] == "reservada" else 409)

    @app.post("/unidades/{uid}/{accion}")
    def accion_unidad(
        uid: str, accion: Literal["transfundir", "baja"], request_id: str | None = None
    ):
        r = app.state.banco.accion(uid, accion, request_id)
        return JSONResponse(
            r, status_code={"inexistente": 404, "rechazada": 409}.get(r["estado"], 200)
        )

    @app.get("/alertas")
    def alertas():
        return app.state.banco.alertas()

    @app.get("/donantes/{grupo}")
    def donantes(grupo: str):
        return app.state.banco.convocar(grupo)

    @app.post("/incidentes/{uid}/investigar")
    def investigar(uid: str, revision: Revision):
        r = app.state.banco.investigar(uid, **revision.model_dump())
        return JSONResponse(r, status_code=200 if r["registrada"] else 409)

    @app.post("/incidentes/{uid}/confirmar")
    def confirmar(uid: str, c: Confirmacion):
        r = app.state.banco.confirmar(uid, c.responsable)
        return JSONResponse(r, status_code=200 if r["confirmada"] else 409)

    @app.get("/unidades")
    def unidades():
        return app.state.banco.consultar("unidades")

    @app.get("/historial")
    def historial():
        return app.state.banco.consultar("historial")

    @app.get("/incidentes")
    def incidentes():
        return app.state.banco.consultar("incidentes")

    tag_alertas = ["6 · Gestión de alertas"]

    @app.get(
        "/evaluacion/alertas",
        tags=tag_alertas,
        summary="Demostración aislada · apertura, atención, escalamiento y cierre",
    )
    def ejemplo_alertas():
        return demostracion()

    @app.get(
        "/alertas/bandeja",
        tags=tag_alertas,
        summary="Revisar prioridades, responsables, plazos, indicadores e historial",
    )
    def revisar_alertas():
        return bandeja(app.state.banco)

    @app.put(
        "/alertas/demanda",
        tags=tag_alertas,
        summary="Reemplazar el supuesto de demanda semanal para las alertas",
        description="Guarda el escenario. Los grupos omitidos tienen demanda cero. Para restablecer usa demanda_semanal vacía.",
    )
    def ajustar(escenario: Escenario):
        return bandeja(app.state.banco, demanda=escenario.demanda_semanal)

    @app.put(
        "/alertas/{uid}/{accion}",
        tags=tag_alertas,
        summary="Atender o resolver un aviso de la bandeja activa",
        description="Copia el id desde la bandeja. Solo el responsable asignado puede resolver rechazos y liberaciones. Las demás causas se cierran automáticamente.",
    )
    def gestionar(
        uid: str, accion: Literal["atender", "resolver"], datos: GestionAlerta
    ):
        try:
            r = bandeja(
                app.state.banco, operacion=(uid, accion, datos.responsable, datos.nota)
            )
        except KeyError:
            raise HTTPException(404, "No se encontró el aviso")
        except ValueError as e:
            raise HTTPException(409, str(e))
        return next(a for a in r["alertas"] if a["id"] == uid)

    instalar(app)
    documentar(app)
    return app


def documentar(app):
    """Ejemplos precargados sin cambiar la validación ni los valores de negocio."""
    paths = app.openapi()["paths"]
    paths["/planificacion"]["post"]["requestBody"]["content"]["application/json"][
        "example"
    ] = Escenario.model_json_schema()["example"]
    op = paths["/alertas/{uid}/{accion}"]["put"]
    for par in op["parameters"]:
        par["example"] = "stock:O-:1" if par["name"] == "uid" else "atender"
    op["requestBody"]["content"]["application/json"]["example"] = (
        GestionAlerta.model_json_schema()["example"]
    )
    paths["/alertas/demanda"]["put"]["requestBody"]["content"]["application/json"][
        "example"
    ] = Escenario.model_json_schema()["example"]
    ejemplos = {
        "/donaciones": (
            "Registrar glóbulos rojos · CA4",
            "Vence el 17-12-2026. Para otra donación cambia unidad_id. DIN y producto son opcionales y deben venir juntos.",
            {
                "unidad_id": "UC-DEMO-GR",
                "grupo": "O+",
                "componente": "globulos_rojos",
                "fecha_extraccion": "2026-11-05",
            },
        ),
        "/solicitudes": (
            "Reservar glóbulos rojos · CA5",
            "Ejecuta dos veces sin cambios para verificar repetida=true. La primera reserva requiere stock compatible.",
            {
                "request_id": "UC-DEMO-R",
                "paciente_id": "PAC-900",
                "receptor_grupo": "O+",
                "cantidad": 1,
            },
        ),
        "/incidentes/{uid}/investigar": (
            "Registrar una investigación",
            "Ejemplo ficticio para U-1105. Solo admite una investigación por incidente.",
            {
                "responsable": "TM de prueba",
                "causa": "Ejemplo simulado de baja rotación",
                "medida": "Revisar diariamente las unidades próximas a vencer",
            },
        ),
        "/incidentes/{uid}/confirmar": (
            "Confirmar eliminación física simulada",
            "Registra la confirmación una sola vez para el incidente seleccionado.",
            {"responsable": "TM de prueba"},
        ),
        "/intercambio/reservas": (
            "Reservar mediante ServiceRequest",
            "Ejemplo FHIR R4. Requiere stock compatible. Devuelve un Bundle o un OperationOutcome.",
            orden("UC-FHIR-01", "PAC-901", "A+", 1),
        ),
    }
    for ruta, (nombre, detalle, valor) in ejemplos.items():
        op = paths[ruta]["post"]
        op.update(summary=nombre, description=detalle)
        media = next(iter(op["requestBody"]["content"].values()))
        media["example"] = valor
        op["responses"]["409"] = {
            "description": "Conflicto de ID, incidente ya registrado o stock insuficiente. Revisa el detalle de la respuesta."
        }
        for par in op.get("parameters", []):
            if par["name"] == "uid":
                par["example"] = "U-1105"
    for ruta, valor in [
        ("/donantes/{grupo}", "O-"),
        ("/intercambio/solicitudes/{rid}", "UC-FHIR-01"),
    ]:
        paths[ruta]["get"]["parameters"][0]["example"] = valor
    paths["/intercambio/solicitudes/{rid}"]["get"]["description"] = (
        "Ejecuta primero la reserva FHIR de ejemplo."
    )
    for ruta, operaciones in paths.items():
        for op in operaciones.values():
            if "tags" not in op:
                op["tags"] = ["2 · Banco de sangre · Base activa"]
            if ruta.startswith("/intercambio"):
                op["tags"] = ["3 · HL7 FHIR R4 · Base activa"]


app = crear()

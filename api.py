import logging
import os
import sqlite3
from contextlib import asynccontextmanager
from datetime import date, datetime
from threading import Event, Thread
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from banco import GR, REF, Banco
from evaluacion import instalar_evaluacion
from intercambio import instalar, orden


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
        version="2.2",
        lifespan=vida,
        description="**Para revisar la pauta**, abre Evaluación UC y pulsa **Try it out → Execute**. Las cuatro consultas son independientes y repetibles. Los POST de los demás apartados sí guardan cambios. Solo datos ficticios. Fecha de referencia 16-12-2026.",
    )

    instalar_evaluacion(app)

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

    instalar(app)
    documentar(app)
    return app


def documentar(app):
    """Ejemplos precargados sin cambiar la validación ni los valores de negocio."""
    paths = app.openapi()["paths"]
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

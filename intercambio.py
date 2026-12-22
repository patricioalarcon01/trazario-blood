"""Adaptador local de intercambio HL7 FHIR R4. No implementa un servidor FHIR general."""

import json
import os
from functools import lru_cache
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5
from zipfile import ZipFile

from fastapi import Body
from fastapi.responses import JSONResponse
from jsonschema import Draft6Validator

from banco import CENTROS, GR, MINIMO
from identificacion import validar_gln

BASE = "https://trazario.example/uc"
LOINC = "http://loinc.org"
MIME = "application/fhir+json"
EJEMPLO = Path(__file__).parent / "ejemplos" / "solicitud.json"


@lru_cache
def esquema():
    with ZipFile(Path(__file__).parent / "esquema" / "fhir.schema.json.zip") as z:
        return json.loads(z.read("fhir.schema.json"))


@lru_cache
def validador(tipo):
    if tipo not in esquema()["definitions"]:
        raise ValueError("Recurso desconocido")
    return Draft6Validator(
        {"definitions": esquema()["definitions"], "$ref": "#/definitions/" + tipo}
    )


def validar(r):
    v = validador(r["resourceType"])
    error = next(v.iter_errors(r), None)
    if error:
        raise ValueError("Estructura R4 inválida en " + error.json_path)


def ident(tipo, valor):
    return {"system": BASE + "/id/" + tipo, "value": str(valor)}


def concepto(sistema, codigo):
    return {"coding": [{"system": sistema, "code": codigo}]}


def ext(nombre, tipo, valor):
    return {"url": BASE + "/StructureDefinition/" + nombre, "value" + tipo: valor}


def uid(tipo, clave):
    return str(uuid5(NAMESPACE_URL, f"{BASE}/{tipo}/{clave}"))


def ref(tipo, clave):
    return {"reference": "urn:uuid:" + uid(tipo, clave)}


def recurso(tipo, clave, **kw):
    return {"resourceType": tipo, "id": uid(tipo, clave), **kw}


def bundle(items):
    return {
        "resourceType": "Bundle",
        "type": "collection",
        "entry": [{"fullUrl": "urn:uuid:" + r["id"], "resource": r} for r in items],
    }


def centro():
    ids = [ident("deis-ficticio", 999003)]
    if gln := os.getenv("CENTRO_GLN"):
        ids.append({"system": "https://www.gs1.org/gln", "value": validar_gln(gln)})
    return recurso(
        "Organization", 999003, identifier=ids, name=CENTROS[999003]["nombre"]
    )


def unidad(u, solicitud=None):
    ids = [ident("unidad", u["unidad_id"])]
    if u["din"]:
        ids.append(ident("isbt128-din-producto", u["din"] + "/" + u["producto"]))
    r = recurso(
        "BiologicallyDerivedProduct",
        u["unidad_id"],
        identifier=ids,
        productCode=concepto(BASE + "/componente", u["componente"]),
        status="available" if u["estado"] == "disponible" else "unavailable",
        quantity=1,
        collection={"collectedDateTime": u["fecha_extraccion"]},
        extension=[
            ext("grupo", "String", u["grupo"]),
            ext("vence", "Date", u["vence"]),
            ext("estado", "String", u["estado"]),
        ],
    )
    if solicitud and u["request_id"] == solicitud:
        r["request"] = [ref("ServiceRequest", solicitud)]
    return r


def orden(rid, paciente, grupo, n):
    return {
        "resourceType": "ServiceRequest",
        "identifier": [ident("solicitud", rid)],
        "status": "active",
        "intent": "order",
        "subject": {"identifier": ident("historia", paciente), "type": "Patient"},
        "requester": {
            "identifier": ident("deis-ficticio", 999003),
            "type": "Organization",
        },
        "code": concepto(BASE + "/componente", GR),
        "quantityQuantity": {"value": n, "unit": "unidad"},
        "extension": [ext("grupo", "String", grupo)],
    }


def leer(r):
    if r.get("resourceType") != "ServiceRequest":
        raise ValueError("Se requiere ServiceRequest")
    validar(r)
    try:
        rid = r["identifier"][0]["value"]
        paciente = r["subject"]["identifier"]["value"]
        grupo = r["extension"][0]["valueString"]
        n = r["quantityQuantity"]["value"]
        if (
            not all(
                isinstance(x, str) and x.strip() == x and x
                for x in (rid, paciente, grupo)
            )
            or grupo not in MINIMO
            or type(n) != int
            or not 1 <= n <= 2147483647
        ):
            raise ValueError("Datos de reserva inválidos")
        if r != orden(rid, paciente, grupo, n):
            raise ValueError(
                "Fuera del contrato UC. Revisar ejemplo, identificadores y campos adicionales"
            )
        return rid, grupo, n, paciente
    except (KeyError, IndexError, TypeError):
        raise ValueError("Faltan campos del contrato UC") from None


def panel(rid, paciente, grupo):
    # Información declarada, sin atribuir una medición a un laboratorio.
    return recurso(
        "Observation",
        rid,
        status="unknown",
        subject=ref("Patient", paciente),
        code=concepto(LOINC, "34530-6"),
        component=[
            {"code": concepto(LOINC, "883-9"), "valueString": grupo[:-1]},
            {
                "code": concepto(LOINC, "10331-7"),
                "valueString": "positivo" if grupo[-1] == "+" else "negativo",
            },
        ],
        note=[
            {
                "text": "Grupo declarado en la solicitud ficticia. Sin evidencia de examen ni validación de laboratorio."
            }
        ],
    )


SQL = "SELECT u.*, e.din, e.producto FROM unidades u LEFT JOIN etiquetas e USING(unidad_id)"


def exportar(b, rid=None):
    with b.transaccion() as (db, _t):
        items = [centro()]
        if rid is None:
            for u in db.execute(SQL + " ORDER BY u.unidad_id"):
                items.append(unidad(u))
            for i in db.execute("SELECT * FROM incidentes ORDER BY unidad_id"):
                items.append(
                    recurso(
                        "DetectedIssue",
                        i["unidad_id"],
                        status="final",
                        code={"text": "Vencimiento de hemocomponente"},
                        identifiedDateTime=i["deteccion"][:10],
                        implicated=[ref("BiologicallyDerivedProduct", i["unidad_id"])],
                        detail="Eliminación física "
                        + ("confirmada" if i["eliminado_en"] else "pendiente"),
                    )
                )
        else:
            row = db.execute(
                "SELECT * FROM solicitudes WHERE request_id=?", (rid,)
            ).fetchone()
            if not row:
                return None
            grupo, n, paciente, deis, _, _ = json.loads(row["firma"])
            resultado = json.loads(row["respuesta"])
            datos = orden(rid, paciente, grupo, n)
            datos.update(
                id=uid("ServiceRequest", rid),
                subject=ref("Patient", paciente),
                requester=ref("Organization", deis),
                supportingInfo=[ref("Observation", rid)],
                status="unknown",
                note=[
                    {
                        "text": "Resultado original de la reserva: "
                        + resultado["estado"]
                        + ". Consultar estado actual de cada unidad."
                    }
                ],
            )
            datos["extension"].append(
                ext("resultado-inicial", "String", resultado["estado"])
            )
            datos["extension"].append(
                ext("deficit-inicial", "Integer", resultado["faltan"])
            )
            items.extend(
                [
                    recurso(
                        "Patient", paciente, identifier=[ident("historia", paciente)]
                    ),
                    panel(rid, paciente, grupo),
                    datos,
                ]
            )
            for clave in resultado["unidades"]:
                items.append(
                    unidad(
                        db.execute(SQL + " WHERE u.unidad_id=?", (clave,)).fetchone(),
                        rid,
                    )
                )
        return bundle(items)


def respuesta(r, status=200):
    return JSONResponse(r, status_code=status, media_type=MIME)


def problema(texto, status, codigo):
    return respuesta(
        {
            "resourceType": "OperationOutcome",
            "issue": [{"severity": "error", "code": codigo, "diagnostics": texto}],
        },
        status,
    )


CUERPO = Body(media_type=MIME, examples=[orden("DEMO-01", "PAC-1", "A+", 1)])


def instalar(app):
    if gln := os.getenv("CENTRO_GLN"):
        validar_gln(gln)

    @app.get("/intercambio/inventario", tags=["HL7 FHIR R4"])
    def inventario():
        return respuesta(exportar(app.state.banco))

    @app.get("/intercambio/solicitudes/{rid}", tags=["HL7 FHIR R4"])
    def consultar(rid: str):
        r = exportar(app.state.banco, rid)
        return (
            respuesta(r) if r else problema("Solicitud inexistente", 404, "not-found")
        )

    @app.post("/intercambio/reservas", tags=["HL7 FHIR R4"])
    def reservar(
        payload: dict = CUERPO,
    ):
        try:
            args = leer(payload)
            resultado = app.state.banco.pedir(*args)
        except ValueError as e:
            return problema(str(e), 422, "invalid")
        if resultado["estado"] != "reservada":
            return problema(
                resultado["motivo"]
                + (
                    f" | solicitadas: {args[2]} | disponibles compatibles: {resultado['compatibles']} | déficit: {resultado['faltan']} | reservadas: {len(resultado['unidades'])}"
                    if "faltan" in resultado
                    else ""
                ),
                409,
                "conflict",
            )
        return respuesta(exportar(app.state.banco, args[0]))

"""Defensa UC. Simulación HTTP con SQLite aislada y datos ficticios."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from api import crear
from banco import GR, Banco
from intercambio import orden, validar


def escenario(ruta):
    b = Banco(ruta, cargar=False)
    for i in range(12):
        b.donar(
            unidad_id=f"UC-{i:02}",
            grupo="O-",
            componente=GR,
            fecha_extraccion="2026-12-15",
        )
    return b


def recorrido(ruta):
    p = {
        "request_id": "R30",
        "receptor_grupo": "O-",
        "paciente_id": "P1",
        "cantidad": 30,
    }
    with TestClient(crear(escenario(ruta))) as c:
        antes = c.get("/unidades").json()
        historial = c.get("/historial").json()
        r = c.post("/solicitudes", json=p)
        assert r.status_code == 409
        j = r.json()
        assert (j["solicitadas"], j["reservadas"]) == (30, 0)
        assert (j["estado"], j["compatibles"], j["faltan"], j["unidades"]) == (
            "rechazada",
            12,
            18,
            [],
        )
        repetida = c.post("/solicitudes", json=p)
        assert repetida.status_code == 409 and repetida.json() == dict(j, repetida=True)
        conflicto = c.post("/solicitudes", json=dict(p, cantidad=12))
        assert (
            conflicto.status_code == 409 and conflicto.json()["estado"] == "conflicto"
        )
        assert c.get("/unidades").json() == antes
        assert c.get("/historial").json() == historial
        a = c.get("/alertas").json()
        g = a["grupos"]["O-"]
        assert g["disponibles"] == 12 and not g["bajo"]
        assert (
            len(a["rechazos_del_dia"]) == 1
            and a["rechazos_del_dia"][0]["faltan_al_solicitar"] == 18
        )
        assert c.get("/donantes/O-").json() == []
        nuevo = c.post("/solicitudes", json=dict(p, request_id="R12", cantidad=12))
        assert nuevo.status_code == 200 and len(set(nuevo.json()["unidades"])) == 12
        fin = c.get("/alertas").json()["grupos"]["O-"]
        assert fin["disponibles"] == 0 and fin["bajo"]
        assert c.get("/donantes/O-").json()
        return {
            "pedido": p,
            "http": r.status_code,
            "respuesta": j,
            "reintento": repetida.json(),
            "cambio_con_mismo_id": conflicto.json(),
            "stock_tras_rechazo": g,
            "rechazos_del_dia": a["rechazos_del_dia"],
            "nuevo_pedido_explicito": nuevo.json(),
            "stock_tras_nuevo_pedido": fin,
        }


def test_defensa_http(tmp_path):
    recorrido(tmp_path / "http.db")


def test_defensa_fhir(tmp_path):
    with TestClient(crear(escenario(tmp_path / "fhir.db"))) as c:
        r = c.post("/intercambio/reservas", json=orden("R30", "P1", "O-", 30))
        assert r.status_code == 409
        validar(r.json())
        assert r.json()["resourceType"] == "OperationOutcome"
        assert (
            "solicitadas: 30 | disponibles compatibles: 12 | déficit: 18 | reservadas: 0"
            in r.json()["issue"][0]["diagnostics"]
        )
        assert c.get("/alertas").json()["grupos"]["O-"]["disponibles"] == 12


if __name__ == "__main__":
    with TemporaryDirectory() as d:
        print(json.dumps(recorrido(Path(d) / "demo.db"), ensure_ascii=False, indent=2))

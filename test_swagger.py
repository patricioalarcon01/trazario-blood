import pytest
from fastapi.testclient import TestClient

from api import crear
from banco import Banco
from demo import simular


@pytest.mark.parametrize("procesado", [False, True])
def test_cuerpos_de_swagger(tmp_path, procesado):
    ruta = tmp_path / "api.db"
    if procesado:
        simular(ruta)
    with TestClient(crear(Banco(ruta))) as c:
        paths = c.get("/openapi.json").json()["paths"]
        respuestas = {}
        for ruta, ops in paths.items():
            op = ops.get("post", {})
            if "requestBody" not in op:
                continue
            url = ruta
            for p in op.get("parameters", []):
                if p["in"] == "path":
                    url = url.replace("{" + p["name"] + "}", p["example"])
            tipo, media = next(iter(op["requestBody"]["content"].items()))
            r = c.post(url, json=media["example"], headers={"Content-Type": tipo})
            respuestas[ruta] = r.status_code
        assert respuestas == {
            "/planificacion": 200,
            "/donaciones": 201,
            "/solicitudes": 200,
            "/incidentes/{uid}/investigar": 200,
            "/incidentes/{uid}/confirmar": 200,
            "/intercambio/reservas": 200,
        }


def test_guia_sin_mutaciones(tmp_path):
    with TestClient(crear(Banco(tmp_path / "api.db"))) as c:
        antes = c.get("/historial").json()
        for _ in range(2):
            criterios = c.get("/evaluacion/criterios").json()
            assert criterios["aprobados"] == criterios["total"] == 7
            d = c.get("/evaluacion/defensa").json()
            assert [
                d[k]
                for k in (
                    "solicitadas",
                    "disponibles",
                    "faltan",
                    "reservadas",
                    "stock_despues",
                )
            ] == [30, 12, 18, 0, 12]
            assert c.get("/evaluacion/concurrencia").json()["reservas"] == 1
            lote = c.get("/evaluacion/lote").json()
            assert (
                lote["mensajes"] == 40 and sum(lote["pedir_esta_semana"].values()) == 53
            )
        assert c.get("/historial").json() == antes

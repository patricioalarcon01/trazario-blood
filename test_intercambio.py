import json

import pytest
from fastapi.testclient import TestClient

from api import crear
from banco import Banco
from evidencia import comprobar
from intercambio import EJEMPLO, MIME, exportar, orden, validar


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    monkeypatch.delenv("CENTRO_GLN", raising=False)
    with TestClient(crear(Banco(tmp_path / "uc.db"))) as c:
        yield c


def enviar(c, payload):
    return c.post(
        "/intercambio/reservas",
        content=json.dumps(payload),
        headers={"Content-Type": MIME},
    )


def recursos(b, tipo):
    return [e["resource"] for e in b["entry"] if e["resource"]["resourceType"] == tipo]


def test_inventario(cliente):
    r = cliente.get("/intercambio/inventario")
    assert r.headers["content-type"] == MIME
    b = r.json()
    comprobar(b)
    assert len(recursos(b, "DetectedIssue")) == 9
    productos = recursos(b, "BiologicallyDerivedProduct")
    assert len(productos) == 200
    assert sum(p["status"] == "available" for p in productos) == 117
    assert all(len(p["identifier"]) == 1 for p in productos)
    assert len(recursos(b, "Organization")[0]["identifier"]) == 1


def test_reserva_y_reintento_cruzado(cliente):
    s = json.loads(EJEMPLO.read_text(encoding="utf8"))
    r = enviar(cliente, s)
    assert r.status_code == 200
    b = r.json()
    comprobar(b)
    assert len(recursos(b, "BiologicallyDerivedProduct")) == 1
    assert enviar(cliente, s).json() == b
    assert cliente.get("/intercambio/solicitudes/DEMO-01").json() == b
    r = cliente.post(
        "/solicitudes",
        json={
            "request_id": "DEMO-01",
            "paciente_id": "PAC-1",
            "receptor_grupo": "A+",
            "cantidad": 1,
        },
    )
    assert r.json()["repetida"]
    assert (
        sum(e["request_id"] == "DEMO-01" for e in cliente.get("/historial").json()) == 1
    )


@pytest.mark.parametrize("grupo", ["A+", "O-", "B+", "AB-"])
def test_loinc(cliente, grupo):
    b = enviar(cliente, orden("R", "P", grupo, 1)).json()
    if b["resourceType"] == "OperationOutcome":
        b = cliente.get("/intercambio/solicitudes/R").json()
    comprobar(b)
    o = recursos(b, "Observation")[0]
    assert o["status"] == "unknown"
    assert o["code"]["coding"] == [{"system": "http://loinc.org", "code": "34530-6"}]
    assert [
        (c["code"]["coding"][0]["code"], c["valueString"]) for c in o["component"]
    ] == [
        ("883-9", grupo[:-1]),
        ("10331-7", "positivo" if grupo[-1] == "+" else "negativo"),
    ]


@pytest.mark.parametrize(
    "cambio",
    [
        {"doNotPerform": True},
        {"status": "revoked"},
        {"identifier": []},
        {"subject": {}},
        {"quantityQuantity": {"value": 1.5, "unit": "unidad"}},
        {"resourceType": "Patient"},
        {
            "modifierExtension": [
                {"url": "https://example.org/mod", "valueBoolean": True}
            ]
        },
    ],
)
def test_rechaza_antes_de_reservar(cliente, cambio):
    r = enviar(cliente, orden("R", "P", "O+", 1) | cambio)
    assert r.status_code == 422
    validar(r.json())
    assert cliente.get("/intercambio/solicitudes/R").status_code == 404


def test_deficit_fhir(cliente):
    r = enviar(cliente, orden("R", "P", "O-", 30))
    assert r.status_code == 409 and "21" in r.json()["issue"][0]["diagnostics"]
    validar(r.json())
    assert cliente.get("/alertas").json()["grupos"]["O-"]["disponibles"] == 9


def test_isbt(cliente):
    d = {
        "unidad_id": "TEST",
        "componente": "plasma",
        "grupo": "O+",
        "fecha_extraccion": "2026-12-10",
        "din": "X999926000001",
    }
    assert cliente.post("/donaciones", json=d).status_code == 422
    d["producto"] = "E0001V00"
    assert cliente.post("/donaciones", json=d).status_code == 201
    assert (
        cliente.post("/donaciones", json=d | {"unidad_id": "otra"}).status_code == 409
    )
    assert (
        cliente.post(
            "/donaciones", json=d | {"unidad_id": "otra", "producto": "E0001V01"}
        ).status_code
        == 201
    )
    b = cliente.get("/intercambio/inventario").json()
    comprobar(b)
    assert (
        sum(
            len(p["identifier"]) == 2 for p in recursos(b, "BiologicallyDerivedProduct")
        )
        == 2
    )


def test_gln(tmp_path, monkeypatch):
    b = Banco(tmp_path / "test.db", cargar=False)
    monkeypatch.setenv("CENTRO_GLN", "1234567890128")
    assert (
        recursos(exportar(b), "Organization")[0]["identifier"][1]["value"]
        == "1234567890128"
    )
    monkeypatch.setenv("CENTRO_GLN", "1234567890129")
    with pytest.raises(ValueError):
        crear(b)


def test_evidencias():
    for nombre in ("reserva", "inventario"):
        comprobar(
            json.loads(EJEMPLO.with_name(nombre + ".json").read_text(encoding="utf8"))
        )

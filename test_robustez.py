import json
import os
import sqlite3
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

import banco
from api import crear
from banco import GR, REF, Banco
from carga import CASOS, competir
from evidencia import comprobar
from intercambio import EJEMPLO, leer, orden, validador
from planificacion import proyectar


@pytest.fixture
def b(tmp_path):
    return Banco(tmp_path / "caso.db", cargar=False)


def donar(b, uid, dia="2026-12-10"):
    return b.donar(unidad_id=uid, grupo="O-", componente=GR, fecha_extraccion=dia)


@pytest.mark.parametrize("n,stock,mismo", CASOS)
def test_presion(b, n, stock, mismo):
    r = competir(b, n, stock, mismo)
    assert r["doble_asignacion"] == 0 and r["stock_restante"] + r["reservas"] == stock


@pytest.mark.parametrize("fallar_en", [1, 2, 3])
def test_reversion(b, monkeypatch, fallar_en):
    for i in range(3):
        donar(b, str(i))
    previo = b.consultar("historial")
    original = banco.cambiar
    cambios = []

    def interrumpir(*args, **kwargs):
        original(*args, **kwargs)
        cambios.append(True)
        if len(cambios) == fallar_en:
            raise RuntimeError("Fallo simulado después de escribir")

    with monkeypatch.context() as m:
        m.setattr(banco, "cambiar", interrumpir)
        with pytest.raises(RuntimeError, match="Fallo simulado"):
            b.pedir("R", "O-", 3, "P")
    assert b.consultar("historial") == previo
    assert b.alertas()["grupos"]["O-"]["disponibles"] == 3
    r = b.pedir("R", "O-", 3, "P")
    assert not r["repetida"] and len(r["unidades"]) == 3


def test_reinicio_y_vencimiento(b):
    donar(b, "X", "2026-11-04")
    b.pedir("R", "O-", 1, "PAC")
    b2 = Banco(b.ruta, lambda: REF + timedelta(hours=16))
    assert b2.accion("X", "transfundir", "R")["estado_actual"] == "descartada"
    assert len(b2.consultar("incidentes")) == 1
    assert b2.pedir("R", "O-", 1, "PAC")["estado"] == "no_vigente"


def test_reserva_hasta_ultimo_segundo(b):
    donar(b, "Y")
    b.pedir("R", "O-", 1, "PAC")
    b.reloj = lambda: REF + timedelta(seconds=86399)
    assert b.accion("Y", "transfundir", "R")["estado"] == "transfundida"


def test_plan_sin_doble_conteo(b):
    donar(b, "X", "2026-11-04")
    donar(b, "Y")
    p = proyectar(b, {"O-": 1})["grupos"]["O-"]["escenarios"]
    assert p["conservador"] == {"pedir": 9, "demanda": 0, "vencen_sin_uso": 1}
    assert p["esperado"] == {"pedir": 9, "demanda": 1, "vencen_sin_uso": 0}
    assert p["elevado"]["pedir"] == 10
    assert b.alertas()["grupos"]["O-"]["disponibles"] == 2
    b.pedir("R", "O-", 1, "P")
    assert proyectar(b, {})["grupos"]["O-"]["reservadas_excluidas"] == 1


def test_plan_equivale_a_alertas(tmp_path):
    b = Banco(tmp_path / "inventario.db")
    a = b.alertas()
    p = proyectar(b, {})
    for grupo, datos in a["grupos"].items():
        assert (
            p["grupos"][grupo]["escenarios"]["conservador"]["pedir"] == datos["pedir"]
        )


@pytest.mark.parametrize(
    "valor", [{"O-": -1}, {"A+": 1.2}, {"XYZ": 10}, {"B+": True}, {"AB+": 100001}]
)
def test_plan_invalido(b, valor):
    with TestClient(crear(b)) as c:
        assert (
            c.post("/planificacion", json={"demanda_semanal": valor}).status_code == 422
        )


def test_motor_y_error(b, monkeypatch):
    with TestClient(crear(b)) as c:
        assert c.get("/salud").json()["motor"] == (
            "PostgreSQL" if os.getenv("PG_PRUEBAS") else "SQLite"
        )

        def error():
            raise sqlite3.OperationalError("error interno")

        monkeypatch.setattr(b, "alertas", error)
        assert c.get("/alertas").status_code == 503


@pytest.mark.parametrize(
    "cambio", ["rotura", "duplicado", "url", "loinc", "confirmado", "producto", "vacio"]
)
def test_bundle_invalido(cambio):
    d = json.loads(EJEMPLO.with_name("reserva.json").read_text(encoding="utf8"))
    items = d["entry"]
    obs = next(
        e["resource"] for e in items if e["resource"]["resourceType"] == "Observation"
    )
    if cambio == "rotura":
        obs["subject"]["reference"] = "urn:uuid:ausente"
    elif cambio == "duplicado":
        items.append(items[0])
    elif cambio == "url":
        items[0]["resource"]["id"] = "cambio"
    elif cambio == "loinc":
        obs["component"][0]["code"]["coding"][0]["code"] = "000"
    elif cambio == "confirmado":
        obs["status"] = "final"
    elif cambio == "producto":
        items[-1]["resource"]["status"] = "available"
    else:
        d["entry"] = []
    with pytest.raises(ValueError):
        comprobar(d)


def test_errores_de_dominio(b):
    for f in (
        lambda: donar(b, "."),
        lambda: donar(b, "X", "2027-01-01"),
        lambda: b.donar(estado="reservada"),
        lambda: b.confirmar("X", " "),
        lambda: b.investigar("X", " ", "x", "y"),
        lambda: b.convocar("C+"),
        lambda: validador("NoExiste"),
        lambda: leer(orden("R", "P", "O-", 2147483648)),
        lambda: banco.cambiar(
            None, None, {"estado": "descartada"}, "disponible", "invalido"
        ),
    ):
        with pytest.raises(ValueError):
            f()
    assert b.accion("X", "baja")["estado"] == "inexistente"


def test_cli_y_evidencia(tmp_path, monkeypatch, capsys):
    """Ejecuta los puntos de entrada sin sobrescribir evidencias de la entrega."""
    import runpy
    from pathlib import Path

    import intercambio

    destino = tmp_path / "solicitud.json"
    destino.write_bytes(EJEMPLO.read_bytes())
    monkeypatch.setattr(intercambio, "EJEMPLO", destino)
    runpy.run_path(str(Path(__file__).with_name("evidencia.py")), run_name="__main__")
    capsys.readouterr()
    comprobar(json.loads((tmp_path / "inventario.json").read_text(encoding="utf8")))
    runpy.run_path(str(Path(__file__).with_name("demo.py")), run_name="__main__")
    assert json.loads(capsys.readouterr().out)["conteo"]["repetida"] == 5


def test_entrada_contrato():
    from intercambio import validar

    with pytest.raises(ValueError):
        validar({"resourceType": "Patient", "propiedad_ajena": "x"})

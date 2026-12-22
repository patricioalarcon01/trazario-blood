"""Controles adicionales de fallos, reserva y operación continua."""

import sqlite3
from threading import Event

import pytest
from fastapi.testclient import TestClient

import api
from banco import GR, Banco
from gestion import indicadores


def test_revision_se_recupera(tmp_path, monkeypatch, caplog):
    # Dos ciclos controlados. Evita esperar un minuto o manipular el reloj del SO.
    b = Banco(tmp_path / "fallo", cargar=False)
    ciclos = iter([False, False, True])
    fin = Event()

    class Control:
        def wait(self, segundos):
            assert segundos == 60
            return next(ciclos)

        def set(self):
            pass

    def revisar():
        if not fin.is_set():
            fin.set()
            raise sqlite3.OperationalError("ocupada")
        terminado.set()

    terminado = Event()
    monkeypatch.setattr(api, "Event", Control)
    monkeypatch.setattr(b, "alertas", revisar)
    with TestClient(api.crear(b)):
        assert terminado.wait(5)
    assert "Revisión pospuesta" in caplog.text


def test_pg_desconectado(monkeypatch, tmp_path):
    import psycopg

    b = Banco(tmp_path / "desconexion", cargar=False)

    def desconectar(*a, **kw):
        raise psycopg.OperationalError("dato privado")

    monkeypatch.setattr(psycopg, "connect", desconectar)
    b.ruta = "postgresql://ejemplo"
    with TestClient(api.crear(b)) as cliente:
        r = cliente.get("/indicadores")
        assert r.status_code == 503 and "dato privado" not in r.text


@pytest.mark.parametrize("grupo", ["A+", "O+", "O-", "AB-", "A-", "B+", "B-", "AB+"])
def test_saldo_por_grupo(tmp_path, grupo):
    b = Banco(tmp_path / "balance", cargar=False)
    for i in range(3):
        b.donar(
            unidad_id=f"U{i}", grupo=grupo, componente=GR, fecha_extraccion="2026-12-09"
        )
    r = b.pedir("R", grupo, 2, "P")
    assert r["unidades"] == ["U0", "U1"]
    b.accion("U0", "transfundir", "R")
    b.accion("U1", "baja")
    assert b.pedir("R", grupo, 2, "P")["estado"] == "no_vigente"
    assert b.pedir("F", grupo, 2, "P")["faltan"] == 1
    k = indicadores(b)
    assert k["stock_gr"][grupo]["disponibles"] == 1
    assert k["pedidos_unicos"] == 2 and k["sin_asignar"] == 2
    assert [u["estado"] for u in b.consultar("unidades")] == [
        "transfundida",
        "descartada",
        "disponible",
    ]

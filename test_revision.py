"""Pruebas de recorrido completo y casos límite del desafío."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

import pytest
from fastapi.testclient import TestClient

import banco
from api import crear
from banco import GR, REF, Banco
from intercambio import orden, validar


@pytest.fixture
def b(tmp_path):
    return Banco(tmp_path / "caso.db", cargar=False)


def alta(b, uid="X", **kw):
    return b.donar(
        unidad_id=uid, grupo="O-", fecha_extraccion="2026-12-15", componente=GR, **kw
    )


def test_reasignacion(b):
    alta(b)
    b.pedir("A", "O-", 1, "P1")
    b.reloj = lambda: REF + timedelta(hours=24)
    b.pedir("B", "O-", 1, "P2")
    assert b.pedir("A", "O-", 1, "P1")["estado"] == "no_vigente"
    with TestClient(crear(b)) as c:
        ruta = "/unidades/X/transfundir"
        for sufijo in ("", "?request_id=A"):
            assert c.post(ruta + sufijo).status_code == 409
        assert c.post(ruta + "?request_id=B").status_code == 200
        assert c.post(ruta + "?request_id=B").status_code == 409
        r = c.post("/intercambio/reservas", json=orden("A", "P1", "O-", 1))
        assert r.status_code == 409
        validar(r.json())


def test_parcialmente_consumida(b):
    alta(b)
    alta(b, "Y")
    b.pedir("A", "O-", 2, "P")
    b.accion("X", "transfundir", "A")
    r = b.pedir("A", "O-", 2, "P")
    assert r["estado"] == "no_vigente" and r["unidades"] == ["Y"]
    assert b.accion("Y", "baja")["estado"] == "descartada"


def test_reinicio_persistente(b):
    alta(b)
    b.pedir("A", "O-", 1, "P")
    otro = Banco(b.ruta)
    assert otro.pedir("A", "O-", 1, "P")["repetida"]
    assert len(otro.consultar("unidades")) == 1
    assert len(otro.consultar("historial")) == 2


def test_alerta_deficit_aunque_supera_minimo(b):
    for i in range(12):
        alta(b, str(i))
    for _ in range(2):
        b.pedir("R", "O-", 30, "P")
    a = b.alertas()
    assert not a["grupos"]["O-"]["bajo"]
    assert len(a["rechazos_del_dia"]) == 1
    assert a["rechazos_del_dia"][0]["faltan_al_solicitar"] == 18
    b.reloj = lambda: REF + timedelta(days=1)
    assert not b.alertas()["rechazos_del_dia"]


def test_donante_vinculado(b):
    assert "D-10" in [d["donante_id"] for d in b.convocar("O-")]
    alta(b, donante_id="D-10")
    assert "D-10" not in [d["donante_id"] for d in b.convocar("O-")]
    with pytest.raises(ValueError):
        alta(b, "Y", donante_id="D-1")
    assert len(b.consultar("unidades")) == 1


def test_limite_donantes(b, monkeypatch):
    filas = [
        {
            "donante_id": str(dias),
            "grupo": "O-",
            "fecha_ultima_donacion": (REF.date() - timedelta(days=dias)).isoformat(),
            "diferido": "si" if dias == 100 else "no",
        }
        for dias in (89, 90, 91, 100)
    ]
    monkeypatch.setattr(banco, "filas", lambda ruta: filas)
    assert [d["donante_id"] for d in b.convocar("O-")] == ["91", "90"]


def test_investigacion_y_eliminacion_independientes(b):
    b.donar(unidad_id="X", grupo="O-", componente=GR, fecha_extraccion="2026-10-01")
    with TestClient(crear(b)) as c:
        url = "/incidentes/X/investigar"
        r = {
            "responsable": "TM",
            "causa": "Ejemplo ficticio",
            "medida": "Revisar rotación diaria",
        }
        assert c.post(url, json=r).status_code == 200
        assert c.post(url, json=r).status_code == 409
        assert c.get("/incidentes").json()[0]["medida"] == r["medida"]
        assert (
            b.alertas()["sin_investigar"] == 0
            and b.alertas()["incidentes_pendientes"] == 1
        )
        assert b.confirmar("X", "TM")["confirmada"]
        assert b.alertas()["incidentes_pendientes"] == 0


def test_dos_pedidos_multiples(b):
    for i in range(3):
        alta(b, str(i))
    barrera = Barrier(2)

    def pedir(rid):
        barrera.wait(5)
        return b.pedir(rid, "O-", 2, rid)

    with ThreadPoolExecutor(max_workers=2) as ex:
        rr = list(ex.map(pedir, ["R1", "R2"]))
    assert sorted(len(r["unidades"]) for r in rr) == [0, 2]
    assert b.alertas()["grupos"]["O-"]["disponibles"] == 1


@pytest.mark.parametrize("tipo,dias", [(GR, 3), ("plasma", 3), ("plaquetas", 1)])
def test_fronteras_alerta(b, tipo, dias):
    for i in range(2):
        fecha = REF.date() - timedelta(days=banco.VIDA[tipo] - dias - i)
        b.donar(
            unidad_id=str(i),
            grupo="A+",
            componente=tipo,
            fecha_extraccion=fecha.isoformat(),
        )
    assert [u["unidad_id"] for u in b.alertas()["por_vencer"]] == ["0"]


def test_ciclo_real_del_lote(tmp_path):
    import json

    b = Banco(tmp_path / "lote.db")
    with TestClient(crear(b)) as c:
        respuestas = [
            c.post("/solicitudes", json=json.loads(s))
            for s in (banco.DATOS / "solicitudes.jsonl").read_text().splitlines()
        ]
        assert [r.json()["request_id"] for r in respuestas if r.status_code != 200] == [
            "REQ-0031"
        ]
        assert sum(r.json()["repetida"] for r in respuestas) == 5
        assert len(c.get("/alertas").json()["rechazos_del_dia"]) == 1

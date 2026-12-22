import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Barrier

import pytest
from fastapi.testclient import TestClient

from api import crear
from banco import DATOS, GR, REF, VIDA, Banco, compatible
from demo import simular

CA = json.loads((DATOS / "ejemplos_aceptacion.json").read_text(encoding="utf8"))


@pytest.fixture
def b(tmp_path):
    return Banco(tmp_path / "caso.db", cargar=False)


def alta(b, uid="X", grupo="O-", dia="2026-12-01", tipo=GR):
    return b.donar(unidad_id=uid, grupo=grupo, fecha_extraccion=dia, componente=tipo)


def pedir(b, rid="R", grupo="O-", n=1):
    return b.pedir(rid, grupo, n, "PAC")


def preparar(b, caso):
    for u in caso["unidades"]:
        dia = date.fromisoformat(u["vence"]) - timedelta(days=VIDA[GR])
        alta(b, u["unidad_id"], u["grupo"], dia.isoformat())
    return pedir(b, grupo=caso["receptor"])


def test_CA1(b):
    assert preparar(b, CA["CA1"])["unidades"] == [CA["CA1"]["esperado_reserva"]]


def test_CA2(b):
    c = CA["CA2"]
    assert preparar(b, c)["unidades"] == [c["esperado_reserva"]]
    assert pedir(b, "2", "A+")["unidades"] == ["U-301"]
    assert pedir(b, "3", "A+")["unidades"] == [c["queda_para_el_final"]]


def test_CA3(b):
    r = preparar(b, CA["CA3"])
    assert r["estado"] + ": " + r["motivo"] == CA["CA3"]["esperado"]


def test_CA4(b):
    c = CA["CA4"]
    assert alta(b, dia=c["glóbulos_rojos_extraidos"])["vence"] == c["esperado_vence"]
    assert (
        alta(b, "P", "A+", c["plaquetas_extraidas"], "plaquetas")["vence"]
        == c["plaquetas_esperado_vence"]
    )
    assert (
        next(x["aviso"] for x in b.alertas()["por_vencer"] if x["unidad_id"] == "P")
        == c["esperado_alerta_plaquetas_en_fecha_referencia"]
    )


def test_CA5(b):
    alta(b)
    alta(b, "Y")
    c = CA["CA5"]
    respuestas = [pedir(b, c["request_id"]) for _ in range(c["enviada_veces"])]
    assert (
        respuestas[1]["repetida"]
        and respuestas[1]["unidades"] == respuestas[0]["unidades"]
    )
    assert (
        sum(x["nuevo"] == "reservada" for x in b.consultar("historial"))
        == c["esperado_reservas"]
    )


def test_CA6(b):
    u = CA["CA6"]["unidad"].copy()
    u.pop("estado")
    assert b.donar(**u)["vence"] == "2026-12-13"
    assert pedir(b, grupo="O+")["estado"] == "rechazada"
    assert b.consultar("unidades")[0]["estado"] == "descartada"
    assert len(b.consultar("incidentes")) == 1


def test_CA7(b):
    c = CA["CA7"]
    ids = {d["donante_id"] for d in c["donantes"]}
    lista = b.convocar("O-")
    assert [d["donante_id"] for d in lista if d["donante_id"] in ids] == c[
        "esperado_elegibles"
    ]
    assert lista == sorted(lista, key=lambda d: d["fecha_ultima_donacion"])
    assert all(
        d["diferido"] == "no"
        and d["grupo"] == "O-"
        and d["fecha_ultima_donacion"] <= "2026-09-17"
        for d in lista
    )


def test_build_day(b):
    for i in range(12):
        alta(b, str(i))
    r = pedir(b, n=30)
    assert (r["estado"], r["compatibles"], r["faltan"], r["unidades"]) == (
        "rechazada",
        12,
        18,
        [],
    )
    assert b.alertas()["grupos"]["O-"]["disponibles"] == 12
    assert pedir(b, "otra", n=12)["estado"] == "reservada"


@pytest.mark.parametrize("mismo", [False, True])
def test_simultaneas(b, mismo):
    alta(b)
    inicio = Barrier(2)

    def ejecutar(i):
        inicio.wait(timeout=5)
        return pedir(b, "R" if mismo else str(i))

    with ThreadPoolExecutor(max_workers=2) as pool:
        rr = list(pool.map(ejecutar, [1, 2]))
    assert sum(r["estado"] == "rechazada" for r in rr) == int(not mismo)
    assert sum(r["repetida"] for r in rr) == int(mismo)
    assert sum(x["nuevo"] == "reservada" for x in b.consultar("historial")) == 1


def test_24_horas(b):
    alta(b)
    pedir(b)
    b.reloj = lambda: REF + timedelta(hours=23, minutes=59)
    assert b.consultar("unidades")[0]["estado"] == "reservada"
    b.reloj = lambda: REF + timedelta(hours=24)
    assert b.accion("X", "transfundir")["estado"] == "rechazada"
    assert b.consultar("unidades")[0]["estado"] == "disponible"
    assert pedir(b, "2")["unidades"] == ["X"]


def test_vencimiento_prevalece(b):
    alta(b, dia="2026-11-04")
    assert b.alertas()["por_vencer"][0]["dias"] == 0
    assert pedir(b)["estado"] == "reservada"
    b.reloj = lambda: REF + timedelta(days=1)
    assert b.accion("X", "transfundir")["estado_actual"] == "descartada"
    assert b.consultar("incidentes")[0]["estado_previo"] == "reservada"
    assert b.confirmar("X", "TM")["confirmada"]
    assert not b.confirmar("X", "otro")["confirmada"]
    assert b.alertas()["incidentes_pendientes"] == 0


def test_estados(b):
    alta(b)
    assert b.accion("X", "transfundir")["estado"] == "rechazada"
    pedir(b)
    assert b.accion("X", "transfundir", "R")["estado"] == "transfundida"
    assert b.accion("X", "baja")["estado"] == "rechazada"
    alta(b, "Y")
    assert b.accion("Y", "baja")["estado"] == "descartada"
    assert b.accion("Y", "transfundir")["estado"] == "rechazada"


def test_identico_primero(b):
    alta(b, "1", "A+", "2026-12-15")
    alta(b, "2", "O+", "2026-11-05")
    assert pedir(b, grupo="A+")["unidades"] == ["1"]


def test_matriz():
    grupos = ["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"]
    for r, esperado in zip(
        grupos, ["0", "01", "02", "0123", "04", "0145", "0246", "01234567"]
    ):
        assert (
            "".join(str(i) for i, g in enumerate(grupos) if compatible(g, r))
            == esperado
        )


def test_plan_y_plasma(b):
    assert alta(b, "P", tipo="plasma")["vence"] == "2027-12-01"
    for i in range(10):
        alta(b, str(i), dia="2026-11-07" if i == 0 else "2026-12-01")
    a = b.alertas()
    assert not a["grupos"]["O-"]["bajo"] and not b.convocar("O-")
    assert a["grupos"]["O-"]["pedir"] == 1 and len(a["por_vencer"]) == 1
    assert pedir(b, n=11)["estado"] == "rechazada"


def test_lote(tmp_path):
    r = simular(tmp_path / "dia.db")
    assert r["conteo"] == {"reservada": 34, "rechazada": 1, "repetida": 5}
    assert len(r["incidentes"]) == 9 and sum(r["estados"].values()) == 200
    ids = [uid for s in r["detalle"] if not s["repetida"] for uid in s["unidades"]]
    assert len(ids) == len(set(ids)) == 57


def test_api(b):
    with TestClient(crear(b)) as c:
        d = {
            "unidad_id": "A",
            "grupo": "O-",
            "componente": GR,
            "fecha_extraccion": "2026-12-12",
        }
        assert c.post("/donaciones", json=d).status_code == 201
        assert c.post("/donaciones", json=d).status_code == 409
        s = {
            "request_id": "R",
            "paciente_id": "P",
            "cantidad": 1,
            "receptor_grupo": "O-",
        }
        assert c.post("/solicitudes", json=s).json()["unidades"] == ["A"]
        assert c.post("/solicitudes", json=dict(s, cantidad=2)).status_code == 409
        assert c.post("/solicitudes", json=dict(s, cantidad=0)).status_code == 422
        assert (
            c.post("/solicitudes", json=dict(s, establecimiento_deis=123)).status_code
            == 422
        )
        assert c.post("/unidades/A/transfundir?request_id=R").status_code == 200
        for url in [
            "historial",
            "unidades",
            "alertas",
            "donantes/O-",
            "incidentes",
            "openapi.json",
        ]:
            assert c.get("/" + url).status_code == 200

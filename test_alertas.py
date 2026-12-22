from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

import pytest
from fastapi.testclient import TestClient

from alertas import bandeja
from api import crear
from banco import GR, REF, Banco


def aviso(b, uid):
    return next(a for a in bandeja(b)["alertas"] if a["id"] == uid)


def alta(b, uid, fecha="2026-12-15"):
    b.donar(unidad_id=uid, grupo="O-", componente=GR, fecha_extraccion=fecha)


def test_escalamiento(tmp_path):
    reloj = REF
    b = Banco(tmp_path / "tiempo", lambda: reloj, cargar=False)
    b.pedir("R", "O-", 30, "P")
    assert bandeja(b)["indicadores"]["abiertas"] == 9
    reloj += timedelta(minutes=14, seconds=59)
    assert not aviso(b, "rechazo:R:1")["escalada"]
    reloj += timedelta(seconds=1)
    for _ in range(2):
        a = aviso(b, "rechazo:R:1")
        assert a["destino"] == "coordinacion"
        assert [e["accion"] for e in a["historial"]] == ["apertura", "escalada"]
    assert b.alertas()["gestion"]["escaladas_activas"] == 9


def test_recurrencia(tmp_path):
    b = Banco(tmp_path / "recaida", cargar=False)
    assert aviso(b, "stock:O-:1")["prioridad"] == "critica"
    alta(b, "U")
    assert aviso(b, "stock:O-:1")["prioridad"] == "preventiva"
    for i in range(9):
        alta(b, str(i))
    assert aviso(b, "stock:O-:1")["nivel"] == "resuelta"
    b.pedir("R", "O-", 1, "P")
    assert aviso(b, "stock:O-:2")["detalle"]["disponibles"] == 9
    assert bandeja(b)["indicadores"]["resueltas_en_plazo_pct"] == 100


def test_demanda_guardada(tmp_path):
    ruta = tmp_path / "plan"
    b = Banco(ruta, cargar=False)
    for i in range(12):
        alta(b, str(i))
    with TestClient(crear(b)) as c:
        for d in [{"O-": -1}, {"X": 3}, {"A+": True}]:
            assert (
                c.put("/alertas/demanda", json={"demanda_semanal": d}).status_code
                == 422
            )
        assert (
            c.put("/alertas/demanda", json={"demanda_semanal": {"O-": 5}}).status_code
            == 200
        )
        d = aviso(Banco(ruta), "stock:O-:1")["detalle"]
        assert d["motivo"] == "riesgo_7_dias" and d["reposicion_sugerida"] == 3
        assert c.post("/planificacion", json={"demanda_semanal": {}}).status_code == 200
        assert bandeja(b)["demanda_semanal"] == {"O-": 5}
        assert (
            c.put("/alertas/demanda", json={"demanda_semanal": {}}).status_code == 200
        )
        assert aviso(b, "stock:O-:1")["estado"] == "resuelta"


def test_incidente(tmp_path):
    reloj = REF
    b = Banco(tmp_path / "inc", lambda: reloj, cargar=False)
    alta(b, "U", "2026-11-06")
    assert aviso(b, "vencimiento:U:1")["nivel"] == "preventiva"
    reloj += timedelta(days=1)
    assert aviso(b, "vencimiento:U:1")["nivel"] == "alta"
    reloj += timedelta(days=2)
    assert aviso(b, "vencimiento:U:1")["nivel"] == "resuelta"
    assert aviso(b, "incidente:U:1")["estado"] == "pendiente"
    b.confirmar("U", "TM")
    assert aviso(b, "incidente:U:1")["estado"] == "pendiente"
    b.investigar("U", "TM", "causa", "medida")
    assert aviso(b, "incidente:U:1")["estado"] == "resuelta"


@pytest.mark.parametrize("tipo", ["liberacion", "rechazo"])
def test_ciclo(tmp_path, tipo):
    reloj = REF
    b = Banco(tmp_path / "ciclo", lambda: reloj, cargar=False)
    alta(b, "U")
    b.pedir("R", "O-", 1 if tipo == "liberacion" else 2, "P")
    if tipo == "liberacion":
        reloj += timedelta(hours=24)
    with TestClient(crear(b)) as c:
        a = next(
            a for a in c.get("/alertas/bandeja").json()["alertas"] if a["tipo"] == tipo
        )
        assert a["nivel"] == ("informativa" if tipo == "liberacion" else "critica")
        url = "/alertas/" + a["id"] + "/"
        datos = {"responsable": "TM", "nota": "Revisión"}
        assert c.put(url + "resolver", json=datos).status_code == 409
        reloj += timedelta(minutes=2)
        assert c.put(url + "atender", json=datos).status_code == 200
        assert c.put(url + "atender", json=datos).status_code == 409
        assert (
            c.put(url + "resolver", json={**datos, "responsable": "otro"}).status_code
            == 409
        )
        reloj += timedelta(minutes=3)
        assert c.put(url + "resolver", json=datos).status_code == 200
        assert c.put(url + "resolver", json=datos).status_code == 409
        r = bandeja(b)
        assert len([x for x in r["alertas"] if x["tipo"] == tipo]) == 1
        assert r["indicadores"]["primera_atencion_media_min"] == 2
        assert r["indicadores"]["resolucion_media_min"] == 5
        assert r["indicadores"]["resueltas_en_plazo_pct"] == 100


def test_concurrente(tmp_path):
    b = Banco(tmp_path / "par", cargar=False)
    barrera = Barrier(4, timeout=10)

    def operar(i):
        barrera.wait()
        try:
            bandeja(b, operacion=("stock:O-:1", "atender", str(i), "nota"))
            return True
        except ValueError:
            return False

    with ThreadPoolExecutor(4) as h:
        assert sum(h.map(operar, range(4))) == 1
    assert len(aviso(b, "stock:O-:1")["historial"]) == 2


def test_jurado(tmp_path):
    b = Banco(tmp_path / "aislada")
    with TestClient(crear(b)) as c:
        inicio = bandeja(b)
        for _ in range(2):
            r = c.get("/evaluacion/alertas").json()
            assert r["stock_intacto"] == 12 and r["inicio"]["detalle"]["faltan"] == 18
            assert r["escalada"]["destino"] == "coordinacion"
            assert r["cierre"]["nivel"] == "resuelta"
        assert inicio == bandeja(b)
        datos = {"responsable": "TM", "nota": "Revisión"}
        assert c.put("/alertas/x/atender", json=datos).status_code == 404
        assert c.put("/alertas/stock:O-:1/atender", json=datos).status_code == 200
        assert c.put("/alertas/stock:O-:1/resolver", json=datos).status_code == 409
        assert (
            c.put(
                "/alertas/stock:O-:1/atender", json={**datos, "nota": "  "}
            ).status_code
            == 422
        )

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

import pytest
from fastapi.testclient import TestClient

import banco
from api import crear
from banco import GR, REF, Banco
from gestion import impacto, indicadores
from persistencia import es_pg


def alta(b, uid, grupo):
    b.donar(unidad_id=uid, grupo=grupo, componente=GR, fecha_extraccion="2026-12-10")


def test_gestion(tmp_path):
    reloj = REF
    b = Banco(tmp_path / "kpi", lambda: reloj, cargar=False)
    with TestClient(crear(b)) as c:
        inicio = c.get("/indicadores").json()
        assert (
            inicio["atencion_pct"] is inicio["vencidas_sobre_registradas_pct"] is None
        )
        for i in range(2):
            alta(b, str(i), "O-")
        b.pedir("A", "A+", 1, "P")
        b.pedir("A", "A+", 1, "P")
        b.pedir("B", "O-", 30, "Q")
        k = indicadores(b)
        assert k["pedidos_unicos"] == 2 and k["atencion_pct"] == 50
        assert k["sin_asignar"] == 30 and k["unidades_asignadas"] == 1
        assert k["o_negativo_a_otros_grupos"] == 1
        assert k["stock_gr"]["O-"]["disponibles"] == 1
        reloj += timedelta(days=1)
        assert indicadores(b)["liberaciones_24h"] == 1
        b.accion("1", "baja")
        reloj += timedelta(days=43)
        assert indicadores(b)["vencidas_sobre_registradas_pct"] == 50


def test_impacto(tmp_path):
    b = Banco(tmp_path / "activa")
    with TestClient(crear(b)) as c:
        antes = indicadores(b), b.consultar("historial")
        r = c.get("/evaluacion/impacto").json()
        assert r["base"]["pedidos_rechazados"] == ["REQ-0031"]
        assert r["base"]["pedidos_unicos"] == 35
        assert r["alternativa"]["pedidos_atendidos"] == 35
        assert r["asignaciones_adicionales"] == r["rechazos_evitados_netos"] == 1
        assert r["base"]["atencion_pct"] == 97.14
        assert r["alternativa"]["atencion_pct"] == 100
        assert antes == (indicadores(b), b.consultar("historial"))
        assert c.get("/evaluacion/impacto?grupo=X").status_code == 422
        assert c.get("/evaluacion/impacto?extra=-1").status_code == 422
        assert c.get("/evaluacion/impacto?extra=101").status_code == 422
        assert c.get("/evaluacion/apoyo?externo=-1").status_code == 422


def test_contrafactual_neutro():
    r = impacto("AB+", 0)
    assert r["base"] == r["alternativa"]


@pytest.mark.parametrize(
    "local,externo,minimo,aporte,faltan",
    [
        (12, 20, 10, 10, 8),
        (12, 9, 10, 0, 18),
        (12, 28, 10, 18, 0),
        (12, 50, 10, 18, 0),
        (30, 20, 10, 0, 0),
        (0, 0, 0, 0, 30),
    ],
)
def test_apoyo(tmp_path, local, externo, minimo, aporte, faltan):
    with TestClient(crear(Banco(tmp_path / "red", cargar=False))) as c:
        r = c.get(
            "/evaluacion/apoyo",
            params={"local": local, "externo": externo, "minimo_externo": minimo},
        ).json()
        assert r["aporte_posible"] == aporte
        assert r["deficit_tras_apoyo"] == faltan
        assert r["pedido_completo_factible"] == (faltan == 0)
        assert not c.get("/historial").json()


def test_reservas_independientes(tmp_path, monkeypatch):
    b = Banco(tmp_path / "dos", cargar=False)
    for g in ("A", "B"):
        alta(b, g, g + "+")
    alta(b, "O", "O-")
    original = banco.cambiar
    sincronizacion = Barrier(2, timeout=8)

    def cambiar(*args, **kwargs):
        original(*args, **kwargs)
        if es_pg(b.ruta):
            # Las dos filas ya fueron escritas y ninguna transacción confirmó.
            # Con el candado global anterior se agotaría el tiempo.
            sincronizacion.wait()

    monkeypatch.setattr(banco, "cambiar", cambiar)
    with ThreadPoolExecutor(2) as h:
        rr = list(h.map(lambda g: b.pedir(g, g + "+", 1, "P"), ["A", "B"]))
    assert [r["unidades"] for r in rr] == [["A"], ["B"]]
    assert b.alertas()["grupos"]["O-"]["disponibles"] == 1


def test_conflicto_id_paralelo(tmp_path):
    b = Banco(tmp_path / "ids", cargar=False)
    alta(b, "U", "O-")
    with ThreadPoolExecutor(2) as h:
        rr = list(h.map(lambda g: b.pedir("MISMO", g, 1, "P"), ["O-", "A+"]))
    assert sorted(r["estado"] for r in rr) == ["conflicto", "reservada"]
    assert indicadores(b)["pedidos_unicos"] == 1


def test_reseleccion(tmp_path):
    b = Banco(tmp_path / "fefo", cargar=False)
    for i in range(9):
        alta(b, "U" + str(i), "A+")
    alta(b, "O", "O-")
    salida = Barrier(3, timeout=10)

    def reservar(i):
        salida.wait()
        return b.pedir("R" + str(i), "A+", 3, "P")

    with ThreadPoolExecutor(3) as h:
        rr = list(h.map(reservar, range(3)))
    assert sorted(uid for r in rr for uid in r["unidades"]) == [
        "U" + str(i) for i in range(9)
    ]
    assert indicadores(b)["asignaciones_o_negativo"] == 0

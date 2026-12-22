"""Con PG_PRUEBAS, ejecutar los mismos casos en PostgreSQL sin tocar tablas preexistentes."""

import os
from contextlib import ExitStack

import pytest

from banco import Banco
from laboratorio import esquema_temporal
from persistencia import es_pg


@pytest.fixture(autouse=True)
def motor_pruebas(monkeypatch, tmp_path):
    monkeypatch.setenv("BANCO_DB", str(tmp_path / "base.db"))
    monkeypatch.delenv("RELOJ", raising=False)
    monkeypatch.delenv("CENTRO_GLN", raising=False)
    url = os.getenv("PG_PRUEBAS")
    if not url:
        yield
        return
    original = Banco.__init__
    with ExitStack() as stack:
        rutas = {}

        def inicializar(self, ruta, *args, **kwargs):
            if not es_pg(ruta):
                if str(ruta) not in rutas:
                    rutas[str(ruta)] = stack.enter_context(esquema_temporal(url))
                ruta = rutas[str(ruta)]
            original(self, ruta, *args, **kwargs)

        monkeypatch.setattr(Banco, "__init__", inicializar)
        yield

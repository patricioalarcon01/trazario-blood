"""Aislamiento de pruebas. Cada esquema se crea con un nombre aleatorio."""

from contextlib import contextmanager
from uuid import uuid4


@contextmanager
def esquema_temporal(url):
    import psycopg
    from psycopg import sql

    nombre = "prueba_" + uuid4().hex
    identificador = sql.Identifier(nombre)
    with psycopg.connect(url, autocommit=True) as cn:
        cn.execute(sql.SQL("CREATE SCHEMA {}").format(identificador))
        try:
            separador = "&" if "?" in url else "?"
            yield url + separador + "options=-csearch_path%3D" + nombre
        finally:
            cn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(identificador))

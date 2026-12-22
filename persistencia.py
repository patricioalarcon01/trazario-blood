"""Transacciones de inventario compartidas por SQLite y PostgreSQL."""

import sqlite3
from contextlib import closing, contextmanager
from threading import BoundedSemaphore

# Acota conexiones simultáneas por proceso, incluso con 100 clientes.
CUPOS = BoundedSemaphore(16)
DDL = """
CREATE TABLE IF NOT EXISTS avisos(id TEXT PRIMARY KEY, datos TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS demanda_alertas(grupo TEXT PRIMARY KEY, cantidad INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS meta(clave TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS unidades(
 unidad_id TEXT PRIMARY KEY, grupo TEXT NOT NULL, componente TEXT NOT NULL,
 fecha_extraccion TEXT NOT NULL, vence TEXT NOT NULL,
 estado TEXT NOT NULL CHECK(estado IN ('disponible','reservada','transfundida','descartada')),
 desde TEXT, request_id TEXT);
CREATE TABLE IF NOT EXISTS solicitudes(request_id TEXT PRIMARY KEY, firma TEXT NOT NULL, respuesta TEXT NOT NULL{secuencia});
CREATE TABLE IF NOT EXISTS historial(unidad_id TEXT, instante TEXT, anterior TEXT, nuevo TEXT, motivo TEXT, request_id TEXT{secuencia});
CREATE TABLE IF NOT EXISTS incidentes(unidad_id TEXT PRIMARY KEY, deteccion TEXT, estado_previo TEXT, eliminado_por TEXT, eliminado_en TEXT);
CREATE TABLE IF NOT EXISTS etiquetas(unidad_id TEXT PRIMARY KEY, din TEXT NOT NULL, producto TEXT NOT NULL, UNIQUE(din,producto));
CREATE TABLE IF NOT EXISTS aportes(unidad_id TEXT PRIMARY KEY, donante_id TEXT, fecha TEXT);
CREATE TABLE IF NOT EXISTS revisiones(unidad_id TEXT PRIMARY KEY, responsable TEXT, causa TEXT, medida TEXT, instante TEXT);
CREATE INDEX IF NOT EXISTS idx_disponibles ON unidades(estado,componente,grupo,vence);
CREATE INDEX IF NOT EXISTS idx_solicitud ON unidades(request_id);
"""


def es_pg(ruta):
    return str(ruta).startswith(("postgresql://", "postgres://"))


class SesionPG:
    def __init__(self, conexion):
        self.conexion = conexion

    def execute(self, sql, params=()):
        # Consultas estáticas del servicio. Los valores se enlazan aparte.
        return self.conexion.execute(sql.replace("?", "%s"), params)


@contextmanager
def sesion(ruta, iniciar=False, pedido=None):
    if not es_pg(ruta):
        with closing(sqlite3.connect(ruta, timeout=30)) as db, db:
            db.row_factory = sqlite3.Row
            if iniciar:
                db.executescript(DDL.format(secuencia=""))
            db.execute("BEGIN IMMEDIATE")
            yield db
        return
    import psycopg
    from psycopg.rows import dict_row

    try:
        with (
            CUPOS,
            psycopg.connect(ruta, row_factory=dict_row, connect_timeout=10) as cn,
        ):
            cn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            cn.execute("SET LOCAL lock_timeout = '25s'")
            # Las solicitudes comparten la barrera y bloquean solo su ID y sus filas.
            # El resto de las operaciones conserva una vista estable del inventario.
            if pedido is None:
                cn.execute(
                    "SELECT pg_advisory_xact_lock(23116,hashtext(current_schema()))"
                )
            else:
                cn.execute(
                    "SELECT pg_advisory_xact_lock_shared(23116,hashtext(current_schema()))"
                )
                cn.execute(
                    "SELECT pg_advisory_xact_lock(23117,hashtext(current_schema() || ':' || %s))",
                    (pedido,),
                )
            if iniciar:
                for sql in DDL.format(secuencia=",rowid BIGSERIAL UNIQUE").split(";"):
                    if sql.strip():
                        cn.execute(sql)
            yield SesionPG(cn)
    except psycopg.IntegrityError as e:
        raise sqlite3.IntegrityError("Registro duplicado o inválido") from e
    except (psycopg.OperationalError, psycopg.errors.LockNotAvailable) as e:
        raise sqlite3.OperationalError("PostgreSQL no disponible") from e

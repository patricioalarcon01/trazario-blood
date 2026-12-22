import concurrent.futures
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import nullcontext

import httpx

from laboratorio import esquema_temporal


def main():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        puerto = sock.getsockname()[1]
    url = os.getenv("PG_PRUEBAS")
    with (
        tempfile.TemporaryDirectory() as d,
        esquema_temporal(url) if url else nullcontext(d + "/local.db") as ruta,
    ):
        env = {**os.environ, "BANCO_DB": ruta}
        server = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "api:app",
                "--port",
                str(puerto),
                "--workers",
                "2",
                "--log-level",
                "error",
            ],
            env=env,
        )
        try:
            with httpx.Client(
                base_url=f"http://127.0.0.1:{puerto}", timeout=45, trust_env=False
            ) as c:
                for _ in range(100):
                    try:
                        salud = c.get("/salud").json()
                        break
                    except httpx.TransportError:
                        time.sleep(0.1)
                assert salud["motor"] == ("PostgreSQL" if url else "SQLite")
                assert c.get("/evaluacion/criterios").json()["aprobados"] == 7

                assert c.get("/evaluacion/defensa").json()["faltan"] == 18
                assert (
                    c.get("/evaluacion/impacto").json()["rechazos_evitados_netos"] == 1
                )
                assert c.get("/evaluacion/apoyo").json()["deficit_tras_apoyo"] == 8
                assert c.get("/indicadores").json()["pedidos_unicos"] == 0

                def pedir(i):
                    return c.post(
                        "/solicitudes",
                        json={
                            "request_id": "R" + str(i),
                            "receptor_grupo": "O-",
                            "cantidad": 9,
                            "paciente_id": "PAC",
                        },
                    )

                with concurrent.futures.ThreadPoolExecutor(50) as pool:
                    rr = list(pool.map(pedir, range(50)))
                codigos = [r.status_code for r in rr]
                assert codigos.count(200) == 1 and codigos.count(409) == 49
                cierre = c.get("/indicadores").json()
                assert (
                    cierre["pedidos_unicos"] == 50 and cierre["pedidos_atendidos"] == 1
                )
                assert cierre["stock_gr"]["O-"]["disponibles"] == 0
                print(
                    json.dumps(
                        {
                            "motor": salud["motor"],
                            "workers": 2,
                            "solicitudes": 50,
                            "unidades_por_solicitud": 9,
                            "disponibles_iniciales": 9,
                            "aceptadas": codigos.count(200),
                            "rechazadas": codigos.count(409),
                            "disponibles_finales": c.get("/alertas").json()["grupos"][
                                "O-"
                            ]["disponibles"],
                        }
                    )
                )
        finally:
            server.terminate()
            server.wait(timeout=30)


if __name__ == "__main__":
    main()

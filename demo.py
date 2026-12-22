"""Reproduce el día UC sin tocar la base de la API."""

import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from banco import DATOS, REF, Banco


def simular(ruta):
    ahora = REF
    b = Banco(ruta, lambda: ahora)
    inicio = b.alertas()
    totales = Counter()
    detalle = []
    for linea in (DATOS / "solicitudes.jsonl").read_text(encoding="utf8").splitlines():
        s = json.loads(linea)
        ahora = datetime.fromisoformat(s["fecha_hora"])
        r = b.pedir(**s)
        totales["repetida" if r["repetida"] else r["estado"]] += 1
        detalle.append(r)
    return {
        "inicio": inicio["grupos"],
        "incidentes": b.consultar("incidentes"),
        "conteo": totales,
        "final": b.alertas()["grupos"],
        "rechazos_del_dia": b.alertas()["rechazos_del_dia"],
        "cambios": [e for e in b.consultar("historial") if e["anterior"]],
        "convocatorias": {
            g: [d["donante_id"] for d in b.convocar(g)] for g in inicio["grupos"]
        },
        "estados": Counter(u["estado"] for u in b.consultar("unidades")),
        "detalle": detalle,
    }


if __name__ == "__main__":
    with TemporaryDirectory() as d:
        print(json.dumps(simular(Path(d) / "dia.db"), ensure_ascii=False, indent=2))

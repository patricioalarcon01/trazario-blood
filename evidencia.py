"""Genera los ejemplos para revisión estática y comprueba sus referencias internas."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from banco import Banco
from intercambio import EJEMPLO, exportar, leer, validar


def referencias(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "reference":
                yield v
            else:
                yield from referencias(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from referencias(v)


def comprobar(b):
    validar(b)
    urls = {e["fullUrl"] for e in b["entry"]}
    if len(urls) != len(b["entry"]) or set(referencias(b)) - urls:
        raise ValueError("Referencia rota o duplicada")
    for e in b["entry"]:
        validar(e["resource"])


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        b = Banco(Path(tmp) / "ejemplo.db")
        args = leer(json.loads(EJEMPLO.read_text(encoding="utf8")))
        r = b.pedir(*args)
        for nombre, datos in [
            ("reserva", exportar(b, args[0])),
            ("inventario", exportar(b)),
        ]:
            comprobar(datos)
            EJEMPLO.with_name(nombre + ".json").write_text(
                json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf8"
            )
            print(nombre, len(datos["entry"]), "recursos comprobados")

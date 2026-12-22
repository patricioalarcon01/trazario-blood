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
    if (
        b.get("resourceType") != "Bundle"
        or b.get("type") != "collection"
        or not b.get("entry")
    ):
        raise ValueError("Se requiere una colección R4 no vacía")
    validar(b)
    urls = {e["fullUrl"] for e in b["entry"]}
    if len(urls) != len(b["entry"]) or set(referencias(b)) - urls:
        raise ValueError("Referencia rota o duplicada")
    for e in b["entry"]:
        r = e["resource"]
        validar(r)
        if e["fullUrl"] != "urn:uuid:" + r["id"]:
            raise ValueError("La URL no identifica al recurso")
        if r["resourceType"] == "Observation":
            codigos = [r["code"]] + [x["code"] for x in r.get("component", [])]
            if [x["coding"][0] for x in codigos] != [
                {"system": "http://loinc.org", "code": c}
                for c in ("34530-6", "883-9", "10331-7")
            ]:
                raise ValueError("Panel ABO/Rh inválido")
            if r.get("status") != "unknown":
                raise ValueError(
                    "El grupo declarado no se puede certificar como examen"
                )
        if r["resourceType"] == "BiologicallyDerivedProduct":
            datos = {x["url"].split("/")[-1]: x for x in r["extension"]}
            estado = datos["estado"]["valueString"]
            if r.get("status") != (
                "available" if estado == "disponible" else "unavailable"
            ):
                raise ValueError("Estado de producto inconsistente")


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

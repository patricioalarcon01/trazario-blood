"""Controles locales, sin asignación de códigos ni consulta de registros externos."""

import re


def validar_par(din, producto):
    if din is None and producto is None:
        return
    if not (
        re.fullmatch(r"[A-Z][A-Z0-9]{4}[0-9]{8}", din or "")
        and re.fullmatch(r"[A-Z][0-9]{4}[A-Z0-9]{3}", producto or "")
    ):
        raise ValueError(
            "Se requieren DIN y código de producto completo del subconjunto ISBT 128 admitido"
        )


def validar_gln(gln):
    if (
        not re.fullmatch(r"[0-9]{13}", gln)
        or int(gln) == 0
        or sum(int(c) * (3 if i % 2 else 1) for i, c in enumerate(gln)) % 10
    ):
        raise ValueError("GLN inválido")
    return gln

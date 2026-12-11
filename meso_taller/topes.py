# -*- coding: utf-8 -*-
"""Topes de talleres: máximo de activos, fila de espera y apagado al terminar.

Cada taller activo ocupa un lugar (`<base>/lugares/<req>.lugar`). Si el tope está lleno, `crear`
**no se bloquea**: anota el requerimiento en la fila (`<base>/espera.json`) y devuelve `en_espera`
con su posición. Liberar un lugar (`cerrar`) corre la fila.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from .candado import candado
from .errores import ErrorTaller

MAX_ACTIVOS_POR_DEFECTO = 2
CARPETA = "lugares"
ESPERA = "espera.json"


def max_activos(entorno: dict | None = None) -> int | None:
    """`MESO_TALLER_MAX_ACTIVOS`; 0 significa sin tope; sin variable, 2."""
    valores = os.environ if entorno is None else entorno
    crudo = (valores.get("MESO_TALLER_MAX_ACTIVOS") or "").strip()
    if not crudo:
        return MAX_ACTIVOS_POR_DEFECTO
    try:
        numero = int(crudo)
    except ValueError:
        raise ErrorTaller("tope_invalido",
                          f"MESO_TALLER_MAX_ACTIVOS no es un entero: {crudo!r}") from None
    if numero < 0:
        raise ErrorTaller("tope_invalido", "MESO_TALLER_MAX_ACTIVOS no puede ser negativo")
    return numero or None


def lugares(base: str | Path) -> Path:
    return Path(base).expanduser() / CARPETA


def activos(base: str | Path) -> list[str]:
    carpeta = lugares(base)
    if not carpeta.is_dir():
        return []
    return sorted(ruta.stem for ruta in carpeta.glob("*.lugar"))


def ocupar(base: str | Path, requerimiento: str) -> None:
    carpeta = lugares(base)
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / f"{requerimiento}.lugar").write_text(requerimiento, encoding="utf-8")


def liberar(base: str | Path, requerimiento: str) -> None:
    import contextlib

    with contextlib.suppress(OSError):
        (lugares(base) / f"{requerimiento}.lugar").unlink()


def _fila(base: str | Path) -> list[str]:
    ruta = Path(base).expanduser() / ESPERA
    if not ruta.is_file():
        return []
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [str(x) for x in datos] if isinstance(datos, list) else []


def _guardar_fila(base: str | Path, fila: list[str]) -> None:
    ruta = Path(base).expanduser() / ESPERA
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(".json.tmp")
    temporal.write_text(json.dumps(fila, ensure_ascii=False), encoding="utf-8")
    temporal.replace(ruta)


def anotar_espera(base: str | Path, requerimiento: str) -> int:
    """Anota al final de la fila (si no estaba) y devuelve su posición (1 = el próximo)."""
    fila = _fila(base)
    if requerimiento not in fila:
        fila.append(requerimiento)
        _guardar_fila(base, fila)
    return fila.index(requerimiento) + 1


def quitar_espera(base: str | Path, requerimiento: str) -> None:
    fila = _fila(base)
    if requerimiento in fila:
        fila.remove(requerimiento)
        _guardar_fila(base, fila)


def siguiente_en_espera(base: str | Path) -> str | None:
    fila = _fila(base)
    return fila[0] if fila else None


def cerrar_todos(base: str | Path, *, forzar: bool = False, borrar_rama: bool = False) -> dict:
    """Apaga todos los talleres anotados y libera sus lugares."""
    from . import talleres

    cerrados = []
    for entrada in talleres.listar(base):
        resultado = talleres.cerrar(base, entrada["requerimiento"], forzar=forzar,
                                    borrar_rama=borrar_rama)
        liberar(base, entrada["requerimiento"])
        cerrados.append(resultado)
    return {"cerrados": len(cerrados), "talleres": cerrados}


def candado_registro(base: str | Path, dueno: str, esperar_seg: float = 30.0):
    """El candado propio del registro: dos escrituras a la vez no se pisan."""
    return candado(Path(base).expanduser() / "candados" / "registro.lock", dueno=dueno,
                   esperar_seg=esperar_seg)

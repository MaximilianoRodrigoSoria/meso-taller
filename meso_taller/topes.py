# -*- coding: utf-8 -*-
"""Topes de talleres: máximo de activos, espera de lugar y apagado al terminar.

Cada taller activo ocupa un «lugar» (un archivo en `<base>/lugares`). Si el tope está lleno, el
alta espera hasta `MESO_TALLER_ESPERA_SEG` y después falla con `tope_alcanzado`: no se encola en
silencio. `cerrar_todos` apaga lo que quedó abierto.
"""
from __future__ import annotations

import os
import time
from pathlib import Path

from .candado import candado
from .errores import ErrorTaller

TOPE_POR_DEFECTO = 4
CARPETA = "lugares"
CANDADO = "topes"
_INTERVALO = 0.05


def tope(entorno: dict | None = None) -> int | None:
    """`MESO_TALLER_TOPE`; 0 significa sin tope; sin variable, el de por defecto."""
    valores = os.environ if entorno is None else entorno
    crudo = (valores.get("MESO_TALLER_TOPE") or "").strip()
    if not crudo:
        return TOPE_POR_DEFECTO
    try:
        numero = int(crudo)
    except ValueError:
        raise ErrorTaller("tope_invalido", f"MESO_TALLER_TOPE no es un entero: {crudo!r}") from None
    if numero < 0:
        raise ErrorTaller("tope_invalido", "MESO_TALLER_TOPE no puede ser negativo")
    return numero or None


def espera(entorno: dict | None = None) -> float:
    valores = os.environ if entorno is None else entorno
    crudo = (valores.get("MESO_TALLER_ESPERA_SEG") or "").strip()
    try:
        segundos = float(crudo) if crudo else 0.0
    except ValueError:
        return 0.0
    return segundos if segundos > 0 else 0.0


def lugares(base: str | Path) -> Path:
    return Path(base).expanduser() / CARPETA


def ocupados(base: str | Path) -> list[str]:
    carpeta = lugares(base)
    if not carpeta.is_dir():
        return []
    return sorted(ruta.stem for ruta in carpeta.glob("*.lugar"))


def liberar(base: str | Path, requerimiento: str) -> None:
    with __import__("contextlib").suppress(OSError):
        (lugares(base) / f"{requerimiento}.lugar").unlink()


def _tomar_de_una(base: Path, requerimiento: str, tope_: int) -> bool:
    """Con el candado tomado: ¿hay lugar? Si sí, lo ocupa."""
    if (base / CARPETA / f"{requerimiento}.lugar").is_file():
        return True
    if tope_ and len(ocupados(base)) >= tope_:
        return False
    carpeta = base / CARPETA
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / f"{requerimiento}.lugar").write_text(requerimiento, encoding="utf-8")
    return True


def tomar(base: str | Path, requerimiento: str, *, tope_: int | None = None,
          espera_seg: float = 0.0) -> dict:
    """Ocupa un lugar; si está lleno espera hasta `espera_seg` y falla con `tope_alcanzado`."""
    base = Path(base).expanduser()
    limite = time.time() + max(0.0, float(espera_seg))
    while True:
        with candado(base / "candados" / f"{CANDADO}.lock", dueno=requerimiento,
                    esperar_seg=5.0):
            if _tomar_de_una(base, requerimiento, tope_ or 0):
                return {"requerimiento": requerimiento, "ocupados": ocupados(base),
                        "tope": tope_}
        if time.time() >= limite:
            raise ErrorTaller("tope_alcanzado",
                              f"hay {len(ocupados(base))} talleres activos y el tope es {tope_}; "
                              f"«{requerimiento}» esperó {espera_seg:g}s")
        time.sleep(_INTERVALO)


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

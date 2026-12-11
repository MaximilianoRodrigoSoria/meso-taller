# -*- coding: utf-8 -*-
"""Candado por recurso: un archivo con creación exclusiva, vencimiento y espera acotada.

Es el mismo patrón de los spools de correo: `O_CREAT|O_EXCL` decide quién gana, sin
preguntar primero. El vencimiento es la red de seguridad para que un proceso muerto no
deje un recurso tomado para siempre; la espera acotada es para los candados que se
comparten un instante (por ejemplo, los `git worktree` de un mismo repo).
"""
from __future__ import annotations

import contextlib
import json
import os
import time
import uuid
from pathlib import Path

from .errores import ErrorTaller

VENCE_POR_DEFECTO = 300.0
ESPERA_POR_DEFECTO = 0.0
_INTERVALO = 0.02


def _leer(ruta: Path) -> dict:
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return datos if isinstance(datos, dict) else {}


def _vencido(datos: dict, ahora: float) -> bool:
    vence = datos.get("vence_en")
    return not isinstance(vence, (int, float)) or vence <= ahora


def _crear(ruta: Path, contenido: str) -> bool:
    try:
        descriptor = os.open(str(ruta), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return False
    except PermissionError:
        # Windows puede dar EACCES mientras otro proceso crea o borra el archivo.
        return False
    except OSError as exc:
        raise ErrorTaller("candado_fallo",
                          f"no se pudo crear el candado {ruta}: {exc}") from exc
    with os.fdopen(descriptor, "w", encoding="utf-8") as flujo:
        flujo.write(contenido)
    return True


def tomar(ruta: Path, *, dueno: str, segundos: float = VENCE_POR_DEFECTO,
          esperar_seg: float = ESPERA_POR_DEFECTO) -> dict:
    """Toma el candado; espera hasta `esperar_seg` o falla con `recurso_ocupado`."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ahora = time.time()
    contenido = json.dumps({"dueno": dueno, "tomado_en": ahora,
                            "vence_en": ahora + float(segundos),
                            "token": uuid.uuid4().hex}, ensure_ascii=False)
    limite = ahora + max(0.0, float(esperar_seg))
    while True:
        if _crear(ruta, contenido):
            return _leer(ruta)
        actual = _leer(ruta)
        if _vencido(actual, time.time()):
            with contextlib.suppress(OSError):
                ruta.unlink()
            continue
        if time.time() >= limite:
            raise ErrorTaller("recurso_ocupado",
                              f"{ruta.stem} está tomado por «{actual.get('dueno')}» "
                              f"hasta {actual.get('vence_en')}")
        time.sleep(_INTERVALO)


def liberar(ruta: Path, token: str | None = None) -> None:
    """Suelta el candado; con token, sólo si es el propio."""
    ruta = Path(ruta)
    if token is not None and _leer(ruta).get("token") != token:
        return
    with contextlib.suppress(OSError):
        ruta.unlink()


@contextlib.contextmanager
def candado(ruta: Path, *, dueno: str, segundos: float = VENCE_POR_DEFECTO,
            esperar_seg: float = ESPERA_POR_DEFECTO):
    """Toma y suelta el candado; el `finally` lo suelta pase lo que pase."""
    datos = tomar(Path(ruta), dueno=dueno, segundos=segundos, esperar_seg=esperar_seg)
    try:
        yield datos
    finally:
        liberar(Path(ruta), datos.get("token"))

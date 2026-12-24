# -*- coding: utf-8 -*-
"""CLI del taller: un objeto JSON por stdin y otro por stdout, como los demás módulos."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

from . import __version__, entorno, entrega, talleres, topes
from .errores import ErrorTaller, ErrorUso

OPERACIONES = ("salud", "crear", "listar", "estado", "cerrar", "entregar",
               "entorno", "cerrar-todos")
LIMITE_ENTRADA = 256 * 1024
BANDERAS = (("forzar", False), ("borrar_rama", False))


def _imprimir(datos: dict) -> None:
    print(json.dumps(datos, ensure_ascii=False))


def _cuerpo(crudo: str) -> dict:
    if len(crudo.encode("utf-8")) > LIMITE_ENTRADA:
        raise ErrorUso("la entrada supera 256 KiB")
    if not crudo.strip():
        return {}
    try:
        datos = json.loads(crudo)
    except ValueError:
        raise ErrorUso("la entrada no es JSON") from None
    if not isinstance(datos, dict):
        raise ErrorUso("la entrada tiene que ser un objeto JSON")
    return datos


def _texto(datos: dict, clave: str) -> str:
    valor = datos.get(clave)
    if not isinstance(valor, str) or not valor.strip():
        raise ErrorUso(f"falta {clave}")
    return valor


def _base(entorno: dict | None = None) -> Path:
    return talleres.base_por_defecto(entorno)


def _lock_seg() -> float:
    crudo = (os.environ.get("MESO_TALLER_LOCK_SEG") or "").strip()
    try:
        valor = float(crudo) if crudo else 300.0
    except ValueError:
        return 300.0
    return valor if valor > 0 else 300.0


def _dueno() -> str:
    return (os.environ.get("MESO_MODULE_ID") or "cli").strip() or "cli"


def op_salud(datos: dict) -> dict:
    del datos
    return {"modulo": "taller", "version": __version__, "base": str(_base()),
            "git": shutil.which("git") is not None}


def op_crear(datos: dict) -> dict:
    return talleres.crear(
        _base(), _texto(datos, "repo"), _texto(datos, "requerimiento"),
        sha=datos.get("sha"), rama_base=datos.get("rama_base"), rama=datos.get("rama"),
        lock_seg=_lock_seg(), dueno=_dueno())


def op_listar(datos: dict) -> dict:
    del datos
    return {"talleres": talleres.listar(_base())}


def op_estado(datos: dict) -> dict:
    return talleres.estado(_base(), _texto(datos, "requerimiento"))


def op_cerrar(datos: dict) -> dict:
    return talleres.cerrar(
        _base(), _texto(datos, "requerimiento"),
        forzar=bool(datos.get("forzar")), borrar_rama=bool(datos.get("borrar_rama")))


def op_entregar(datos: dict) -> dict:
    return entrega.entregar(_base(), _texto(datos, "requerimiento"))


def op_entorno(datos: dict) -> dict:
    """Con qué imagen y qué comandos se prueba el taller. No los corre: eso lo hace quien llama."""
    fila = talleres.estado(_base(), _texto(datos, "requerimiento"))
    if not fila["existe"]:
        raise ErrorTaller("no_existe", f"la carpeta del taller ya no está: {fila['ruta']}")
    try:
        plan = entorno.plan(fila["ruta"], fila["ruta"])
    except entorno.ErrorEntorno as exc:
        raise ErrorTaller(exc.codigo, str(exc)) from exc
    return {"requerimiento": fila["requerimiento"], "ruta": fila["ruta"], **plan}


def op_cerrar_todos(datos: dict) -> dict:
    return topes.cerrar_todos(_base(), forzar=bool(datos.get("forzar")),
                              borrar_rama=bool(datos.get("borrar_rama")))


HANDLERS = {"salud": op_salud, "crear": op_crear, "listar": op_listar,
            "estado": op_estado, "cerrar": op_cerrar, "entregar": op_entregar,
            "entorno": op_entorno,
            "cerrar-todos": op_cerrar_todos}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="taller", description="Talleres de Mesopotamia.")
    sub = parser.add_subparsers(dest="op", required=True)
    for nombre in OPERACIONES:
        sub.add_parser(nombre)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada: 0 ok, 1 error de negocio, 2 uso inválido."""
    # El pedido entra por una tubería: en Windows llegaría en cp1252 y rompería los acentos.
    for flujo in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(encoding="utf-8", errors="replace")
    args = _parser().parse_args(argv)
    op = args.op
    try:
        datos = _cuerpo("" if sys.stdin.isatty() else sys.stdin.read())
        resultado = HANDLERS[op](datos)
    except ErrorUso as exc:
        _imprimir({"ok": False, "api": f"taller:{op}", "code": exc.codigo,
                   "mensaje": str(exc)})
        return 2
    except ErrorTaller as exc:
        _imprimir({"ok": False, "api": f"taller:{op}", "code": exc.codigo,
                   "mensaje": str(exc)})
        return 1
    _imprimir({"ok": True, "api": f"taller:{op}", "result": resultado})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

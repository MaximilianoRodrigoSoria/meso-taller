# -*- coding: utf-8 -*-
"""Entrega de un taller: la rama commiteada y el registro para que el publicador la pushee.

El taller **no pushea** y no recibe credenciales: deja el worktree commiteado, arma la entrega
(repo, rama, sha_base, sha_final, requerimiento, fecha) y la escribe como JSON en
`<base>/entregas/<requerimiento>.json`, que es lo que lee el publicador.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from . import talleres
from .errores import ErrorTaller

ENTREGAS = "entregas"


def _fecha() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def carpeta(base: str | Path) -> Path:
    return Path(base).expanduser() / ENTREGAS


def archivo(base: str | Path, requerimiento: str) -> Path:
    return carpeta(base) / f"{requerimiento}.json"


def _sucios(ruta: Path) -> list[str]:
    return [linea.strip() for linea in talleres._git(ruta, "status", "--porcelain").splitlines()
            if linea.strip()]


def entregar(base: str | Path, requerimiento: str) -> dict:
    """Verifica que el worktree esté commiteado y deja la entrega; no pushea ni toca remotos."""
    base = Path(base).expanduser()
    req = talleres._validar(requerimiento)
    entrada = talleres.estado(base, req)
    ruta = Path(entrada.get("ruta", ""))
    if not ruta.is_dir():
        raise ErrorTaller("no_existe", f"el worktree del taller {req} no está en {ruta}")
    pendientes = _sucios(ruta)
    if pendientes:
        raise ErrorTaller("cambios_sin_commitear",
                          f"{req} tiene cambios sin commitear: " + ", ".join(pendientes[:10]))
    rama = talleres._git(ruta, "rev-parse", "--abbrev-ref", "HEAD")
    sha_final = talleres._git(ruta, "rev-parse", "HEAD")
    entrega = {"requerimiento": req, "repo": str(entrada.get("repo")), "rama": rama,
               "sha_base": str(entrada.get("sha")), "sha_final": sha_final,
               "fecha": _fecha(), "archivo": str(archivo(base, req))}
    destino = archivo(base, req)
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_suffix(".json.tmp")
    temporal.write_text(json.dumps(entrega, ensure_ascii=False, indent=2), encoding="utf-8")
    temporal.replace(destino)
    return entrega

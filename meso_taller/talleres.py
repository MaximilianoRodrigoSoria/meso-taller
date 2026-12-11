# -*- coding: utf-8 -*-
"""Los talleres: un worktree por requerimiento y repo, con registro y candados.

Un taller es un `git worktree` del repo del ecosistema en el sha que pide la orden, en
una rama propia (`taller/<requerimiento>`). Dos requerimientos sobre el mismo repo viven
en carpetas y ramas distintas; el candado por requerimiento evita abrir el mismo dos
veces y el candado por repo serializa los `git worktree` para que no peleen por el
índice.
"""
from __future__ import annotations

import contextlib
import hashlib
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

from .candado import VENCE_POR_DEFECTO, candado
from .topes import (activos, anotar_espera, candado_registro, liberar, max_activos,
                    ocupar, quitar_espera)
from .errores import ErrorTaller

REQUERIMIENTO = re.compile(r"^[a-z][a-z0-9-]*$")
REGISTRO = "talleres.json"
CANDADOS = "candados"
RAMA_POR_DEFECTO = "taller/{requerimiento}"
ESPERA_REPO = 30.0


def base_por_defecto(entorno: dict | None = None) -> Path:
    """`MESO_TALLER_BASE` o, si no está, `$MESO_HOME/talleres`."""
    valores = os.environ if entorno is None else entorno
    valor = (valores.get("MESO_TALLER_BASE") or "").strip()
    if valor:
        return Path(valor).expanduser()
    hogar = (valores.get("MESO_HOME") or "").strip() or str(Path.home() / ".meso")
    return Path(hogar).expanduser() / "talleres"


def _validar(requerimiento: str) -> str:
    texto = str(requerimiento or "").strip()
    if not REQUERIMIENTO.match(texto):
        raise ErrorTaller("requerimiento_invalido",
                          f"«{requerimiento}» no es un id de requerimiento válido "
                          f"(minúsculas, números y guiones)")
    return texto


def _git(ruta: Path, *args: str) -> str:
    """Corre git y devuelve la salida; un fallo es `ErrorTaller`, nunca un traceback."""
    proceso = subprocess.run(["git", "-C", str(ruta), *args], capture_output=True,
                             text=True, encoding="utf-8", errors="replace")
    if proceso.returncode != 0:
        detalle = (proceso.stderr or proceso.stdout or "").strip()[-300:]
        raise ErrorTaller("git_fallo", f"git {' '.join(args)} falló: {detalle}")
    return proceso.stdout.strip()


def _git_ok(ruta: Path, *args: str) -> bool:
    """Como `_git`, pero un fallo es un `False` (para preguntas sin ruido)."""
    proceso = subprocess.run(["git", "-C", str(ruta), *args], capture_output=True,
                             text=True, encoding="utf-8", errors="replace")
    return proceso.returncode == 0


def repo_de(ruta: str | Path) -> Path:
    """La raíz del repositorio; falla claro si no es un repo git."""
    candidato = Path(str(ruta or "")).expanduser()
    if not candidato.is_dir():
        raise ErrorTaller("repo_no_existe", f"no existe la carpeta del repo: {candidato}")
    if not _git_ok(candidato, "rev-parse", "--git-dir"):
        raise ErrorTaller("repo_no_existe", f"{candidato} no es un repositorio git")
    return Path(_git(candidato, "rev-parse", "--show-toplevel"))


def sha_de(repo: Path, valor: str) -> str:
    """El sha completo del commit pedido (o de la rama/HEAD por defecto)."""
    texto = (valor or "HEAD").strip()
    try:
        return _git(repo, "rev-parse", "--verify", f"{texto}^{{commit}}")
    except ErrorTaller as exc:
        raise ErrorTaller("sha_no_existe",
                          f"{repo}: no existe el commit ni la rama «{texto}»") from exc


def rama_existe(repo: Path, rama: str) -> bool:
    """¿Ya hay una rama local con ese nombre? No deja ruido en stderr."""
    return _git_ok(repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{rama}")


def _ruta_registro(base: Path) -> Path:
    return Path(base) / REGISTRO


def _registro(base: Path) -> dict:
    import json

    ruta = _ruta_registro(base)
    if not ruta.is_file():
        return {"version": 1, "talleres": {}}
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ErrorTaller("registro_invalido", f"no se pudo leer {ruta}: {exc}") from exc
    if not isinstance(datos, dict) or not isinstance(datos.get("talleres"), dict):
        raise ErrorTaller("registro_invalido", f"{ruta} no tiene la forma esperada")
    return datos


def _guardar(base: Path, datos: dict) -> None:
    import json

    ruta = _ruta_registro(base)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(".json.tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    temporal.replace(ruta)


def _candado_de(base: Path, nombre: str, dueno: str, segundos: float,
                esperar_seg: float = 0.0):
    return candado(Path(base) / CANDADOS / f"{nombre}.lock", dueno=dueno,
                   segundos=segundos, esperar_seg=esperar_seg)


def _nombre_repo(repo: Path) -> str:
    return repo.name or "repo"


def _llave_repo(repo: Path) -> str:
    return "repo-" + hashlib.sha1(str(repo).lower().encode("utf-8")).hexdigest()[:10]


def crear(base: str | Path, repo: str | Path, requerimiento: str, *, sha: str | None = None,
          rama_base: str | None = None, rama: str | None = None,
          lock_seg: float = VENCE_POR_DEFECTO, dueno: str = "") -> dict:
    """Crea el worktree del requerimiento y lo anota en el registro."""
    base = Path(base).expanduser()
    req = _validar(requerimiento)
    raiz = repo_de(repo)
    datos = _registro(base)
    if req in datos["talleres"]:
        raise ErrorTaller("requerimiento_ocupado", f"ya hay un taller para {req}")
    rama = (rama or RAMA_POR_DEFECTO.format(requerimiento=req)).strip()
    if rama_existe(raiz, rama):
        raise ErrorTaller("rama_existente", f"la rama {rama} ya existe en {raiz}")
    commit = sha_de(raiz, sha or rama_base or "HEAD")
    destino = base / req / _nombre_repo(raiz)
    if destino.exists():
        raise ErrorTaller("taller_existente", f"ya existe la carpeta {destino}")
    maximo = max_activos()
    with candado_registro(base, dueno or req):
        datos = _registro(base)
        if req in datos["talleres"]:
            raise ErrorTaller("requerimiento_ocupado", f"ya hay un taller para {req}")
        en_espera = bool(maximo) and req not in activos(base) and len(activos(base)) >= maximo
        if en_espera:
            posicion = anotar_espera(base, req)
            return {"requerimiento": req, "en_espera": True, "posicion": posicion,
                    "max_activos": maximo, "activos": activos(base)}
        ocupar(base, req)
    try:
        with _candado_de(base, req, dueno or req, lock_seg):
            with _candado_de(base, _llave_repo(raiz), dueno or req, lock_seg,
                             esperar_seg=ESPERA_REPO):
                _abrir_worktree(raiz, rama, destino, commit)
            entrada = {"requerimiento": req, "repo": str(raiz), "rama": rama,
                       "sha": commit, "ruta": str(destino), "estado": "listo",
                       "creado_en": time.time()}
            with candado_registro(base, dueno or req):
                datos = _registro(base)
                datos["talleres"][req] = entrada
                _guardar(base, datos)
    except BaseException:
        liberar(base, req)
        raise
    quitar_espera(base, req)
    return entrada


def _abrir_worktree(raiz: Path, rama: str, destino: Path, commit: str) -> None:
    """`git worktree add`; si falla, no deja la carpeta a medio hacer."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    try:
        _git(raiz, "worktree", "add", "-b", rama, str(destino), commit)
    except ErrorTaller:
        shutil.rmtree(destino, ignore_errors=True)
        raise


def listar(base: str | Path) -> list[dict]:
    """Los talleres anotados, con si la carpeta sigue existiendo."""
    datos = _registro(Path(base).expanduser())
    salida = []
    for entrada in datos["talleres"].values():
        item = dict(entrada)
        item["existe"] = Path(entrada.get("ruta", "")).is_dir()
        salida.append(item)
    return sorted(salida, key=lambda item: item["requerimiento"])


def estado(base: str | Path, requerimiento: str) -> dict:
    """La entrada de un taller; si no está, `no_existe`."""
    req = _validar(requerimiento)
    datos = _registro(Path(base).expanduser())
    entrada = datos["talleres"].get(req)
    if entrada is None:
        raise ErrorTaller("no_existe", f"no hay taller para {req}")
    item = dict(entrada)
    item["existe"] = Path(entrada.get("ruta", "")).is_dir()
    return item


def cerrar(base: str | Path, requerimiento: str, *, forzar: bool = False,
           borrar_rama: bool = False) -> dict:
    """Cierra el taller: saca el worktree, opcionalmente la rama, y lo desanota."""
    base = Path(base).expanduser()
    req = _validar(requerimiento)
    datos = _registro(base)
    entrada = datos["talleres"].get(req)
    if entrada is None:
        raise ErrorTaller("no_existe", f"no hay taller para {req}")
    ruta = Path(entrada.get("ruta", ""))
    repo = Path(entrada.get("repo", ""))
    if ruta.is_dir():
        _cerrar_worktree(repo, ruta, forzar)
    if borrar_rama and rama_existe(repo, entrada.get("rama", "")):
        _git(repo, "branch", "-D", entrada["rama"])
    with candado_registro(base, req):
        datos = _registro(base)
        datos["talleres"].pop(req, None)
        _guardar(base, datos)
    liberar(base, req)
    quitar_espera(base, req)
    _apagar_servicios(base, req)
    with contextlib.suppress(OSError):
        (base / req).rmdir()
    return {"requerimiento": req, "ruta": str(ruta), "rama": entrada.get("rama"),
            "cerrado": True, "forzado": bool(forzar)}


def _apagar_servicios(base: Path, requerimiento: str) -> None:
    """Apaga el Compose del taller sin borrar volúmenes: las cachés quedan."""
    from . import servicios

    archivo = base / requerimiento / "compose.yml"
    if not archivo.is_file():
        return
    import subprocess

    subprocess.run(servicios.comando_apagar(archivo, f"meso-taller-{requerimiento}"),
                   capture_output=True, check=False)


def _cerrar_worktree(repo: Path, ruta: Path, forzar: bool) -> None:
    if not forzar and _git(ruta, "status", "--porcelain").strip():
        raise ErrorTaller("taller_sucio",
                          f"{ruta} tiene cambios sin commitear; usá forzar para cerrarlo")
    argumentos = ["worktree", "remove"] + (["--force"] if forzar else []) + [str(ruta)]
    _git(repo, *argumentos)

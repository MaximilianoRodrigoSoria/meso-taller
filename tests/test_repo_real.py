# -*- coding: utf-8 -*-
"""Recorrido real del taller con un proyecto Python y su base Postgres en Docker.

Crea el worktree con el taller, levanta la base con el Compose del taller, corre las
pruebas del proyecto dentro de un contenedor Python y baja todo. Necesita Docker con
daemon y red (`MESO_TALLER_RED=1`); si no hay Docker se saltea con motivo claro.
"""
from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import time

import pytest

from meso_taller import servicios, talleres

RED = os.environ.get("MESO_TALLER_RED") == "1"
FIXTURE = pathlib.Path(__file__).resolve().parent / "fixtures" / "proyecto_python"
REQ = "python-real"
IMAGEN_PYTHON = "python:3.12-slim"
DATABASE_URL = "postgresql://postgres:postgres@postgres:5432/meso_taller"


def _hay_docker() -> bool:
    if shutil.which("docker") is None:
        return False
    try:
        return subprocess.run(["docker", "info"], capture_output=True, timeout=20).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


pytestmark = [
    pytest.mark.skipif(not _hay_docker(), reason="sin docker o sin daemon"),
    pytest.mark.skipif(not RED, reason="necesita red: MESO_TALLER_RED=1"),
]


def _docker(*args: str, timeout: int = 180):
    return subprocess.run(["docker", *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)


def _git(ruta: pathlib.Path, *args: str) -> str:
    proceso = subprocess.run(["git", "-C", str(ruta), *args], capture_output=True, text=True,
                             encoding="utf-8", errors="replace")
    assert proceso.returncode == 0, (args, proceso.stderr)
    return proceso.stdout.strip()


def _preparar_repo(tmp_path: pathlib.Path) -> tuple[pathlib.Path, str]:
    repo = tmp_path / "proyecto-python"
    shutil.copytree(FIXTURE, repo)
    _git(repo, "init", "-q")
    _git(repo, "symbolic-ref", "HEAD", "refs/heads/main")
    _git(repo, "config", "user.email", "prueba@ejemplo.invalid")
    _git(repo, "config", "user.name", "Prueba")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "inicial")
    return repo, _git(repo, "rev-parse", "HEAD")


def _esperar_base(contenedor: str) -> bool:
    limite = time.monotonic() + 60
    while time.monotonic() < limite:
        salida = _docker("exec", contenedor, "pg_isready", "-U", "postgres", timeout=30)
        if salida.returncode == 0:
            return True
        time.sleep(2)
    return False


def _correr_pruebas(worktree: pathlib.Path, proyecto: str):
    orden = [
        "docker", "run", "--rm", "--network", f"{proyecto}_default",
        "-v", f"{worktree}:/taller", "-w", "/taller",
        "-e", f"DATABASE_URL={DATABASE_URL}",
        "-e", "PYTHONDONTWRITEBYTECODE=1",
        "-e", "PIP_DISABLE_PIP_VERSION_CHECK=1",
        IMAGEN_PYTHON, "sh", "-c",
        "python -m pip install --quiet -r requirements.txt && "
        "python -m unittest discover -s tests -p \"prueba_*.py\" -v",
    ]
    return subprocess.run(orden, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=900)


def _git_ok(ruta: pathlib.Path, *args: str) -> bool:
    proceso = subprocess.run(["git", "-C", str(ruta), *args], capture_output=True)
    return proceso.returncode == 0


def test_recorrido_completo_con_proyecto_python(tmp_path):
    repo, sha = _preparar_repo(tmp_path)
    base = tmp_path / "talleres"
    entrada = talleres.crear(base, repo, REQ, sha=sha)
    worktree = pathlib.Path(entrada["ruta"])
    compose_archivo = base / REQ / "compose.yml"
    proyecto = f"meso-taller-{REQ}"
    try:
        assert entrada["rama"] == f"taller/{REQ}"
        assert entrada["sha"] == sha
        assert worktree.is_dir()
        assert (worktree / ".git").is_file()
        compose_archivo.parent.mkdir(parents=True, exist_ok=True)
        compose_archivo.write_text(servicios.compose(REQ, ["postgres"]), encoding="utf-8")
        arriba = _docker("compose", "-f", str(compose_archivo), "-p", proyecto, "up", "-d")
        assert arriba.returncode == 0, (arriba.stdout[-2000:], arriba.stderr[-2000:])
        assert _esperar_base(f"{proyecto}-postgres"), "la base del taller no quedó lista"
        pruebas = _correr_pruebas(worktree, proyecto)
        assert pruebas.returncode == 0, (pruebas.stdout[-3000:], pruebas.stderr[-3000:])
        salida = pruebas.stdout + pruebas.stderr
        assert "test_la_base_responde" in salida
        assert "OK" in salida
    finally:
        try:
            talleres.cerrar(base, REQ, forzar=True, borrar_rama=True)
        finally:
            if compose_archivo.is_file():
                _docker("compose", "-f", str(compose_archivo), "-p", proyecto, "down", "-v")
    vivos = _docker("ps", "-aq", "--filter", f"name={proyecto}-").stdout.split()
    assert not vivos, f"quedaron contenedores vivos: {vivos}"
    assert not worktree.exists()
    assert not _git_ok(repo, "rev-parse", "--verify", "--quiet", f"refs/heads/taller/{REQ}")

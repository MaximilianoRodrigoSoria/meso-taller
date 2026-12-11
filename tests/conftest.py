# -*- coding: utf-8 -*-
"""Fixtures: un repo git de prueba y una base de talleres aislada por test."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest


def correr_git(*args: str, cwd: Path | None = None) -> str:
    proceso = subprocess.run(["git", *args], cwd=str(cwd) if cwd else None,
                             capture_output=True, text=True, encoding="utf-8",
                             errors="replace")
    assert proceso.returncode == 0, (args, proceso.stderr)
    return proceso.stdout.strip()


def inicializar(ruta: Path, archivo: str = "README.md", texto: str = "hola\n") -> str:
    ruta.mkdir(parents=True, exist_ok=True)
    correr_git("init", "-q", str(ruta))
    correr_git("symbolic-ref", "HEAD", "refs/heads/main", cwd=ruta)
    correr_git("config", "user.email", "prueba@ejemplo.invalid", cwd=ruta)
    correr_git("config", "user.name", "Prueba", cwd=ruta)
    (ruta / archivo).write_text(texto, encoding="utf-8")
    correr_git("add", ".", cwd=ruta)
    correr_git("commit", "-q", "-m", "inicial", cwd=ruta)
    return correr_git("rev-parse", "HEAD", cwd=ruta)


@pytest.fixture()
def repo(tmp_path) -> Path:
    """Un repo git con un commit y rama `main`."""
    ruta = tmp_path / "repo"
    inicializar(ruta)
    return ruta


@pytest.fixture()
def base(tmp_path, monkeypatch) -> Path:
    """La base de talleres aislada por `MESO_TALLER_BASE`."""
    ruta = tmp_path / "talleres"
    monkeypatch.setenv("MESO_TALLER_BASE", str(ruta))
    return ruta

# -*- coding: utf-8 -*-
"""Topes: tope 2, fila de espera sin bloquear, registro con candado y down sin -v."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

import pytest

from meso_taller import servicios, talleres, topes
from meso_taller.errores import ErrorTaller

RAIZ = pathlib.Path(__file__).resolve().parents[1]


def _git(ruta, *args):
    proceso = subprocess.run(["git", "-C", str(ruta), *args], capture_output=True, text=True,
                             encoding="utf-8")
    assert proceso.returncode == 0, proceso.stderr
    return proceso.stdout.strip()


def _repo(tmp_path) -> pathlib.Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "tope@ejemplo")
    _git(repo, "config", "user.name", "Tope")
    (repo / "README.md").write_text("hola\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "inicio")
    return repo


def test_el_tope_por_defecto_es_dos(monkeypatch):
    monkeypatch.delenv("MESO_TALLER_MAX_ACTIVOS", raising=False)
    assert topes.max_activos() == 2


def test_el_tope_sale_del_entorno(monkeypatch):
    monkeypatch.setenv("MESO_TALLER_MAX_ACTIVOS", "3")
    assert topes.max_activos() == 3
    monkeypatch.setenv("MESO_TALLER_MAX_ACTIVOS", "0")
    assert topes.max_activos() is None


def test_un_tope_invalido_no_se_ignora(monkeypatch):
    monkeypatch.setenv("MESO_TALLER_MAX_ACTIVOS", "dos")
    with pytest.raises(ErrorTaller) as exc:
        topes.max_activos()
    assert exc.value.codigo == "tope_invalido"


def test_con_tope_dos_el_tercero_queda_en_espera(tmp_path, monkeypatch):
    monkeypatch.setenv("MESO_TALLER_MAX_ACTIVOS", "2")
    base = tmp_path / "talleres"
    repo = _repo(tmp_path)
    talleres.crear(base, repo, "req-a")
    talleres.crear(base, repo, "req-b")
    resultado = talleres.crear(base, repo, "req-c")
    assert resultado["en_espera"] is True and resultado["posicion"] == 1
    assert [t["requerimiento"] for t in talleres.listar(base)] == ["req-a", "req-b"]
    assert not (base / "req-c").exists()


def test_al_cerrar_uno_entra_el_tercero(tmp_path, monkeypatch):
    monkeypatch.setenv("MESO_TALLER_MAX_ACTIVOS", "2")
    base = tmp_path / "talleres"
    repo = _repo(tmp_path)
    talleres.crear(base, repo, "req-a")
    talleres.crear(base, repo, "req-b")
    talleres.crear(base, repo, "req-c")
    talleres.cerrar(base, "req-a")
    entrada = talleres.crear(base, repo, "req-c")
    assert entrada["requerimiento"] == "req-c" and "en_espera" not in entrada
    assert topes.activos(base) == ["req-b", "req-c"]


def test_cerrar_apaga_sin_volumenes():
    comando = servicios.comando_apagar("compose.yml", "meso-taller-req")
    assert comando == ["docker", "compose", "-f", "compose.yml", "-p", "meso-taller-req", "down"]
    assert "-v" not in comando


def test_cerrar_sin_servicios_no_falla(tmp_path, monkeypatch):
    monkeypatch.delenv("MESO_TALLER_MAX_ACTIVOS", raising=False)
    base = tmp_path / "talleres"
    repo = _repo(tmp_path)
    talleres.crear(base, repo, "req-a")
    talleres.cerrar(base, "req-a")
    assert talleres.listar(base) == []


def test_dos_creaciones_simultaneas_no_pierden_el_registro(tmp_path):
    base = tmp_path / "talleres"
    repo = _repo(tmp_path)
    entorno = {**os.environ, "MESO_TALLER_BASE": str(base)}
    procesos = [subprocess.Popen(
        [sys.executable, "taller.py", "crear"], cwd=str(RAIZ),
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, encoding="utf-8", env=entorno)
        for _ in ("req-sim-a", "req-sim-b")]
    for proceso, requerimiento in zip(procesos, ("req-sim-a", "req-sim-b")):
        proceso.communicate(input=json.dumps({"repo": str(repo),
                                              "requerimiento": requerimiento}), timeout=120)
    assert [proceso.returncode for proceso in procesos] == [0, 0]
    registrados = {t["requerimiento"] for t in talleres.listar(base)}
    assert registrados == {"req-sim-a", "req-sim-b"}


def test_cerrar_todos_apaga_y_libera(tmp_path, monkeypatch):
    monkeypatch.setenv("MESO_TALLER_MAX_ACTIVOS", "2")
    base = tmp_path / "talleres"
    repo = _repo(tmp_path)
    talleres.crear(base, repo, "req-a")
    talleres.crear(base, repo, "req-b")
    resultado = topes.cerrar_todos(base)
    assert resultado["cerrados"] == 2
    assert talleres.listar(base) == []
    assert topes.activos(base) == []


def test_la_cli_cierra_todos(tmp_path, monkeypatch):
    monkeypatch.setenv("MESO_TALLER_BASE", str(tmp_path / "talleres"))
    base = tmp_path / "talleres"
    repo = _repo(tmp_path)
    talleres.crear(base, repo, "req-a")
    proceso = subprocess.run([sys.executable, "taller.py", "cerrar-todos"], input="{}",
                             capture_output=True, text=True, encoding="utf-8",
                             cwd=str(RAIZ),
                             env={**os.environ, "MESO_TALLER_BASE": str(base)})
    assert proceso.returncode == 0, proceso.stderr
    datos = json.loads(proceso.stdout)
    assert datos["ok"] is True and datos["result"]["cerrados"] == 1

# -*- coding: utf-8 -*-
"""Topes: máximo de talleres activos, espera de lugar y apagado al terminar."""
from __future__ import annotations

import pathlib
import subprocess
import threading
import time

import pytest

from meso_taller import talleres, topes
from meso_taller.errores import ErrorTaller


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


def test_el_tope_sale_del_entorno(monkeypatch):
    monkeypatch.delenv("MESO_TALLER_TOPE", raising=False)
    assert topes.tope() == topes.TOPE_POR_DEFECTO
    monkeypatch.setenv("MESO_TALLER_TOPE", "2")
    assert topes.tope() == 2
    monkeypatch.setenv("MESO_TALLER_TOPE", "0")
    assert topes.tope() is None


def test_un_tope_invalido_no_se_ignora(monkeypatch):
    monkeypatch.setenv("MESO_TALLER_TOPE", "dos")
    with pytest.raises(ErrorTaller) as exc:
        topes.tope()
    assert exc.value.codigo == "tope_invalido"


def test_el_tercer_lugar_falla_con_tope_dos(tmp_path):
    base = tmp_path / "base"
    topes.tomar(base, "req-a", tope_=2)
    topes.tomar(base, "req-b", tope_=2)
    with pytest.raises(ErrorTaller) as exc:
        topes.tomar(base, "req-c", tope_=2)
    assert exc.value.codigo == "tope_alcanzado"
    topes.liberar(base, "req-a")
    assert topes.tomar(base, "req-c", tope_=2)["ocupados"] == ["req-b", "req-c"]


def test_liberar_suelta_el_lugar(tmp_path):
    base = tmp_path / "base"
    topes.tomar(base, "req-a", tope_=1)
    topes.liberar(base, "req-a")
    assert topes.ocupados(base) == []


def test_espera_hasta_que_libera_lugar(tmp_path):
    base = tmp_path / "base"
    topes.tomar(base, "req-a", tope_=1)

    def liberar_despues():
        time.sleep(0.15)
        topes.liberar(base, "req-a")

    hilo = threading.Thread(target=liberar_despues)
    hilo.start()
    try:
        topes.tomar(base, "req-b", tope_=1, espera_seg=5)
        assert topes.ocupados(base) == ["req-b"]
    finally:
        hilo.join()


def test_el_taller_espera_si_el_tope_esta_lleno(tmp_path, monkeypatch):
    monkeypatch.setenv("MESO_TALLER_TOPE", "2")
    monkeypatch.setenv("MESO_TALLER_ESPERA_SEG", "0")
    base = tmp_path / "talleres"
    repo = _repo(tmp_path)
    talleres.crear(base, repo, "req-a")
    talleres.crear(base, repo, "req-b")
    with pytest.raises(ErrorTaller) as exc:
        talleres.crear(base, repo, "req-c")
    assert exc.value.codigo == "tope_alcanzado"
    assert topes.ocupados(base) == ["req-a", "req-b"]
    talleres.cerrar(base, "req-a")
    entrada = talleres.crear(base, repo, "req-c")
    assert entrada["requerimiento"] == "req-c"
    assert topes.ocupados(base) == ["req-b", "req-c"]


def test_cerrar_todos_apaga_y_libera(tmp_path):
    base = tmp_path / "talleres"
    repo = _repo(tmp_path)
    talleres.crear(base, repo, "req-a")
    talleres.crear(base, repo, "req-b")
    resultado = topes.cerrar_todos(base)
    assert resultado["cerrados"] == 2
    assert talleres.listar(base) == []
    assert topes.ocupados(base) == []


RAIZ = pathlib.Path(__file__).resolve().parents[1]


def test_la_cli_cierra_todos(tmp_path, monkeypatch):
    import json
    import sys

    monkeypatch.setenv("MESO_TALLER_BASE", str(tmp_path / "talleres"))
    base = tmp_path / "talleres"
    repo = _repo(tmp_path)
    talleres.crear(base, repo, "req-a")
    proceso = subprocess.run([sys.executable, "taller.py", "cerrar-todos"], input="{}",
                             capture_output=True, text=True, encoding="utf-8",
                             cwd=str(RAIZ))
    assert proceso.returncode == 0, proceso.stderr
    datos = json.loads(proceso.stdout)
    assert datos["ok"] is True and datos["result"]["cerrados"] == 1

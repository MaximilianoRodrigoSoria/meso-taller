# -*- coding: utf-8 -*-
"""Entrega del taller: rama commiteada, registro para el publicador y cero push propio."""
from __future__ import annotations

import json
import pathlib
import subprocess

import pytest

from meso_taller import entrega, talleres
from meso_taller.errores import ErrorTaller

AQUI = pathlib.Path(__file__).resolve().parent


def _git(ruta, *args, check=True):
    proceso = subprocess.run(["git", "-C", str(ruta), *args], capture_output=True, text=True,
                             encoding="utf-8")
    if check and proceso.returncode != 0:
        raise AssertionError(f"git {args}: {proceso.stderr}")
    return proceso.stdout.strip()


def _repo_con_remoto(tmp_path) -> tuple[pathlib.Path, pathlib.Path, str]:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "taller@ejemplo")
    _git(repo, "config", "user.name", "Taller")
    (repo / "README.md").write_text("hola\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "inicio")
    remoto = tmp_path / "remoto.git"
    _git(tmp_path, "init", "--bare", str(remoto))
    _git(repo, "remote", "add", "origin", str(remoto))
    return repo, remoto, _git(repo, "rev-parse", "HEAD")


@pytest.fixture()
def taller_armado(tmp_path):
    repo, remoto, sha_base = _repo_con_remoto(tmp_path)
    base = tmp_path / "talleres"
    entrada = talleres.crear(base, repo, "req-uno", sha=sha_base)
    return {"repo": repo, "remoto": remoto, "sha_base": sha_base, "base": base,
            "entrada": entrada, "ruta": pathlib.Path(entrada["ruta"])}


def _commitear(ruta, nombre, texto):
    (ruta / nombre).write_text(texto, encoding="utf-8")
    _git(ruta, "add", ".")
    _git(ruta, "commit", "-m", nombre)
    return _git(ruta, "rev-parse", "HEAD")


def test_la_entrega_lleva_los_dos_shas(taller_armado):
    primero = _commitear(taller_armado["ruta"], "uno.txt", "uno\n")
    segundo = _commitear(taller_armado["ruta"], "dos.txt", "dos\n")
    resultado = entrega.entregar(taller_armado["base"], "req-uno")
    assert resultado["sha_base"] == taller_armado["sha_base"]
    assert resultado["sha_final"] == segundo == _git(taller_armado["ruta"], "rev-parse", "HEAD")
    assert resultado["rama"] == "taller/req-uno"
    assert resultado["repo"] == str(taller_armado["repo"])
    assert primero != segundo


def test_la_entrega_se_escribe_como_json(taller_armado):
    _commitear(taller_armado["ruta"], "uno.txt", "uno\n")
    resultado = entrega.entregar(taller_armado["base"], "req-uno")
    archivo = pathlib.Path(resultado["archivo"])
    assert archivo.is_file()
    datos = json.loads(archivo.read_text(encoding="utf-8"))
    for clave in ("requerimiento", "repo", "rama", "sha_base", "sha_final", "fecha"):
        assert datos[clave], clave


def test_con_cambios_sin_commitear_no_hay_entrega(taller_armado):
    (taller_armado["ruta"] / "borrador.txt").write_text("sin commit\n", encoding="utf-8")
    with pytest.raises(ErrorTaller) as exc:
        entrega.entregar(taller_armado["base"], "req-uno")
    assert exc.value.codigo == "cambios_sin_commitear"
    assert "borrador.txt" in str(exc.value)
    assert not (taller_armado["base"] / "entregas" / "req-uno.json").exists()


def _literales(ruta: pathlib.Path):
    """Los textos literales del código, sin contar los docstrings."""
    import ast

    arbol = ast.parse(ruta.read_text(encoding="utf-8"))
    docstrings = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            primero = nodo.body[0] if nodo.body else None
            if isinstance(primero, ast.Expr) and isinstance(primero.value, ast.Constant):
                docstrings.add(id(primero.value))
    return [nodo.value for nodo in ast.walk(arbol)
            if isinstance(nodo, ast.Constant) and isinstance(nodo.value, str)
            and id(nodo) not in docstrings]


def test_el_taller_no_tiene_push_en_sus_comandos():
    for ruta in [*(AQUI.parent / "meso_taller").glob("*.py"), AQUI.parent / "taller.py"]:
        for literal in _literales(ruta):
            assert "push" not in literal.lower(), (ruta.name, literal[:60])


def test_el_publicador_de_prueba_pushea_la_entrega(taller_armado):
    from publicador_falso import publicar

    _commitear(taller_armado["ruta"], "uno.txt", "uno\n")
    resultado = entrega.entregar(taller_armado["base"], "req-uno")
    publicado = publicar(resultado)
    assert publicado["ok"], publicado["salida"]
    en_remoto = _git(taller_armado["remoto"], "rev-parse", "taller/req-uno")
    assert en_remoto == resultado["sha_final"]

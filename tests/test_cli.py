# -*- coding: utf-8 -*-
"""La CLI del taller: JSON por stdio, códigos de salida y el manifiesto."""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from meso_taller import cli, talleres

from conftest import correr_git


@pytest.fixture()
def correr(monkeypatch, capsys, base):
    """Corre la CLI en proceso, con la base ya aislada por `base`."""

    def ejecutar(op, payload=None):
        crudo = "" if payload is None else json.dumps(payload)
        monkeypatch.setattr(sys, "stdin", io.StringIO(crudo))
        codigo = cli.main([op])
        salida = capsys.readouterr().out
        return codigo, json.loads(salida)

    return ejecutar


def test_salud(correr):
    codigo, salida = correr("salud")
    assert codigo == 0
    assert salida["api"] == "taller:salud"
    assert salida["result"]["modulo"] == "taller"
    assert salida["result"]["git"] is True


def test_crear_listar_y_estado(correr, repo):
    codigo, salida = correr("crear", {"repo": str(repo), "requerimiento": "req-cli"})
    assert codigo == 0, salida
    assert salida["result"]["rama"] == "taller/req-cli"
    _, listado = correr("listar")
    assert [t["requerimiento"] for t in listado["result"]["talleres"]] == ["req-cli"]
    _, unico = correr("estado", {"requerimiento": "req-cli"})
    assert unico["result"]["existe"] is True


def test_cerrar_por_cli(correr, repo):
    correr("crear", {"repo": str(repo), "requerimiento": "req-cli-cerrar"})
    codigo, salida = correr("cerrar", {"requerimiento": "req-cli-cerrar",
                                       "borrar_rama": True})
    assert codigo == 0
    assert salida["result"]["cerrado"] is True
    assert talleres.listar(cli._base()) == []


def test_entorno_dice_como_probar_sin_correr_nada(correr, repo):
    (repo / "pyproject.toml").write_text(
        '[project]\nname = "x"\nrequires-python = ">=3.12"\n', encoding="utf-8")
    correr_git("add", ".", cwd=repo)
    correr_git("commit", "-q", "-m", "python", cwd=repo)
    correr("crear", {"repo": str(repo), "requerimiento": "req-entorno"})
    codigo, salida = correr("entorno", {"requerimiento": "req-entorno"})
    assert codigo == 0, salida
    assert salida["api"] == "taller:entorno"
    assert salida["result"]["detectado"]["perfil"] == "python312"
    assert f"{salida['result']['ruta']}:/taller" in salida["result"]["comandos"][0]


def test_entorno_sin_stack_declarado_sale_1(correr, repo):
    correr("crear", {"repo": str(repo), "requerimiento": "req-sin-stack"})
    codigo, salida = correr("entorno", {"requerimiento": "req-sin-stack"})
    assert codigo == 1
    assert salida["code"] == "stack_desconocido"


def test_el_pedido_se_lee_en_utf8_aunque_la_consola_no(tmp_path):
    raiz = Path(__file__).resolve().parents[1]
    pedido = json.dumps({"repo": str(tmp_path / "año"), "requerimiento": "req-utf8"},
                        ensure_ascii=False).encode("utf-8")
    proceso = subprocess.run(
        [sys.executable, str(raiz / "taller.py"), "crear"], input=pedido, capture_output=True,
        env={**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0",
             "MESO_TALLER_BASE": str(tmp_path / "talleres")})
    salida = json.loads(proceso.stdout.decode("utf-8"))
    assert salida["code"] == "repo_no_existe"
    assert "año" in salida["mensaje"]


def test_estado_inexistente_sale_1(correr):
    codigo, salida = correr("estado", {"requerimiento": "no-existe"})
    assert codigo == 1
    assert salida["code"] == "no_existe"


def test_entrada_invalida_sale_2(correr):
    codigo, salida = correr("crear", {})
    assert codigo == 2
    assert salida["code"] == "uso_invalido"
    assert "repo" in salida["mensaje"]


def test_entrada_que_no_es_json(monkeypatch, capsys, base):
    monkeypatch.setattr(sys, "stdin", io.StringIO("no es json"))
    codigo = cli.main(["listar"])
    salida = json.loads(capsys.readouterr().out)
    assert codigo == 2
    assert salida["code"] == "uso_invalido"


def test_el_manifiesto_es_coherente():
    raiz = Path(__file__).resolve().parents[1]
    datos = json.loads((raiz / "module.json").read_text(encoding="utf-8"))
    assert datos["id"] == "taller"
    assert datos["version"] == cli.__version__
    assert datos["components"][0]["entrada"]["args"] == ["taller.py"]
    assert datos["permissions"] == {"network": False, "filesystem": True}
    verbos = {cap["verbo"] for cap in datos["capacidades"]}
    assert {f"taller:{op}" for op in cli.OPERACIONES if op != "salud"} <= verbos

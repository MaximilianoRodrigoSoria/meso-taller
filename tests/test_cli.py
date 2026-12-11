# -*- coding: utf-8 -*-
"""La CLI del taller: JSON por stdio, códigos de salida y el manifiesto."""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import pytest

from meso_taller import cli, talleres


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

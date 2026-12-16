# -*- coding: utf-8 -*-
"""Cola de talleres sobre transporte: con tope 2, el tercero espera y toma al liberarse uno."""
from __future__ import annotations

import pathlib

import pytest

from meso_taller import cola

TRANSPORTE = pathlib.Path(__file__).resolve().parents[2] / "meso-transporte" / "transporte.py"

pytestmark = pytest.mark.skipif(not TRANSPORTE.is_file(), reason="falta el módulo meso-transporte")


@pytest.fixture()
def entorno(tmp_path, monkeypatch):
    """Un hogar de transporte temporal y el tope en dos; nunca la cola viva."""
    monkeypatch.setenv("MESO_TRANSPORTE_BASE", str(tmp_path / "transporte"))
    monkeypatch.setenv("MESO_TRANSPORTE_ENTRADA", str(TRANSPORTE))
    monkeypatch.setenv("MESO_TALLER_MAX_ACTIVOS", "2")
    return tmp_path / "talleres"


def test_el_tercero_espera_y_toma_el_lugar_al_liberarse_uno(entorno):
    assert cola.pedir(entorno, "r1")["estado"] == "activo"
    assert cola.pedir(entorno, "r2")["estado"] == "activo"
    tercero = cola.pedir(entorno, "r3")
    assert tercero == {"requerimiento": "r3", "estado": "en_espera", "posicion": 1}
    assert cola.activos() == ["r1", "r2"]

    salida = cola.liberar(entorno, "r1")

    assert salida["promovidos"] == ["r3"]
    assert cola.activos() == ["r2", "r3"]


def test_pedir_dos_veces_es_idempotente_y_respeta_el_orden(entorno):
    cola.pedir(entorno, "a")
    cola.pedir(entorno, "b")
    assert cola.pedir(entorno, "c")["posicion"] == 1
    assert cola.pedir(entorno, "d")["posicion"] == 2
    assert cola.pedir(entorno, "c")["posicion"] == 1
    assert cola.pedir(entorno, "a")["estado"] == "activo"
    assert cola.liberar(entorno, "b")["promovidos"] == ["c"]
    assert cola.liberar(entorno, "a")["promovidos"] == ["d"]


def test_sin_tope_no_hay_espera(entorno, monkeypatch):
    monkeypatch.setenv("MESO_TALLER_MAX_ACTIVOS", "0")
    assert all(cola.pedir(entorno, f"x{i}")["estado"] == "activo" for i in range(4))

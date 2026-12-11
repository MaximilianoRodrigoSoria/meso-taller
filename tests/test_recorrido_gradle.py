# -*- coding: utf-8 -*-
"""Recorrido completo sobre un proyecto Gradle real: detectar → armar comando → correr → probar.

Necesita red (baja Gradle y las dependencias de Maven Central) y Docker: se habilita con
`MESO_TALLER_RED=1`. El proyecto se copia a un temporal para no dejar `build/` en el repo.
"""
from __future__ import annotations

import os
import pathlib
import shutil
import subprocess

import pytest

from meso_taller import entorno

RED = os.environ.get("MESO_TALLER_RED") == "1"

pytestmark = [
    pytest.mark.skipif(shutil.which("docker") is None, reason="sin docker"),
    pytest.mark.skipif(not RED, reason="necesita red: MESO_TALLER_RED=1"),
]

EJEMPLO = pathlib.Path(__file__).resolve().parent / "ejemplo" / "java-gradle"


def test_detecta_el_ejemplo_como_java17():
    detectado = entorno.detectar(EJEMPLO)
    assert detectado["perfil"] == "java17"
    assert "sourceCompatibility" in detectado["evidencia"]


def test_el_recorrido_completo_compila_y_pasa_los_tests(tmp_path):
    proyecto = tmp_path / "proyecto"
    shutil.copytree(EJEMPLO, proyecto)
    plan = entorno.plan(proyecto, proyecto)
    assert plan["detectado"]["perfil"] == "java17"
    assert plan["wrapper"] is False
    assert all(orden[0] == "docker" for orden in plan["comandos"])
    for orden in plan["comandos"]:
        salida = subprocess.run(orden, capture_output=True, text=True, encoding="utf-8",
                                timeout=900)
        assert salida.returncode == 0, (salida.stdout[-2000:], salida.stderr[-2000:])

# -*- coding: utf-8 -*-
"""Testcontainers adentro del taller: el contenedor hermano se alcanza desde adentro.

Necesita red y Docker (`MESO_TALLER_RED=1`). Caso negativo: sin el HOST_OVERRIDE la conexión
falla, lo que demuestra que la variable importa. Al final no debe quedar contenedor vivo.
"""
from __future__ import annotations

import os
import pathlib
import shutil
import subprocess

import pytest

from meso_taller import entorno, servicios

RED = os.environ.get("MESO_TALLER_RED") == "1"
EJEMPLO = pathlib.Path(__file__).resolve().parent / "ejemplo" / "java-testcontainers"
IMAGEN = entorno.PERFILES["java17"]["imagen"]


def _hay_docker() -> bool:
    if shutil.which("docker") is None:
        return False
    return subprocess.run(["docker", "info"], capture_output=True).returncode == 0


pytestmark = [
    pytest.mark.skipif(not _hay_docker(), reason="sin docker o sin daemon"),
    pytest.mark.skipif(not RED, reason="necesita red: MESO_TALLER_RED=1"),
]


def _comando(proyecto: pathlib.Path, *,
             con_override: bool) -> list[str]:
    extras = ["-v", f"{servicios.socket_docker()}:/var/run/docker.sock",
              "--add-host=host.docker.internal:host-gateway"]
    if con_override:
        extras += ["-e", "TESTCONTAINERS_HOST_OVERRIDE=host.docker.internal"]
    return ["docker", "run", "--rm", *extras, "-v", f"{proyecto}:/taller",
            "-w", "/taller", IMAGEN, "gradle", "test", "--no-daemon", "--console=plain"]


def _correr(comando: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(comando, capture_output=True, text=True, encoding="utf-8",
                          timeout=1800)


def _proyecto(tmp_path: pathlib.Path) -> pathlib.Path:
    destino = tmp_path / "proyecto"
    shutil.copytree(EJEMPLO, destino)
    return destino


def test_el_taller_levanta_un_contenedor_hermano(tmp_path):
    proyecto = _proyecto(tmp_path)
    detectado = entorno.detectar(proyecto)
    assert detectado["perfil"] == "java17"
    salida = _correr(_comando(proyecto, con_override=True))
    assert salida.returncode == 0, (salida.stdout[-3000:], salida.stderr[-3000:])


def test_sin_host_override_no_alcanza_al_hermano(tmp_path):
    proyecto = _proyecto(tmp_path)
    salida = _correr(_comando(proyecto, con_override=False))
    assert salida.returncode != 0


def test_no_quedan_contenedores_de_la_prueba():
    import time

    limite = time.time() + 90
    vivos = "?"
    while time.time() < limite:
        salida = subprocess.run(["docker", "ps", "-q", "--filter",
                                 "label=org.testcontainers=true"],
                                capture_output=True, text=True)
        vivos = salida.stdout.strip()
        if not vivos:
            return
        time.sleep(3)
    assert vivos == "", f"quedaron contenedores de Testcontainers: {vivos}"

# -*- coding: utf-8 -*-
"""El Compose del taller levanta una base real y responde.

Se saltea si no hay Docker. Levanta postgres únicamente para este requerimiento, espera el
healthcheck, hace una consulta y apaga con `down -v` (el volumen es del taller, no de nadie más).
"""
from __future__ import annotations

import shutil
import subprocess
import time

import pytest

from meso_taller import servicios

def _hay_docker() -> bool:
    if shutil.which("docker") is None:
        return False
    return subprocess.run(["docker", "info"], capture_output=True).returncode == 0


pytestmark = pytest.mark.skipif(not _hay_docker(), reason="sin docker o sin daemon")

REQ = "prueba-integracion"
PROYECTO = f"meso-taller-{REQ}"
CONTENEDOR = f"meso-taller-{REQ}-postgres"


def _docker(*args: str, timeout: int = 120):
    return subprocess.run(["docker", *args], capture_output=True, text=True, timeout=timeout)


def _esperar_base() -> bool:
    for _ in range(30):
        if _docker("exec", CONTENEDOR, "pg_isready", "-U", "postgres").returncode == 0:
            return True
        time.sleep(2)
    return False


def test_postgres_del_taller_responde(tmp_path):
    archivo = tmp_path / "compose.yml"
    archivo.write_text(servicios.compose(REQ, ["postgres"]), encoding="utf-8")
    comando = ["compose", "-f", str(archivo), "-p", PROYECTO]
    _docker(*comando, "down", "-v")
    try:
        arriba = _docker(*comando, "up", "-d", timeout=180)
        assert arriba.returncode == 0, arriba.stderr
        assert _esperar_base(), "la base no quedó lista"
        consulta = _docker("exec", CONTENEDOR, "psql", "-U", "postgres", "-d",
                           "meso_taller", "-tAc", "select 1")
        assert consulta.returncode == 0, consulta.stderr
        assert consulta.stdout.strip() == "1"
    finally:
        _docker(*comando, "down", "-v", timeout=180)

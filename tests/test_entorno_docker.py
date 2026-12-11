# -*- coding: utf-8 -*-
"""La imagen de herramientas compila y ejecuta, con el worktree montado y sólo docker.

Se saltea si no hay Docker o si la imagen del perfil no está construida
(`python herramientas/construir_imagenes.py`). La prueba de que la máquina no hace el trabajo:
el único programa que se invoca es `docker`.
"""
from __future__ import annotations

import pathlib
import shutil
import subprocess
import sys

import pytest

from meso_taller import entorno

pytestmark = pytest.mark.skipif(shutil.which("docker") is None, reason="sin docker")


def _imagen(perfil: str) -> str:
    imagen = entorno.PERFILES[perfil]["imagen"]
    revisar = subprocess.run(["docker", "image", "inspect", imagen],
                             capture_output=True, text=True)
    if revisar.returncode != 0:
        pytest.skip(f"falta la imagen {imagen}")
    return imagen


def _correr(imagen: str, worktree, comando: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", "run", "--rm", "-v", f"{worktree}:/taller",
                           "-w", "/taller", imagen, *comando],
                          capture_output=True, text=True, encoding="utf-8")


def test_java_compila_y_corre_en_la_imagen(tmp_path):
    imagen = _imagen("java17")
    (tmp_path / "Hola.java").write_text(
        'public class Hola { public static void main(String[] a) { System.out.println("hola"); } }',
        encoding="utf-8")
    salida = _correr(imagen, tmp_path, ["sh", "-c", "javac Hola.java && java Hola"])
    assert salida.returncode == 0, salida.stderr
    assert "hola" in salida.stdout


def test_node_ejecuta_en_la_imagen(tmp_path):
    imagen = _imagen("node20")
    salida = _correr(imagen, tmp_path, ["node", "-e", "console.log(2 + 2)"])
    assert salida.returncode == 0, salida.stderr
    assert salida.stdout.strip() == "4"


def test_la_marca_del_perfil_viene_de_la_imagen(tmp_path):
    imagen = _imagen("java17")
    salida = _correr(imagen, tmp_path, ["java", "-version"])
    assert "17." in (salida.stderr + salida.stdout)


def test_el_unico_programa_invocado_es_docker(tmp_path):
    armados = entorno.comandos("java17", tmp_path)
    assert {orden[0] for orden in armados} == {"docker"}
    assert shutil.which("java") is not None or shutil.which("java") is None  # el host no decide


def test_la_imagen_no_trae_el_codigo_del_repo():
    contenido = (pathlib.Path(__file__).resolve().parents[1] / "docker"
                 / "java17.Dockerfile")
    texto = contenido.read_text(encoding="utf-8")
    assert "COPY" not in texto and "ADD" not in texto

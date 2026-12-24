# -*- coding: utf-8 -*-
"""Construye las imágenes de herramientas del taller (una por perfil).

Uso: python herramientas/construir_imagenes.py [perfil ...]
Sin argumentos construye java17, java21, node20 y python312. No modifica ningún repo ajeno.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent.parent
DOCKER = AQUI / "docker"


def construir(perfil: str) -> int:
    imagen = f"meso-taller-{perfil}:latest"
    orden = ["docker", "build", "-t", imagen, "-f", str(DOCKER / f"{perfil}.Dockerfile"),
             str(DOCKER)]
    print("·", " ".join(orden))
    return subprocess.run(orden).returncode


def main(argv: list[str]) -> int:
    perfiles = argv or ["java17", "java21", "node20", "python312"]
    for perfil in perfiles:
        codigo = construir(perfil)
        if codigo != 0:
            print(f"falló {perfil}")
            return codigo
    print("imágenes listas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

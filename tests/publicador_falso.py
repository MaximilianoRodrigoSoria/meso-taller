# -*- coding: utf-8 -*-
"""Publicador de prueba: lee una `entrega` y pushea la rama al remoto. El taller no lo hace."""
from __future__ import annotations

import subprocess


def publicar(entrega: dict, remoto: str = "origin") -> dict:
    proceso = subprocess.run(["git", "-C", entrega["repo"], "push", remoto, entrega["rama"]],
                             capture_output=True, text=True, encoding="utf-8")
    return {"ok": proceso.returncode == 0, "salida": (proceso.stdout + proceso.stderr).strip(),
            "rama": entrega["rama"], "sha_final": entrega["sha_final"]}

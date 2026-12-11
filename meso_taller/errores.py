# -*- coding: utf-8 -*-
"""Errores del taller: códigos estables y mensajes en castellano, nunca un traceback."""
from __future__ import annotations


class ErrorTaller(Exception):
    """Base: todo error de negocio lleva un `codigo` estable."""

    def __init__(self, codigo: str, mensaje: str) -> None:
        super().__init__(mensaje)
        self.codigo = codigo


class ErrorUso(ErrorTaller):
    """Argumento o entrada mal usada: código 2."""

    def __init__(self, mensaje: str) -> None:
        super().__init__("uso_invalido", mensaje)

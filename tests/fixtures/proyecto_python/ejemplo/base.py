# -*- coding: utf-8 -*-
"""Consulta mínima contra la base del taller."""
from __future__ import annotations


def consultar_base(conexion: str) -> tuple[str, int]:
    """Conecta a Postgres y devuelve el nombre de la base y el resultado de `select 1`."""
    import psycopg

    with psycopg.connect(conexion) as con:
        with con.cursor() as cursor:
            cursor.execute("select current_database(), 1")
            fila = cursor.fetchone()
    return fila[0], fila[1]

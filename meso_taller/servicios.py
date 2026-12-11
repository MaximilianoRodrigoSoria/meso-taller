# -*- coding: utf-8 -*-
"""Servicios por taller: Compose con base de datos y broker, y la puerta a Testcontainers.

El servicio no se construye a mano: se declara en un Compose por requerimiento, con puertos
deterministas para que dos talleres no choquen, volumen propio y datos de semilla opcionales.
Testcontainers se habilita montando el socket de Docker (decisión de la etapa 2).
"""
from __future__ import annotations

import os
import zlib

SERVICIOS = {
    "postgres": {
        "imagen": "postgres:15-alpine",
        "puerto": 5432,
        "volumen": "/var/lib/postgresql/data",
        "salud": '["CMD-SHELL", "pg_isready -U {usuario}"]',
    },
    "rabbitmq": {
        "imagen": "rabbitmq:3-management-alpine",
        "puerto": 5672,
        "volumen": "/var/lib/rabbitmq",
        "salud": '["CMD", "rabbitmq-diagnostics", "-q", "ping"]',
    },
}
SOCKET_POR_DEFECTO = "/var/run/docker.sock"
RANGO_PUERTOS = (20000, 29999)


class ErrorServicios(ValueError):
    def __init__(self, codigo: str, mensaje: str) -> None:
        super().__init__(mensaje)
        self.codigo = codigo


def puerto_de(requerimiento: str, servicio: str, usados: set[int] | None = None) -> int:
    """Puerto determinista por requerimiento y servicio, dentro del rango del taller."""
    if servicio not in SERVICIOS:
        raise ErrorServicios("servicio_desconocido",
                             f"servicio desconocido: {servicio!r}; válidos: "
                             + ", ".join(sorted(SERVICIOS)))
    base = RANGO_PUERTOS[0] + zlib.crc32(f"{requerimiento}/{servicio}".encode("utf-8")) % 9000
    puerto = base
    usados = usados if usados is not None else set()
    while puerto in usados:
        puerto += 1
    usados.add(puerto)
    return puerto


def socket_docker() -> str:
    return os.environ.get("MESO_TALLER_DOCKER_SOCKET") or SOCKET_POR_DEFECTO


def compose(requerimiento: str, servicios: list[str] | tuple[str, ...],
            semilla: str | None = None, entorno: dict | None = None) -> str:
    """El Compose del taller: un servicio por nombre, volumen propio y salud."""
    pedidos = list(dict.fromkeys(servicios))
    if not pedidos:
        raise ErrorServicios("sin_servicios", "el taller no pidió ningún servicio")
    entorno = entorno or {}
    usados: set[int] = set()
    bloques = []
    for servicio in pedidos:
        definicion = SERVICIOS.get(servicio)
        if definicion is None:
            raise ErrorServicios("servicio_desconocido", f"servicio desconocido: {servicio!r}")
        puerto = puerto_de(requerimiento, servicio, usados)
        usuario = entorno.get("usuario", "postgres")
        password = entorno.get("password", "postgres")
        nombre = entorno.get("base", "meso_taller")
        lineas = [f"  {servicio}:",
                  f"    image: {definicion['imagen']}",
                  f"    container_name: meso-taller-{requerimiento}-{servicio}"]
        if servicio == "postgres":
            lineas += ["    environment:",
                       f"      POSTGRES_USER: {usuario}",
                       f"      POSTGRES_PASSWORD: {password}",
                       f"      POSTGRES_DB: {nombre}"]
        lineas += ["    ports:",
                   f"      - \"127.0.0.1:{puerto}:{definicion['puerto']}\"",
                   "    volumes:",
                   f"      - meso-taller-{requerimiento}-{servicio}:{definicion['volumen']}"]
        if servicio == "postgres" and semilla:
            lineas.append(f"      - {semilla}:/docker-entrypoint-initdb.d:ro")
        lineas += ["    healthcheck:",
                   f"      test: {definicion['salud'].format(usuario=usuario)}",
                   "      interval: 5s",
                   "      retries: 10"]
        bloques.append("\n".join(lineas))
    cabecera = f"name: meso-taller-{requerimiento}"
    volumenes = "\n".join(f"  meso-taller-{requerimiento}-{s}:" for s in pedidos)
    return cabecera + "\nservices:\n" + "\n".join(bloques) + "\nvolumes:\n" + volumenes + "\n"


def comando_apagar(archivo: str | Path, proyecto: str) -> list[str]:
    """`down` SIN `-v`: conserva volúmenes con nombre y cachés del taller."""
    return ["docker", "compose", "-f", str(archivo), "-p", proyecto, "down"]


def comandos(requerimiento: str, servicios: list[str] | tuple[str, ...],
             archivo: str, semilla: str | None = None,
             entorno: dict | None = None) -> dict:
    """Los comandos de Compose para levantar y apagar; el único ejecutable es `docker`."""
    texto = compose(requerimiento, servicios, semilla, entorno)
    return {"archivo": texto,
            "componer": ["docker", "compose", "-f", archivo, "-p", f"meso-taller-{requerimiento}"],
            "levantar": ["docker", "compose", "-f", archivo, "-p", f"meso-taller-{requerimiento}",
                         "up", "-d"],
            "apagar": ["docker", "compose", "-f", archivo, "-p", f"meso-taller-{requerimiento}",
                       "down", "-v"],
            "testcontainers": ["-v", f"{socket_docker()}:/var/run/docker.sock",
                              "-e", "TESTCONTAINERS_HOST_OVERRIDE=host.docker.internal",
                              "--add-host=host.docker.internal:host-gateway"]}

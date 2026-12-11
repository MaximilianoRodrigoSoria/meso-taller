# -*- coding: utf-8 -*-
"""Servicios del taller: Compose por requerimiento, puertos deterministas y socket."""
from __future__ import annotations

import pytest

from meso_taller import servicios


def test_un_servicio_desconocido_no_arma_compose():
    with pytest.raises(servicios.ErrorServicios):
        servicios.compose("req-1", ["redis"])


def test_sin_servicios_no_hay_compose():
    with pytest.raises(servicios.ErrorServicios):
        servicios.compose("req-1", [])


def test_el_compose_trae_la_base_y_su_volumen():
    texto = servicios.compose("req-1", ["postgres"])
    assert "postgres:15-alpine" in texto
    assert "meso-taller-req-1-postgres:/var/lib/postgresql/data" in texto
    assert "pg_isready" in texto


def test_el_puerto_es_determinista_y_entre_requerimientos():
    primero = servicios.puerto_de("req-1", "postgres")
    segundo = servicios.puerto_de("req-1", "postgres")
    otro = servicios.puerto_de("req-2", "postgres")
    assert primero == segundo
    assert primero != otro
    assert 20000 <= primero <= 29999


def test_dos_servicios_no_comparten_puerto():
    texto = servicios.compose("req-9", ["postgres", "rabbitmq"])
    puertos = [linea for linea in texto.splitlines() if "127.0.0.1:" in linea]
    assert len(puertos) == 2
    assert len({linea.split(":")[1] for linea in puertos}) == 2


def test_la_semilla_se_monta_solo_en_postgres():
    texto = servicios.compose("req-3", ["postgres"], semilla="/datos/semilla")
    assert "/datos/semilla:/docker-entrypoint-initdb.d:ro" in texto


def test_solo_docker_en_los_comandos():
    armados = servicios.comandos("req-1", ["postgres"], "compose.yml")
    assert armados["levantar"][0] == "docker"
    assert armados["apagar"][0] == "docker"
    assert "up" in armados["levantar"] and "down" in armados["apagar"]


def test_testcontainers_usa_el_socket(monkeypatch):
    monkeypatch.setenv("MESO_TALLER_DOCKER_SOCKET", "/run/docker.sock")
    armados = servicios.comandos("req-1", ["postgres"], "compose.yml")
    assert armados["testcontainers"][:2] == ["-v", "/run/docker.sock:/var/run/docker.sock"]


def test_la_salud_de_rabbitmq_es_la_suya():
    texto = servicios.compose("req-4", ["rabbitmq"])
    assert "rabbitmq:3-management-alpine" in texto
    assert "rabbitmq-diagnostics" in texto

def test_testcontainers_ve_a_los_hermanos_por_host_docker_internal(monkeypatch):
    monkeypatch.delenv("MESO_TALLER_DOCKER_SOCKET", raising=False)
    armados = servicios.comandos("req-1", ["postgres"], "compose.yml")
    assert "-e" in armados["testcontainers"]
    assert "TESTCONTAINERS_HOST_OVERRIDE=host.docker.internal" in armados["testcontainers"]
    assert "--add-host=host.docker.internal:host-gateway" in armados["testcontainers"]

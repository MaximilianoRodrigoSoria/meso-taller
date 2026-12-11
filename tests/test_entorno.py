# -*- coding: utf-8 -*-
"""Entorno por stack: detección explícita, perfil, comandos Docker y trampa de Windows."""
from __future__ import annotations

import pytest

from meso_taller import entorno


def repo(tmp_path, archivos: dict) -> "entorno.Path":
    for nombre, contenido in archivos.items():
        (tmp_path / nombre).write_text(contenido, encoding="utf-8")
    return tmp_path


def test_detecta_java_17_por_maven_release(tmp_path):
    detectado = entorno.detectar(repo(tmp_path, {
        "pom.xml": "<project><properties><maven.compiler.release>17</maven.compiler.release>"
                   "</properties></project>"}))
    assert detectado["perfil"] == "java17"
    assert detectado["evidencia"] == "pom.xml:maven.compiler"


def test_detecta_java_21_por_toolchain_de_gradle(tmp_path):
    detectado = entorno.detectar(repo(tmp_path, {
        "build.gradle": "java { toolchain { languageVersion = JavaLanguageVersion.of(21) } }"}))
    assert detectado["perfil"] == "java21"
    assert "toolchain" in detectado["evidencia"]


def test_detecta_java_por_source_compatibility(tmp_path):
    detectado = entorno.detectar(repo(tmp_path, {
        "build.gradle.kts": "java { sourceCompatibility = JavaVersion.VERSION_17 }"}))
    assert detectado["perfil"] == "java17"


def test_detecta_node_por_nvmrc(tmp_path):
    assert entorno.detectar(repo(tmp_path, {".nvmrc": "20\n"}))["perfil"] == "node20"


def test_detecta_node_por_engines(tmp_path):
    detectado = entorno.detectar(repo(tmp_path, {
        "package.json": '{"engines": {"node": ">=20.11"}}'}))
    assert detectado["perfil"] == "node20"
    assert detectado["gestor"] == "npm"


def test_el_gestor_sale_de_package_manager(tmp_path):
    detectado = entorno.detectar(repo(tmp_path, {
        ".nvmrc": "20", "package.json": '{"packageManager": "pnpm@9.12.0"}'}))
    assert detectado["gestor"] == "pnpm"


def test_sin_declaracion_no_adivina(tmp_path):
    with pytest.raises(entorno.ErrorEntorno) as exc:
        entorno.detectar(repo(tmp_path, {"README.md": "hola"}))
    assert exc.value.codigo == "stack_desconocido"
    assert "pom.xml" in str(exc.value)


def test_una_version_no_soportada_falla(tmp_path):
    with pytest.raises(entorno.ErrorEntorno):
        entorno.detectar(repo(tmp_path, {
            "pom.xml": "<project><properties><maven.compiler.release>11</maven.compiler.release>"
                       "</properties></project>"}))
    with pytest.raises(entorno.ErrorEntorno):
        entorno.detectar(repo(tmp_path, {".nvmrc": "18"}))


def test_gradlew_con_crlf_se_detecta_y_falla(tmp_path):
    (tmp_path / "gradlew").write_bytes(b"#!/bin/sh\r\necho hola\r\n")
    assert entorno.gradlew_con_crlf(tmp_path) is True
    with pytest.raises(entorno.ErrorEntorno) as exc:
        entorno.validar_gradlew(tmp_path)
    assert exc.value.codigo == "gradlew_crlf"
    assert "CRLF" in str(exc.value)


def test_gradlew_con_lf_no_falla(tmp_path):
    (tmp_path / "gradlew").write_bytes(b"#!/bin/sh\necho hola\n")
    assert entorno.gradlew_con_crlf(tmp_path) is False
    entorno.validar_gradlew(tmp_path)


def test_los_comandos_solo_invocan_docker(tmp_path):
    armados = entorno.comandos("java17", tmp_path)
    assert armados and all(orden[0] == "docker" for orden in armados)
    linea = " ".join(armados[0])
    assert f"{tmp_path}:/taller" in linea
    assert "meso-taller-gradle:/home/gradle/.gradle" in linea
    assert armados[0][-2:] == ["./gradlew", "test"]


def test_el_espejo_se_pasa_como_variable(tmp_path):
    armados = entorno.comandos("node20", tmp_path,
                               {entorno.MIRROR_NPM: "https://npm.interno/"})
    linea = " ".join(armados[0])
    assert f"{entorno.MIRROR_NPM}=https://npm.interno/" in linea


def test_el_espejo_sale_del_entorno(monkeypatch, tmp_path):
    monkeypatch.setenv(entorno.MIRROR_MAVEN, "https://maven.interno/")
    armados = entorno.comandos("java21", tmp_path, entorno.espejo())
    assert "https://maven.interno/" in " ".join(armados[0])


def test_un_perfil_desconocido_no_arma_comandos(tmp_path):
    with pytest.raises(entorno.ErrorEntorno):
        entorno.comandos("java8", tmp_path)


def test_el_plan_junta_deteccion_y_comandos(tmp_path):
    (tmp_path / "pom.xml").write_text(
        "<project><properties><maven.compiler.release>17</maven.compiler.release></properties>"
        "</project>", encoding="utf-8")
    plan = entorno.plan(tmp_path, tmp_path / "worktree")
    assert plan["detectado"]["perfil"] == "java17"
    assert plan["solo_docker"] is True
    assert plan["comandos"]


def test_sin_java_ni_node_informa_lo_que_hay(monkeypatch):
    monkeypatch.setattr("shutil.which", lambda nombre: None)
    assert entorno.sin_java_ni_node() == {"java": None, "node": None}

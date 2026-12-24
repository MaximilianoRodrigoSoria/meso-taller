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


def pyproject(cuerpo: str = "", requiere: str = ">=3.11") -> dict:
    return {"pyproject.toml": f'[project]\nname = "x"\nrequires-python = "{requiere}"\n{cuerpo}'}


@pytest.mark.parametrize("rango", [
    ">=3.11", ">=3.12", ">=3.12.4", ">=3.9,<4", ">=3.10, <3.13", "~=3.11", "~=3.12.1",
    "==3.12.*", ">=3.8,!=3.9.*", ">=3"])
def test_detecta_python_por_requires_python(tmp_path, rango):
    detectado = entorno.detectar(repo(tmp_path, pyproject(requiere=rango)))
    assert detectado == {"perfil": "python312", "version": "3.12",
                         "evidencia": "pyproject.toml:requires-python"}


@pytest.mark.parametrize("rango", [
    ">=3.13", "<3.12", ">3.12", ">=3.8,<3.12", "~=3.11.2", "==3.11.*", "!=3.12.*", "<=3.12",
    "cualquiera"])
def test_un_rango_que_python_312_no_cumple_falla(tmp_path, rango):
    with pytest.raises(entorno.ErrorEntorno) as exc:
        entorno.detectar(repo(tmp_path, pyproject(requiere=rango)))
    assert exc.value.codigo == "version_no_soportada"


def test_python_version_manda_sobre_el_rango(tmp_path):
    repo(tmp_path, {**pyproject(), ".python-version": "# fijada\n3.12.4\n"})
    assert entorno.detectar(tmp_path)["evidencia"] == ".python-version"
    (tmp_path / ".python-version").write_text("3.13\n", encoding="utf-8")
    with pytest.raises(entorno.ErrorEntorno) as exc:
        entorno.detectar(tmp_path)
    assert exc.value.codigo == "version_no_soportada"


def test_un_pyproject_sin_version_no_adivina(tmp_path):
    with pytest.raises(entorno.ErrorEntorno) as exc:
        entorno.detectar(repo(tmp_path, {"pyproject.toml": "[tool.ruff]\nline-length = 100\n"}))
    assert exc.value.codigo == "stack_desconocido"
    assert "pyproject.toml" in str(exc.value)


def test_un_pyproject_roto_se_dice(tmp_path):
    with pytest.raises(entorno.ErrorEntorno) as exc:
        entorno.detectar(repo(tmp_path, {"pyproject.toml": "[project\n"}))
    assert exc.value.codigo == "pyproject_invalido"


def test_node_sigue_mandando_en_un_repo_mixto(tmp_path):
    assert entorno.detectar(repo(tmp_path, {**pyproject(), ".nvmrc": "20"}))["perfil"] == "node20"


def test_python_instala_lo_declarado_y_corre_pytest(tmp_path):
    repo(tmp_path, pyproject('dependencies = ["cel-python>=0.2"]\n'
                             '[project.optional-dependencies]\n'
                             'dev = ["pytest>=8", "cel-python>=0.2"]\ndocs = ["sphinx"]\n'))
    assert entorno.comando_python(tmp_path) == [
        "sh", "-c", "python -m pip install --quiet 'cel-python>=0.2' 'pytest>=8' "
                    "&& python -m pytest"]


def test_python_sin_pytest_usa_unittest(tmp_path):
    repo(tmp_path, {**pyproject(), "requirements.txt": "psycopg>=3\n"})
    assert entorno.comando_python(tmp_path)[2] == (
        "python -m pip install --quiet -r requirements.txt && python -m unittest discover")


def test_python_con_pytest_configurado_pero_sin_declarar_lo_instala(tmp_path):
    repo(tmp_path, {**pyproject(), "pytest.ini": "[pytest]\n"})
    assert entorno.comando_python(tmp_path)[2] == (
        "python -m pip install --quiet pytest && python -m pytest")


def test_python_con_carpeta_src_la_agrega_al_camino(tmp_path):
    repo(tmp_path, pyproject())
    (tmp_path / "src").mkdir()
    assert entorno.comando_python(tmp_path)[2] == "PYTHONPATH=src python -m unittest discover"


def test_python_con_dependencias_dinamicas_no_adivina(tmp_path):
    repo(tmp_path, pyproject('dynamic = ["dependencies"]\n'))
    with pytest.raises(entorno.ErrorEntorno) as exc:
        entorno.comando_python(tmp_path)
    assert exc.value.codigo == "dependencias_dinamicas"


def test_el_plan_de_python_no_ensucia_y_usa_el_espejo(tmp_path):
    repo(tmp_path, {**pyproject(), "pytest.ini": "[pytest]\n"})
    plan = entorno.plan(tmp_path, tmp_path, {entorno.MIRROR_PYPI: "https://pypi.interno/simple"})
    orden = plan["comandos"][0]
    assert plan["solo_docker"] is True
    assert "meso-taller-python312:latest" in orden
    assert "meso-taller-pip:/root/.cache/pip" in orden
    assert "PIP_INDEX_URL=https://pypi.interno/simple" in orden
    assert "PYTHONDONTWRITEBYTECODE=1" in orden
    assert "PYTEST_ADDOPTS=-p no:cacheprovider" in orden
    assert not any("PIP_INDEX_URL" in parte
                   for parte in entorno.plan(tmp_path, tmp_path, {})["comandos"][0])


def test_cada_perfil_tiene_su_dockerfile():
    carpeta = entorno.Path(__file__).resolve().parents[1] / "docker"
    assert {ruta.stem for ruta in carpeta.glob("*.Dockerfile")} == set(entorno.PERFILES)

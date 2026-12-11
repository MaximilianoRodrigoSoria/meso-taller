# -*- coding: utf-8 -*-
"""Entorno por stack: perfil de herramientas, detección explícita y comandos de Docker.

No hornea el código en la imagen: el worktree se monta en `/taller` y las dependencias viven en
volúmenes con nombre. La detección no adivina: si el repo no declara la versión, falla con
`stack_desconocido` diciendo qué se buscó.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

MIRROR_MAVEN = "MESO_TALLER_MIRROR_MAVEN"
MIRROR_NPM = "MESO_TALLER_MIRROR_NPM"

PERFILES = {
    "java17": {
        "imagen": "meso-taller-java17:latest",
        "cachas": {"meso-taller-gradle": "/home/gradle/.gradle",
                   "meso-taller-m2": "/home/gradle/.m2"},
        "comandos": ("./gradlew", "test"),
        "espejo": MIRROR_MAVEN,
    },
    "java21": {
        "imagen": "meso-taller-java21:latest",
        "cachas": {"meso-taller-gradle": "/home/gradle/.gradle",
                   "meso-taller-m2": "/home/gradle/.m2"},
        "comandos": ("./gradlew", "test"),
        "espejo": MIRROR_MAVEN,
    },
    "node20": {
        "imagen": "meso-taller-node20:latest",
        "cachas": {"meso-taller-pnpm": "/home/node/.local/share/pnpm"},
        "comandos": ("pnpm", "test"),
        "espejo": MIRROR_NPM,
    },
}

RE_JAVA_MAVEN = re.compile(r"<maven\.compiler\.(?:release|source|target)>\s*(\d+)")
RE_JAVA_VERSION = re.compile(r"<java\.version>\s*(\d+)")
RE_GRADLE_COMPAT = re.compile(r"sourceCompatibility\s*=\s*(?:JavaVersion\.VERSION_)?[\"']?(\d+)")
RE_GRADLE_TOOLCHAIN = re.compile(r"JavaLanguageVersion\.of\(\s*(\d+)")
RE_NODE_ENV = re.compile(r"(\d+)")


class ErrorEntorno(ValueError):
    def __init__(self, codigo: str, mensaje: str) -> None:
        super().__init__(mensaje)
        self.codigo = codigo


def _leer(repo: Path, nombre: str) -> str | None:
    ruta = repo / nombre
    return ruta.read_text(encoding="utf-8", errors="replace") if ruta.is_file() else None


def version_java(repo: Path) -> tuple[int, str] | None:
    """La versión declarada y de dónde salió; None si el repo no la dice."""
    pom = _leer(repo, "pom.xml")
    if pom:
        for patron, fuente in ((RE_JAVA_MAVEN, "pom.xml:maven.compiler"),
                               (RE_JAVA_VERSION, "pom.xml:java.version")):
            encontrado = patron.search(pom)
            if encontrado:
                return int(encontrado.group(1)), fuente
    for nombre in ("build.gradle", "build.gradle.kts"):
        gradle = _leer(repo, nombre)
        if not gradle:
            continue
        for patron, fuente in ((RE_GRADLE_TOOLCHAIN, f"{nombre}:toolchain"),
                               (RE_GRADLE_COMPAT, f"{nombre}:sourceCompatibility")):
            encontrado = patron.search(gradle)
            if encontrado:
                return int(encontrado.group(1)), fuente
    return None


def version_node(repo: Path) -> tuple[int, str] | None:
    nvmrc = _leer(repo, ".nvmrc")
    if nvmrc:
        encontrado = RE_NODE_ENV.search(nvmrc)
        if encontrado:
            return int(encontrado.group(1)), ".nvmrc"
    package = _leer(repo, "package.json")
    if package:
        try:
            datos = json.loads(package)
        except ValueError:
            datos = {}
        encontrado = RE_NODE_ENV.search(str((datos.get("engines") or {}).get("node") or ""))
        if encontrado:
            return int(encontrado.group(1)), "package.json:engines.node"
    return None


def gestor_node(repo: Path) -> str:
    """`pnpm` si el repo lo fija en packageManager; `npm` si no dice nada."""
    package = _leer(repo, "package.json")
    texto = str(((json.loads(package) if package else {}).get("packageManager")) or "")
    return "pnpm" if texto.startswith("pnpm") else "npm"


def detectar(repo: Path | str) -> dict:
    """Perfil, versión y evidencia; sin dato claro, `stack_desconocido`."""
    repo = Path(repo)
    java = version_java(repo)
    if java is not None:
        version, fuente = java
        perfil = {17: "java17", 21: "java21"}.get(version)
        if perfil is None:
            raise ErrorEntorno("version_no_soportada",
                               f"Java {version} ({fuente}); el taller tiene java17 y java21")
        return {"perfil": perfil, "version": version, "evidencia": fuente}
    node = version_node(repo)
    if node is not None:
        version, fuente = node
        if version < 20:
            raise ErrorEntorno("version_no_soportada",
                               f"Node {version} ({fuente}); el taller tiene node20")
        return {"perfil": "node20", "version": version, "evidencia": fuente,
                "gestor": gestor_node(repo)}
    raise ErrorEntorno("stack_desconocido",
                       "el repo no declara versión de Java ni de Node "
                       "(miré pom.xml, build.gradle, .nvmrc y package.json)")


def gradlew_con_crlf(repo: Path | str) -> bool:
    """Un `gradlew` con CRLF falla dentro del contenedor con `/bin/sh^M`."""
    ruta = Path(repo) / "gradlew"
    return ruta.is_file() and b"\r\n" in ruta.read_bytes()


def validar_gradlew(repo: Path | str) -> None:
    if gradlew_con_crlf(repo):
        raise ErrorEntorno("gradlew_crlf",
                           "gradlew tiene fin de línea CRLF: el contenedor lo rechaza. "
                           "Normalizalo (git config core.autocrlf input) antes de correr.")


def espejo(entorno: dict | None = None) -> dict:
    """Los espejos configurados por entorno; vacío significa «el de siempre»."""
    entorno = dict(os.environ if entorno is None else entorno)
    salida = {}
    for nombre in (MIRROR_MAVEN, MIRROR_NPM):
        if entorno.get(nombre):
            salida[nombre] = entorno[nombre]
    return salida


def comandos(perfil: str, worktree: Path | str, espejo_config: dict | None = None,
             wrapper: bool = True) -> list[list[str]]:
    """Los comandos de Docker para compilar y probar; el único ejecutable es `docker`."""
    definicion = PERFILES.get(perfil)
    if definicion is None:
        raise ErrorEntorno("perfil_desconocido",
                           f"perfil desconocido: {perfil!r}; válidos: "
                           + ", ".join(sorted(PERFILES)))
    base = ["docker", "run", "--rm", "-v", f"{worktree}:/taller", "-w", "/taller"]
    for volumen, punto in definicion["cachas"].items():
        base += ["-v", f"{volumen}:{punto}"]
    for nombre in sorted((espejo_config or {})):
        base += ["-e", f"{nombre}={espejo_config[nombre]}"]
    ejecucion = list(definicion["comandos"])
    if perfil.startswith("java") and not wrapper:
        ejecucion = ["gradle", *ejecucion[1:]]
    return [base + [definicion["imagen"], *ejecucion]]


def plan(repo: Path | str, worktree: Path | str, entorno: dict | None = None) -> dict:
    """Lo que el taller necesita para compilar y probar: detección, validación y comandos."""
    detectado = detectar(repo)
    validar_gradlew(repo)
    wrapper = (Path(repo) / "gradlew").is_file()
    comandos_armados = comandos(detectado["perfil"], worktree, espejo(entorno), wrapper)
    return {"detectado": detectado, "comandos": comandos_armados, "wrapper": wrapper,
            "solo_docker": all(orden[0] == "docker" for orden in comandos_armados)}


def sin_java_ni_node() -> dict:
    """Qué hay en el PATH de la máquina: la prueba de la etapa exige que no haya java ni node."""
    import shutil

    return {"java": shutil.which("java"), "node": shutil.which("node")}

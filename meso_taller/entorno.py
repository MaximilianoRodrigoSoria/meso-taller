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
import shlex
import tomllib
from pathlib import Path

MIRROR_MAVEN = "MESO_TALLER_MIRROR_MAVEN"
MIRROR_NPM = "MESO_TALLER_MIRROR_NPM"
MIRROR_PYPI = "MESO_TALLER_MIRROR_PYPI"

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
    "python312": {
        "imagen": "meso-taller-python312:latest",
        "cachas": {"meso-taller-pip": "/root/.cache/pip"},
        "comandos": ("python", "-m", "pytest"),
        "espejo": MIRROR_PYPI,
        # Correr las pruebas no puede ensuciar el worktree: `entregar` lo exige limpio.
        "variables": {"PIP_DISABLE_PIP_VERSION_CHECK": "1", "PIP_ROOT_USER_ACTION": "ignore",
                      "PYTEST_ADDOPTS": "-p no:cacheprovider", "PYTHONDONTWRITEBYTECODE": "1"},
    },
}

PYTHON_DEL_TALLER = (3, 12)
# Los nombres habituales de lo que hace falta sólo para probar; se instala el que exista.
REQUISITOS_PYTHON = ("requirements.txt", "requirements-dev.txt")
EXTRAS_PYTHON = ("dev", "test", "tests")

RE_JAVA_MAVEN = re.compile(r"<maven\.compiler\.(?:release|source|target)>\s*(\d+)")
RE_JAVA_VERSION = re.compile(r"<java\.version>\s*(\d+)")
RE_GRADLE_COMPAT = re.compile(r"sourceCompatibility\s*=\s*(?:JavaVersion\.VERSION_)?[\"']?(\d+)")
RE_GRADLE_TOOLCHAIN = re.compile(r"JavaLanguageVersion\.of\(\s*(\d+)")
RE_NODE_ENV = re.compile(r"(\d+)")
RE_PYTHON_FIJO = re.compile(r"(\d+)\.(\d+)(?:\.\d+)?$")
RE_PYTHON_CLAUSULA = re.compile(r"(~=|==|!=|<=|>=|<|>)\s*(\d+(?:\.\d+)*)(\.\*)?$")
RE_PYTEST = re.compile(r"^\s*pytest\b", re.MULTILINE | re.IGNORECASE)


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


def _pyproject(repo: Path) -> dict:
    texto = _leer(repo, "pyproject.toml")
    if texto is None:
        return {}
    try:
        return tomllib.loads(texto)
    except tomllib.TOMLDecodeError as exc:
        raise ErrorEntorno("pyproject_invalido", f"pyproject.toml no se puede leer: {exc}") from exc


def version_python(repo: Path) -> tuple[str, str] | None:
    """Lo que el repo declara (versión fija o rango) y de dónde salió; None si no lo dice."""
    for linea in (_leer(repo, ".python-version") or "").splitlines():
        if linea.strip() and not linea.strip().startswith("#"):
            return linea.strip(), ".python-version"
    rango = (_pyproject(repo).get("project") or {}).get("requires-python")
    return (str(rango).strip(), "pyproject.toml:requires-python") if rango else None


def _cumple(clausula: str) -> bool:
    """¿El Python del taller cumple una cláusula? Una que no se entiende no se da por buena."""
    encontrado = RE_PYTHON_CLAUSULA.match(clausula.strip())
    if encontrado is None:
        return False
    operador, texto, comodin = encontrado.groups()
    pedido = tuple(int(parte) for parte in texto.split("."))
    # La imagen trae el último parche de la serie: vale más que cualquier parche concreto.
    propio = (*PYTHON_DEL_TALLER, float("inf"))
    prefijo = propio[:len(pedido)] == pedido
    if operador == "~=":
        return propio >= pedido and propio[:len(pedido) - 1] == pedido[:-1]
    return {"==": bool(comodin) and prefijo, "!=": not (comodin and prefijo),
            ">=": propio >= pedido, ">": propio > pedido and not prefijo,
            "<=": propio <= pedido, "<": propio < pedido}[operador]


def _python_soportado(declarado: str, fuente: str) -> bool:
    if fuente == ".python-version":
        fijo = RE_PYTHON_FIJO.match(declarado)
        return fijo is not None and (int(fijo.group(1)), int(fijo.group(2))) == PYTHON_DEL_TALLER
    return all(_cumple(clausula) for clausula in declarado.split(",") if clausula.strip())


def comando_python(repo: Path | str) -> list[str]:
    """Instala lo que el repo declara y corre sus pruebas, sin construir el paquete.

    Usa pytest si el repo lo declara o lo configura; si no, `unittest`, que viene con Python.
    """
    repo = Path(repo)
    pyproject = _pyproject(repo)
    proyecto = pyproject.get("project") or {}
    archivos = [nombre for nombre in REQUISITOS_PYTHON if (repo / nombre).is_file()]
    if "dependencies" in (proyecto.get("dynamic") or []) and not archivos:
        raise ErrorEntorno("dependencias_dinamicas",
                           "pyproject.toml calcula las dependencias al construir y no hay "
                           "requirements.txt: el taller no sabe qué instalar")
    extras = proyecto.get("optional-dependencies") or {}
    paquetes = [*(proyecto.get("dependencies") or [])]
    for nombre in EXTRAS_PYTHON:
        paquetes += [p for p in extras.get(nombre) or [] if p not in paquetes]
    declarado = any(RE_PYTEST.search(texto) for texto in
                    [*paquetes, *(_leer(repo, nombre) or "" for nombre in archivos)])
    configurado = (repo / "pytest.ini").is_file() or "pytest" in (pyproject.get("tool") or {})
    if configurado and not declarado:
        paquetes.append("pytest")
    pasos = []
    if archivos or paquetes:
        instalar = ["python", "-m", "pip", "install", "--quiet"]
        for nombre in archivos:
            instalar += ["-r", nombre]
        pasos.append(shlex.join(instalar + paquetes))
    probar = "python -m pytest" if declarado or configurado else "python -m unittest discover"
    pasos.append(f"PYTHONPATH=src {probar}" if (repo / "src").is_dir() else probar)
    return ["sh", "-c", " && ".join(pasos)]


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
    python = version_python(repo)
    if python is not None:
        declarado, fuente = python
        if not _python_soportado(declarado, fuente):
            raise ErrorEntorno("version_no_soportada",
                               f"Python {declarado} ({fuente}); el taller tiene python312")
        return {"perfil": "python312", "version": ".".join(map(str, PYTHON_DEL_TALLER)),
                "evidencia": fuente}
    raise ErrorEntorno("stack_desconocido",
                       "el repo no declara versión de Java, de Node ni de Python "
                       "(miré pom.xml, build.gradle, .nvmrc, package.json, .python-version "
                       "y pyproject.toml)")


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
    for nombre in (MIRROR_MAVEN, MIRROR_NPM, MIRROR_PYPI):
        if entorno.get(nombre):
            salida[nombre] = entorno[nombre]
    return salida


def comandos(perfil: str, worktree: Path | str, espejo_config: dict | None = None,
             wrapper: bool = True, ejecucion: list[str] | None = None) -> list[list[str]]:
    """Los comandos de Docker para compilar y probar; el único ejecutable es `docker`.

    `ejecucion` reemplaza el comando del perfil cuando depende de lo que declara el repo.
    """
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
    variables = dict(definicion.get("variables") or {})
    if perfil.startswith("python") and (espejo_config or {}).get(MIRROR_PYPI):
        variables["PIP_INDEX_URL"] = espejo_config[MIRROR_PYPI]
    for nombre in sorted(variables):
        base += ["-e", f"{nombre}={variables[nombre]}"]
    ejecucion = list(ejecucion or definicion["comandos"])
    if perfil.startswith("java") and not wrapper:
        ejecucion = ["gradle", *ejecucion[1:]]
    return [base + [definicion["imagen"], *ejecucion]]


def plan(repo: Path | str, worktree: Path | str, entorno: dict | None = None) -> dict:
    """Lo que el taller necesita para compilar y probar: detección, validación y comandos."""
    detectado = detectar(repo)
    validar_gradlew(repo)
    wrapper = (Path(repo) / "gradlew").is_file()
    ejecucion = comando_python(repo) if detectado["perfil"].startswith("python") else None
    comandos_armados = comandos(detectado["perfil"], worktree, espejo(entorno), wrapper, ejecucion)
    return {"detectado": detectado, "comandos": comandos_armados, "wrapper": wrapper,
            "solo_docker": all(orden[0] == "docker" for orden in comandos_armados)}


def sin_java_ni_node() -> dict:
    """Qué hay en el PATH de la máquina: la prueba de la etapa exige que no haya java ni node."""
    import shutil

    return {"java": shutil.which("java"), "node": shutil.which("node")}

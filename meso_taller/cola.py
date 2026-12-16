# -*- coding: utf-8 -*-
"""Cola de talleres sobre meso-transporte: cada taller es una orden del carril `taller`.

En vez del registro propio de lugares (`topes.ocupar`), el estado de cada pedido vive en el
almacén de transporte, que se usa por su CLI JSON (`python transporte.py <op>`), sin importar su
código. `tomada` = taller activo; `lista` = esperando su turno; `entregada` = liberado.
El tope sale de `topes.max_activos` y el orden de la fila de `topes.anotar_espera`.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from . import topes
from .errores import ErrorTaller

CARRIL = "taller"
ACTOR = "constructor"
CLASE = "pesada"
VARIABLE_ENTRADA = "MESO_TRANSPORTE_ENTRADA"
ESPERA_CANDADO_SEG = 30.0


def entrada_transporte() -> Path:
    """`transporte.py`: `MESO_TRANSPORTE_ENTRADA` o el módulo vecino `meso-transporte`."""
    crudo = (os.environ.get(VARIABLE_ENTRADA) or "").strip()
    vecino = Path(__file__).resolve().parents[2] / "meso-transporte" / "transporte.py"
    ruta = Path(crudo) if crudo else vecino
    if not ruta.is_file():
        raise ErrorTaller("transporte_no_encontrado",
                          f"no encuentro {ruta}; indicá {VARIABLE_ENTRADA}")
    return ruta


def _llamar(operacion: str, datos: dict | None = None) -> dict:
    """Una operación del transporte; si responde error de negocio, lo reenvía como ErrorTaller."""
    proceso = subprocess.run([sys.executable, str(entrada_transporte()), operacion],
                             input=json.dumps(datos or {}), capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=60)
    try:
        sobre = json.loads(proceso.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        raise ErrorTaller("transporte_sin_respuesta",
                          f"transporte {operacion} sin JSON (código {proceso.returncode}): "
                          f"{proceso.stderr.strip()[:200]}") from None
    if not sobre.get("ok"):
        raise ErrorTaller(f"transporte_{sobre.get('code', 'error')}", str(sobre.get("mensaje")))
    return sobre["result"]


def orden_de(requerimiento: str) -> str:
    return f"{CARRIL}-{requerimiento}"


def _estado(orden: str) -> dict | None:
    try:
        return _llamar("estado", {"orden": orden})
    except ErrorTaller as exc:
        if exc.codigo == "transporte_orden_no_existe":
            return None
        raise


def _paso(orden: str, accion: str, actor: str = ACTOR, contexto: dict | None = None) -> dict:
    version = _llamar("estado", {"orden": orden})["version"]
    return _llamar("transicionar", {"orden": orden, "accion": accion, "actor": actor,
                                    "version": version, "contexto": contexto or {}})


def _crear_lista(orden: str) -> None:
    """Deja la orden `lista` en el almacén (borrador → esperando → lista)."""
    _llamar("crear", {"orden": orden, "carril": CARRIL, "clase": CLASE})
    _paso(orden, "crear", actor="nucleo")
    _paso(orden, "completar")


def activos(base: str | Path | None = None) -> list[str]:
    """Los requerimientos con taller activo (órdenes `tomada` del carril), según el almacén."""
    del base
    salida = []
    for orden in _llamar("vivas")["vivas"]:
        info = _llamar("estado", {"orden": orden})
        if info.get("carril") == CARRIL and info.get("estado") == "tomada":
            salida.append(orden.removeprefix(f"{CARRIL}-"))
    return sorted(salida)


def pedir(base: str | Path, requerimiento: str) -> dict:
    """Pide un lugar: `activo` si hay cupo bajo el tope; si no, `en_espera` con su posición."""
    tope = topes.max_activos()
    with topes.candado_registro(base, requerimiento, ESPERA_CANDADO_SEG):
        orden = orden_de(requerimiento)
        info = _estado(orden)
        if info is None:
            _crear_lista(orden)
            info = _estado(orden)
        if info["estado"] == "tomada":
            return {"requerimiento": requerimiento, "estado": "activo"}
        cupo = tope is None or len(activos()) < tope
        if cupo and topes.siguiente_en_espera(base) in (None, requerimiento):
            _paso(orden, "tomar", contexto={"capacidad_libre": True})
            topes.quitar_espera(base, requerimiento)
            return {"requerimiento": requerimiento, "estado": "activo"}
        return {"requerimiento": requerimiento, "estado": "en_espera",
                "posicion": topes.anotar_espera(base, requerimiento)}


def liberar(base: str | Path, requerimiento: str) -> dict:
    """Libera el lugar (la orden pasa a `entregada`) y le da el turno al siguiente en la fila."""
    with topes.candado_registro(base, requerimiento, ESPERA_CANDADO_SEG):
        orden = orden_de(requerimiento)
        info = _estado(orden)
        if info is not None and info["estado"] == "tomada":
            _paso(orden, "entregar", contexto={"reporte": True})
        topes.quitar_espera(base, requerimiento)
        promovidos = []
        tope = topes.max_activos()
        while tope is None or len(activos()) < tope:
            siguiente = topes.siguiente_en_espera(base)
            if siguiente is None:
                break
            _paso(orden_de(siguiente), "tomar", contexto={"capacidad_libre": True})
            topes.quitar_espera(base, siguiente)
            promovidos.append(siguiente)
        return {"requerimiento": requerimiento, "liberado": True, "promovidos": promovidos}

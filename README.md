# meso-taller

Entornos efímeros de fabricación: **un worktree por requerimiento y repo**, en el sha que
pide la orden, en su propia rama `taller/<requerimiento>`, con candado por recurso para que
dos requerimientos no se pisen.

## Estado

| etapa | estado |
|---|---|
| 1 · Worktree con sha y candado por recurso | **completa** |
| 2 · Entorno por stack (imagen por perfil, cachés) | **completa (base)** · Java, Node y Python 3.12; repo real Java pendiente |
| 3 · Servicios (Compose por taller, Testcontainers) | **completa (base)** · Testcontainers demostrado |
| 4 · Integración (entrega para el publicador) | **completa (base)** · recorrido real con proyecto Python y Postgres en Docker; Java pendiente |
| 5 · Topes (máximo de talleres, apagado) | **completa** |

La hoja de ruta completa está en [`.meso/completar/HOJA-DE-RUTA.md`](.meso/completar/HOJA-DE-RUTA.md).
El kit viejo de `.meso/autoconstruccion/` quedó **marcado como reemplazado**: la definición
vigente es «**el taller fabrica entornos, no código**» (imágenes por perfil con el worktree
montado; sin agentes adentro, sin push por orden). Lo que sigue se pide en `orden-2.md`.

## Instalación y verificación

```text
python <MESOPOTAMIA>/tools/modulos.py empaquetar . --salida ..
python <MESOPOTAMIA>/tools/modulos.py instalar taller-0.2.0.meso
python <MESOPOTAMIA>/tools/modulos.py verificar
```

## Operaciones

CLI con JSON por stdin y stdout: `python taller.py <operacion>`.

| operación | entrada | qué hace |
|---|---|---|
| `salud` | — | responde `{"ok": true}` y dice si hay git y dónde está la base |
| `crear` | `{repo, requerimiento, sha?, rama_base?, rama?}` | abre el worktree en el sha y anota el taller |
| `listar` | `{}` | los talleres anotados, con si la carpeta sigue existiendo |
| `estado` | `{requerimiento}` | la fila del taller |
| `entorno` | `{requerimiento}` | con qué imagen y qué comandos de Docker se prueba el taller; no los corre |
| `cerrar` | `{requerimiento, forzar?, borrar_rama?}` | saca el worktree (y la rama si se pide) y lo desanota |
| `entregar` | `{requerimiento}` | deja la rama commiteada y la entrega JSON para el publicador |
| `cerrar-todos` | `{forzar?, borrar_rama?}` | apaga todos los talleres y libera sus lugares |

Configuración por entorno: `MESO_TALLER_BASE` (por omisión `$MESO_HOME/talleres`),
`MESO_TALLER_LOCK_SEG` (vencimiento de los candados, 300 s por omisión), `MESO_TALLER_RAMA`
(prefijo de rama, `taller/{requerimiento}`) y `MESO_TALLER_MIRROR_PYPI` (índice de paquetes de
Python; sin variable, el público).

## Ejemplo

```text
$ echo '{"repo":"C:\\repos\\mi-api","requerimiento":"api-123","sha":"a1b2c3d"}' | python taller.py crear
{"ok": true, "api": "taller:crear", "result": {"requerimiento": "api-123", "repo": "C:\\repos\\mi-api",
 "rama": "taller/api-123", "sha": "a1b2c3d…", "ruta": "…\\talleres\\api-123\\mi-api", "estado": "listo"}}
```

Dos requerimientos sobre el mismo repo viven en carpetas y ramas distintas: cada uno tiene su
clon y no hay carrera por los mismos archivos.

## Pruebas

```text
python -m pytest -q
```

Las pruebas que necesitan Docker o red se saltean solas con un motivo claro cuando el
entorno no los tiene. El recorrido real de punta a punta con un proyecto Python y su base
Postgres en Docker está en `tests/test_repo_real.py` y se habilita con `MESO_TALLER_RED=1`.
Los repos de prueba que no necesitan red se crean con `git init` en un temporal.

## Lo que todavía no hace

- **Probar un repo real Java/Gradle:** queda para después; el primer recorrido real de punta
  a punta se hizo con un proyecto Python y su base en Docker (etapa 4).
- **Consumir la entrega desde el publicador del núcleo:** el taller deja
  `entregas/<requerimiento>.json` y la rama lista; adaptar el publicador es otra orden.
- **Borrar las cachés al cerrar:** los volúmenes con nombre se conservan a propósito.

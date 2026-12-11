# meso-taller

Entornos efímeros de fabricación: **un worktree por requerimiento y repo**, en el sha que
pide la orden, en su propia rama `taller/<requerimiento>`, con candado por recurso para que
dos requerimientos no se pisen.

## Estado

| etapa | estado |
|---|---|
| 1 · Worktree con sha y candado por recurso | **completa** |
| 2 · Entorno por stack (imagen por perfil, cachés) | **completa (base)** · falta repo real |
| 3 · Servicios (Compose por taller, Testcontainers) | **completa (base)** |
| 4 · Integración (push al repo del ecosistema) | no empezada |
| 5 · Topes (máximo de talleres, apagado) | **completa** |

La hoja de ruta completa está en [`.meso/completar/HOJA-DE-RUTA.md`](.meso/completar/HOJA-DE-RUTA.md).
El kit viejo de `.meso/autoconstruccion/` quedó **marcado como reemplazado**: la definición
vigente es «**el taller fabrica entornos, no código**» (imágenes por perfil con el worktree
montado; sin agentes adentro, sin push por orden). Lo que sigue se pide en `orden-2.md`.

## Instalación y verificación

```text
python <MESOPOTAMIA>/tools/modulos.py empaquetar . --salida ..
python <MESOPOTAMIA>/tools/modulos.py instalar taller-0.1.0.meso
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
| `cerrar` | `{requerimiento, forzar?, borrar_rama?}` | saca el worktree (y la rama si se pide) y lo desanota |
| `entregar` | `{requerimiento}` | deja la rama commiteada y la entrega JSON para el publicador |
| `cerrar-todos` | `{forzar?, borrar_rama?}` | apaga todos los talleres y libera sus lugares |

Configuración por entorno: `MESO_TALLER_BASE` (por omisión `$MESO_HOME/talleres`),
`MESO_TALLER_LOCK_SEG` (vencimiento de los candados, 300 s por omisión) y `MESO_TALLER_RAMA`
(prefijo de rama, `taller/{requerimiento}`).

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
$ py -3.12 -m pytest -q
18 passed
```

No salen a la red: los repos de prueba se crean con `git init` en un temporal.

## Lo que todavía no hace

Entorno por stack (Docker), servicios, integración contra el repo del ecosistema y topes de
concurrencia: son las etapas 2 a 5 de la hoja de ruta. Tampoco borra las cachés al cerrar
(no hay cachés todavía).

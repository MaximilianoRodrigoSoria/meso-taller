# Estado de la entrega · etapa 1

Qué quedó hecho, con qué decisiones y qué no se hizo. Es el complemento del contrato: el
contrato dice **qué se puede llamar**, esto dice **qué hay detrás**.

## Lo entregado

- `meso_taller/talleres.py`: crear, listar, estado y cerrar worktrees. Registro en
  `<base>/talleres.json` con escritura atómica; el worktree vive en
  `<base>/<requerimiento>/<repo>/` y la rama es `taller/<requerimiento>`.
- `meso_taller/candado.py`: candado por archivo con `O_CREAT|O_EXCL`, vencimiento y espera
  acotada. Uno por requerimiento (falla rápido si ya está abierto) y otro por repo (espera
  para serializar los `git worktree`).
- `meso_taller/cli.py` y `taller.py`: `salud`, `crear`, `listar`, `estado` y `cerrar`, con
  JSON por stdio y códigos 0/1/2.
- 18 pruebas con repos git temporales; ninguna sale a la red.

## Decisiones de esta etapa

1. **Worktree, no contenedor.** La hoja de ruta pide un worktree por requerimiento; el kit
   viejo pedía un contenedor por orden. Se siguió la hoja. La divergencia está anotada como
   pregunta abierta en `.meso/completar/HOJA-DE-RUTA.md`.
2. **Sha completo.** Se guarda `rev-parse <sha>^{commit}`: el taller nace siempre en un
   commit, no en un nombre de rama que después se mueve.
3. **Sin force en git.** El cierre usa `git worktree remove`; si la carpeta tiene cambios sin
   commitear, pide `forzar` en vez de descartarlos en silencio.
4. **El candado por repo espera, el del requerimiento no.** Dos requerimientos sobre el mismo
   repo deben poder abrirse en paralelo; el mismo requerimiento dos veces es un error de uso.

## Lo que no se hizo, y por qué

- **Investigación de la etapa 1 del kit** (`docs/investigacion-taller.md`, cuatro fuentes
  públicas): no se hizo porque esta entrega sigue la hoja de ruta, que no la pide. Si Maxi
  quiere el kit como diseño vigente, esa investigación va antes de la etapa 2.
- **Entorno por stack, servicios, integración y topes:** etapas 2 a 5 de la hoja. Dependen de
  Docker, de credenciales de corta vida y de una decisión sobre quién pushea.
- **Cachés al cerrar:** no hay cachés todavía.

## Riesgos anotados

- `git worktree` y los antivirus de Windows: el cierre puede fallar con archivos abiertos; se
  informa con `git_fallo` y el detalle, no se reintenta solo.
- El registro es un solo archivo JSON: dos procesos de la CLI a la vez sobre **requerimientos
  distintos** del mismo repo pueden escribir el registro a la vez. El candado por repo cubre
  la ventana del `worktree add`, no la escritura del registro; para la etapa 5 (topes) hay que
  mover el registro a un almacén con CAS o candado propio.
- La rama queda en el repo del ecosistema después del cierre salvo que se pida `borrar_rama`;
  es a propósito (el publicador la puede necesitar), pero hay que saberlo.

- `entregas/<requerimiento>.json`: la entrega que lee el publicador (repo, rama,
  sha_base, sha_final, fecha). El taller no pushea.

- El registro ya no se escribe suelto: `crear` y `cerrar` toman
  `candados/registro.lock`, así dos altas a la vez no pierden entradas.

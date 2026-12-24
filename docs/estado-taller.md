# Estado de la entrega · etapas 1 a 5

Qué quedó hecho, con qué decisiones y qué no se hizo. Es el complemento del contrato: el
contrato dice **qué se puede llamar**, esto dice **qué hay detrás**.

## Lo entregado

- **Etapa 1 · worktrees** (`meso_taller/talleres.py`): crear, listar, estado y cerrar
  worktrees. Registro en `<base>/talleres.json` con escritura atómica; el worktree vive en
  `<base>/<requerimiento>/<repo>/` y la rama es `taller/<requerimiento>`. Candado por
  requerimiento (falla rápido si ya está abierto) y otro por repo (serializa los
  `git worktree`).
- **Etapa 2 · entorno por stack** (`meso_taller/entorno.py`): detección explícita y perfiles
  `java17`, `java21`, `node20` y `python312` con imágenes por perfil, worktree montado en `/taller` y
  cachés en volúmenes con nombre. Prueba con las imágenes construidas y humo adentro del
  contenedor (`tests/test_entorno.py`, `tests/test_entorno_docker.py`).
- **Etapa 3 · servicios** (`meso_taller/servicios.py`): Compose por taller con Postgres y
  RabbitMQ, puertos deterministas, volumen propio, salud y semilla opcional; puerta a
  Testcontainers montando el socket de Docker. Pruebas en `tests/test_servicios.py`,
  `tests/test_servicios_docker.py`; Testcontainers demostrado en `tests/test_testcontainers.py`
  (con el caso negativo que muestra que `TESTCONTAINERS_HOST_OVERRIDE` importa) y el
  recorrido Gradle en `tests/test_recorrido_gradle.py`.
- **Etapa 4 · integración** (`meso_taller/entrega.py`): la operación `entregar` verifica que
  el worktree esté commiteado y deja `entregas/<requerimiento>.json` con repo, rama,
  `sha_base`, `sha_final` y fecha; **el taller no pushea** (lo hace el publicador desde el
  repo del ecosistema). El recorrido real de punta a punta está en `tests/test_repo_real.py`:
  crea el worktree de un proyecto Python de prueba, levanta la base Postgres con el Compose
  del taller, corre sus pruebas en un contenedor Python, lo baja todo y verifica que no
  queden contenedores vivos. Se saltea con motivo claro si no hay Docker.
- **Etapa 5 · topes** (`meso_taller/topes.py`): máximo de talleres activos
  (`MESO_TALLER_MAX_ACTIVOS`), cola `en_espera` con posición, lugares por taller, registro
  bajo `candados/registro.lock`, `cerrar-todos` y apagado de servicios con `down` sin `-v`
  para conservar volúmenes y cachés.

## Decisiones

1. **Worktree, no contenedor.** La hoja de ruta pide un worktree por requerimiento; el kit
   viejo pedía un contenedor por orden. Se siguió la hoja. La divergencia está anotada como
   pregunta abierta en `.meso/completar/HOJA-DE-RUTA.md`.
2. **Sha completo.** Se guarda `rev-parse <sha>^{commit}`: el taller nace siempre en un
   commit, no en un nombre de rama que después se mueve.
3. **Sin force en git.** El cierre usa `git worktree remove`; si la carpeta tiene cambios sin
   commitear, pide `forzar` en vez de descartarlos en silencio.
4. **El candado por repo espera, el del requerimiento no.** Dos requerimientos sobre el mismo
   repo deben poder abrirse en paralelo; el mismo requerimiento dos veces es un error de uso.
5. **Python primero, Docker solo levanta base y entorno.** El recorrido real de la etapa 4 se
   probó con un proyecto Python y una base Postgres; las APIs no se levantan y el código se
   trabaja en el worktree. La prueba de un repo real Java/Gradle queda para después.

## Lo que no se hizo, y por qué

- **Prueba con un repo real Java/Gradle:** queda pendiente para después. La orden de este
  recorrido priorizó un proyecto Python real, con la base en Docker.
- **El publicador del núcleo todavía no consume la entrega:** hoy no hay un paso que lea
  `<base>/entregas/<requerimiento>.json`; adaptarlo para que pushee la rama es otra orden.
- **Investigación de la etapa 1 del kit** (`docs/investigacion-taller.md`, cuatro fuentes
  públicas): no se hizo porque la entrega sigue la hoja de ruta, que no la pide.
- **Cachés al cerrar:** no se borran; los volúmenes con nombre se conservan a propósito.

## Riesgos anotados

- `git worktree` y los antivirus de Windows: el cierre puede fallar con archivos abiertos; se
  informa con `git_fallo` y el detalle, no se reintenta solo.
- La rama queda en el repo del ecosistema después del cierre salvo que se pida `borrar_rama`;
  es a propósito (el publicador la puede necesitar), pero hay que saberlo.
- `entregas/<requerimiento>.json`: la entrega que lee el publicador (repo, rama,
  `sha_base`, `sha_final`, fecha). El taller no pushea.
- El registro se lee y escribe bajo `candados/registro.lock`, así dos altas a la vez no
  pierden entradas.

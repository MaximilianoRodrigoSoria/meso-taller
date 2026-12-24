# Contrato · taller (v1 · etapa 1)

CLI de un proceso por operación: `python taller.py <operacion>`, el pedido entra como un
objeto JSON por stdin y la respuesta sale como un objeto JSON por stdout.

## Sobre de respuesta

Correcta:

```json
{"ok": true, "api": "taller:crear", "result": {}}
```

Con error: `{"ok": false, "api": "taller:<op>", "code": "...", "mensaje": "..."}`.
Códigos de salida: `0` ok · `1` error de negocio · `2` uso inválido. Ningún error lleva
traceback.

## Operaciones

### `crear`

```json
{"repo": "C:\\repos\\mi-api", "requerimiento": "api-123", "sha": "a1b2c3d",
 "rama_base": "main", "rama": "taller/api-123"}
```

- `repo` es obligatorio y tiene que ser un repositorio git. Se resuelve a su raíz.
- `requerimiento` es obligatorio: minúsculas, números y guiones; empieza con letra.
- `sha` es opcional; sin él se usa `rama_base` y, sin esta, `HEAD`. Se guarda el sha
  **completo** del commit.
- `rama` es opcional; por omisión `taller/<requerimiento>`. Una rama que ya existe no se
  reutiliza.

Devuelve la fila del taller: `requerimiento`, `repo`, `rama`, `sha`, `ruta`, `estado`
(`listo`) y `creado_en`.

Errores: `requerimiento_invalido`, `repo_no_existe`, `sha_no_existe`, `rama_existente`,
`taller_existente`, `requerimiento_ocupado`, `recurso_ocupado`, `git_fallo`.

### `listar`

Entrada `{}`. Devuelve `{"talleres": [fila, ...]}` ordenado por requerimiento; cada fila
trae `existe` (si la carpeta del worktree sigue ahí).

### `estado`

Entrada `{"requerimiento": "api-123"}`. Devuelve la fila con `existe`. Si no hay taller:
`no_existe`.

### `entorno`

Entrada `{"requerimiento": "api-123"}`. Dice en qué entorno se compila y prueba el taller;
**no corre nada**. Devuelve `requerimiento`, `ruta`, `detectado` (`perfil`, `version`,
`evidencia`), `comandos` (listas de argumentos, siempre de `docker`), `wrapper` y
`solo_docker`.

Errores: `no_existe`, `stack_desconocido`, `version_no_soportada`, `gradlew_crlf`,
`pyproject_invalido`, `dependencias_dinamicas`.

### `cerrar`

```json
{"requerimiento": "api-123", "forzar": false, "borrar_rama": false}
```

Saca el worktree con `git worktree remove`; si la carpeta tiene cambios sin commitear y no
se pide `forzar`, falla con `taller_sucio`. Con `borrar_rama` borra la rama local. Desanota
el taller del registro. Errores: `no_existe`, `taller_sucio`, `git_fallo`.

## Datos

- Base: `MESO_TALLER_BASE` o `$MESO_HOME/talleres`. Ahí viven `<requerimiento>/<repo>/`
  (el worktree), `talleres.json` (el registro) y `candados/`.
- Registro: `{"version": 1, "talleres": {"<req>": {...}}}` escrito con temporal y
  reemplazo. No guarda credenciales ni secretos.
- Candados: un archivo por requerimiento y otro por repo. El primero vence con
  `MESO_TALLER_LOCK_SEG` (300 s); el del repo se espera hasta 30 s para serializar los
  `git worktree add/remove`.

## Alcance de la etapa 1

Sólo worktrees: crear, listar, estado y cerrar. No hay contenedores, entornos por stack,
servicios ni push. `network` queda en `false`: nada de esto sale a la red.

## Qué administra

No modifica el código del repo ajeno: **administra su worktree y su rama**. Crea
`taller/<requerimiento>` en el sha pedido, con el candado por recurso, y la deja lista para
integrar. El commit y el push son de la etapa 4, desde el repo del ecosistema.

## Decisiones de la etapa 2

- **Imagen por perfil, no con el código.** `java17`, `java21` y `node20` sirven para cualquier
  repo: el worktree se monta en `/taller` y las cachés (Gradle, Maven, pnpm) viven en volúmenes
  con nombre. El Dockerfile por etapas es para empaquetar un entregable, no para el taller.
- **Detección explícita.** `pom.xml` (`maven.compiler.*`, `java.version`), Gradle (`toolchain`,
  `sourceCompatibility`), `.nvmrc`, `engines.node` y `packageManager`. Sin dato: error
  `stack_desconocido`. Nunca una versión por omisión.
- **Python 3.12 (`python312`).** La versión sale de `.python-version` (fija) o de
  `requires-python` en `pyproject.toml` (un rango que la 3.12 tiene que cumplir). Java y Node se
  miran antes, así que un repo mixto sigue como estaba. El comando instala lo declarado
  (`requirements.txt`, `requirements-dev.txt`, `dependencies` y los extras `dev`, `test` y
  `tests`) sin construir el paquete, y corre pytest si el repo lo declara o lo configura; si no,
  `unittest`. No deja archivos en el worktree, porque `entregar` lo exige limpio. Con
  dependencias dinámicas y sin `requirements.txt` falla con `dependencias_dinamicas`.
  `MESO_TALLER_MIRROR_PYPI` cambia el índice de paquetes; va a la vista en el comando, así que
  no debe llevar credenciales.
- **`gradlew` del repo.** Se usa el wrapper del repo, no un Gradle de la imagen. Un `gradlew` con
  CRLF se detecta y se rechaza con `gradlew_crlf` (adentro del contenedor falla con `/bin/sh^M`).
- **Espejos configurables.** `MESO_TALLER_MIRROR_MAVEN` y `MESO_TALLER_MIRROR_NPM`; sin variable,
  el repositorio público.
- **Testcontainers (etapa 3) · decidido: socket de la máquina.** El taller corre con el socket
  de Docker montado (`-v /var/run/docker.sock:/var/run/docker.sock`) para que Testcontainers
  arranque contenedores hermanos. En Docker Desktop, un contenedor Linux monta el socket como en
  Linux (`/var/run/docker.sock`); el pipe `\\.\pipe\docker_engine` es del cliente de Windows y
  **no se monta**. `MESO_TALLER_DOCKER_SOCKET` queda para casos raros (otro host, un socket
  remoto), con esa advertencia. Se descarta Docker-in-Docker: exige privilegios y no hace falta.
  Riesgo declarado: el socket da al taller el poder del usuario que lo corre, aceptable porque
  ejecuta código propio. Además, los contenedores hermanos no son alcanzables por `localhost`
  desde el taller: se pasa `TESTCONTAINERS_HOST_OVERRIDE=host.docker.internal` y
  `--add-host=host.docker.internal:host-gateway`. El JVM que corre Testcontainers necesita
  `-Dapi.version=1.44`: Docker Desktop 4.101 rechaza la API que negocia docker-java por
  omisión (400 en `/info`) y Testcontainers no encuentra el entorno aunque el socket esté
  montado. Está fijado en `tests/ejemplo/java-testcontainers/build.gradle`.

## Entrega

`entregar` recibe `{requerimiento}` y deja la rama lista para el publicador:

- Verifica que el worktree no tenga cambios sin commitear; si los tiene, error
  `cambios_sin_commitear` con la lista de archivos y **no escribe nada**.
- Devuelve `entrega`: `{requerimiento, repo, rama, sha_base, sha_final, fecha, archivo}`,
  donde `sha_base` es el commit con el que nació el taller y `sha_final` el HEAD del worktree.
- Escribe la entrega en `<base>/entregas/<requerimiento>.json` (escritura atómica).
- **El taller no pushea y no recibe credenciales**: el push lo hace el publicador desde el repo
  del ecosistema, como el resto de lo que se publica.

## Topes

- `MESO_TALLER_MAX_ACTIVOS`: máximo de talleres activos (por omisión 2; `0` es sin tope).
- Si el tope está lleno, `crear` **no se bloquea**: devuelve `en_espera` con su `posicion` en la
  fila (`<base>/espera.json`) y no crea nada. Al cerrar uno, el siguiente alta entra.
- Cada taller activo ocupa `<base>/lugares/<requerimiento>.lugar`; `cerrar` lo libera.
- `cerrar` apaga los servicios del taller con `docker compose ... down` **sin `-v`**: los
  volúmenes con nombre y las cachés se conservan.
- El registro `talleres.json` se lee y escribe bajo `<base>/candados/registro.lock`: dos altas
  simultáneas no se pisan.
- `cerrar-todos` apaga lo que quedó abierto y libera los lugares.

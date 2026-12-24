# HOJA-DE-RUTA · meso-taller · de vacío a completo

Hoja de ruta del criterio de reemplazo del monolito (claude-chat, 10/12/2026), con el estado
verificado contra el código el 10/12/2026 y el avance de la fabricación.

**Qué pide el criterio:** un worktree por requerimiento y repo; varios requerimientos sobre el
mismo repo en paralelo; Docker o Testcontainers propios con su ciclo de vida; integrar al repo
del ecosistema y pushear desde ahí.

## Estado verificado

- Antes de esta orden: el repo tenía **sólo** el kit `.meso/autoconstruccion/` (diseño, contrato
  y orden 1, del 10/12) y **cero código**.
- Con esta orden: etapa 1 fabricada y probada (18 pruebas, sin red). Versión `0.1.0`.

## Contrato

- Entrada: repo, rama base, sha, requerimiento y lo que el proyecto declara que necesita (stack y
  servicios).
- Salida: un taller con worktree, entorno y servicios arriba; comandos para compilar y probar
  dentro; reportes de pruebas en una carpeta montada; al cerrar, la rama lista para integrar y el
  taller apagado sin perder las cachés.
- En esta etapa, sólo la parte de worktree: el entorno, los servicios y la integración son las
  etapas 2 a 4.

## Etapas

1. **Worktree con sha:** crear, listar y cerrar worktrees por requerimiento, con candado por
   recurso para que dos requerimientos no choquen en los mismos archivos. Prueba: dos
   requerimientos sobre el mismo repo en paralelo, sin pisarse. **HECHA** · 18 pruebas ·
   `tests/test_talleres.py`, `tests/test_cli.py`.
2. **Entorno por stack:** detector (Gradle/Maven, versión de Java, `package.json`) → perfil
   (java17, java21, node20) → Dockerfile por etapas (dependencias, compilación, tests). Cachés en
   volúmenes con nombre. Prueba: un proyecto Java 17 y uno Node compilan y corren tests en una
   máquina sin Java ni Node. **HECHA (base)** · `tests/test_entorno.py` y
   `tests/test_entorno_docker.py` (imágenes construidas y humo adentro del contenedor). Falta
   probar un proyecto Gradle de un repo real: eso llega con la etapa 3. Perfil `python312` y
   operación `entorno` sumados el 24/12 (Python primero, decisión del 15/12).
3. **Servicios:** Compose por taller con base de datos y broker con datos de semilla; Testcontainers
   cuando el proyecto ya lo usa. Prueba: un test de integración contra la base del taller.
   **HECHA (base)** · Compose por requerimiento con puertos deterministas, volumen y salud;
   socket de Docker para Testcontainers; prueba real contra Postgres (`test_servicios_docker.py`) y
   recorrido completo sobre un proyecto Gradle de ejemplo (`test_recorrido_gradle.py`, marcado como
   necesita red). Falta probarlo con un repo real que traiga su wrapper y sus servicios.
   **Testcontainers DEMOSTRADO** · `tests/ejemplo/java-testcontainers` corre adentro del taller
   con socket, `TESTCONTAINERS_HOST_OVERRIDE` y `--add-host`, y consulta Postgres; sin el
   override la prueba falla (el caso negativo demuestra que la variable importa) y al
   terminar no queda contenedor vivo, Ryuk incluido (`tests/test_testcontainers.py`,
   `MESO_TALLER_RED=1`).
4. **Integración:** la rama del taller vuelve al repo del ecosistema y se pushea desde ahí, por el
   publicador. Prueba: el commit llega a la rama esperada con su sha. **HECHA (base)** · la
   operación `entregar` deja la entrega en `entregas/<requerimiento>.json` (repo, rama, sha_base,
   sha_final, fecha); el taller no pushea. Probado con un remoto bare local y un publicador de
   prueba en `tests/publicador_falso.py`.
5. **Topes:** máximo de talleres activos y apagado al terminar. Prueba: el tercer taller espera si
   el tope es dos. **Pendiente.**

## Depende de

Docker con acceso verificado (idea `capacidades-de-agentes`), meso-transporte (cola de talleres).
La etapa 1 no necesita Docker: sólo git.

## Decisiones y preguntas abiertas

1. **Diseño vigente · RESUELTA (Maxi, 11/12).** La hoja de ruta **reemplaza** al kit de
   `.meso/autoconstruccion/` (10/12). La definición vigente es: **el taller fabrica entornos, no
   código**. Una imagen por perfil de herramientas con el worktree montado y las cachés en
   volúmenes, sin agentes adentro y sin push por orden; las operaciones `fabricar`/`publicar` del
   kit quedan fuera de alcance. Lo que se fabrica son imágenes y entornos; integrar la rama es la
   etapa 4.
2. **Push (etapa 4).** «Pushear desde el repo del ecosistema, por el publicador»: ¿el taller deja la
   rama y el publicador hace el push, o el taller pushea con un token de corta vida? Cambia quién
   tiene permiso de escritura.
3. **Referencias faltantes.** La hoja cita `diseno-transporte-y-taller-2026-12-10.md` y la idea
   `taller-por-proyecto`, que no están en este repo ni en el ecosistema. Sin ellos, la etapa 2 se
   diseña desde cero.

## Sin resolver

- **El publicador de mesopotamia no lee la entrega.** Hoy no tiene un paso que consuma
  `<base>/entregas/<requerimiento>.json`; adaptarlo para que pushee la rama (y avise del recibo)
  es otra orden. El taller ya deja todo lo que hace falta.

# Orden 2 · entorno por stack (etapa 2 de la hoja)

Pedido de Maxi del 11/12, con las seis observaciones incorporadas como criterios de aceptación.
Alcance: **Java y Node solamente**; Python queda para después de la v1.

Definición que manda: **el taller fabrica entornos, no código**. La imagen no lleva el código
del repo: el worktree se monta y las dependencias viven en volúmenes con nombre.

## Criterios de aceptación

1. **Imagen por perfil, no imagen con el código.** Una imagen de herramientas por perfil
   (`java17`, `java21`, `node20`) sirve para cualquier repo. El repo se monta en el contenedor
   (`-v <worktree>:/taller`), las cachés en volúmenes con nombre (`gradle`, `m2`, `pnpm`) y los
   comandos se ejecutan con `docker run --rm`. El Dockerfile por etapas (dependencias →
   compilación → tests) sirve para empaquetar un entregable: **no es el trabajo del taller**.
2. **Detección explícita, nunca adivinar.** Leer `maven.compiler.release` (o
   `maven.compiler.source`), el toolchain de Gradle o su `sourceCompatibility`; para Node,
   `.nvmrc`, `engines.node` y `packageManager` de `package.json`. Sin dato que lo determine:
   error claro `stack_desconocido` con lo que se buscó, y jamás un Java 17 por omisión. Se usa el
   `gradlew`/`mvnw` del repo, no un Gradle instalado en la imagen.
3. **La trampa de Windows.** Un `gradlew` con fin de línea CRLF en un checkout de Windows falla
   adentro del contenedor con `/bin/sh^M`: tiene que haber caso de prueba que lo detecte y lo
   normalice (o falle con un mensaje que lo diga). Medir además el tiempo de compilación sobre la
   carpeta montada desde el disco de Windows y dejarlo escrito.
4. **Testcontainers, decidido ahora y construido después.** La etapa 3 va a querer Testcontainers
   dentro del contenedor; eso necesita acceso a Docker desde adentro (socket o Docker-in-Docker).
   No se construye en esta etapa, pero **la decisión tiene que quedar declarada en
   `docs/contrato-taller.md`** para no rehacer la etapa 2 después.
5. **Espejo de paquetes configurable.** Compilar baja de Maven Central y npm. El repositorio de
   paquetes se configura por entorno (por ejemplo `MESO_TALLER_MIRROR_MAVEN` y
   `MESO_TALLER_MIRROR_NPM`), para la red interna de la Mac del trabajo; sin variable, el de
   siempre.
6. **La prueba demuestra lo que promete.** «Compilan sin Java ni Node instalados» vale sólo si la
   prueba verifica que `java` y `node` no están en el PATH durante la corrida, o que el único
   ejecutable invocado es `docker`. Si no, puede pasar usando el Java de la PC sin que nadie lo
   note.

## Cómo se prueba

- Un proyecto Java 17 y uno Node de ejemplo (los del repo de prueba o armados en el taller)
  compilan y corren sus tests **invocando sólo `docker`**, con la prueba que comprueba la
  ausencia de `java`/`node` en el PATH.
- El caso del `gradlew` con CRLF está cubierto y pasa.
- La detección falla con `stack_desconocido` cuando el repo no declara versión.
- Con un espejo configurado, el comando de compilación usa el espejo.

## Fuera de alcance

- Python (después de la v1).
- Corrección de código del repo ajeno: el taller **administra su worktree y su rama**, no lo
  modifica.
- Agentes adentro del contenedor: eso era el kit del 10/12, reemplazado.
- Servicios y Testcontainers (etapa 3), push (etapa 4), topes (etapa 5).

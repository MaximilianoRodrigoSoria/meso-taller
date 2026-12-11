# Medición en Windows · compilar sobre la carpeta montada

Medido el 2026-12-11 con Docker Desktop sobre Windows 11, imagen meso-taller-java17:latest
(OpenJDK 17.0.21.1), 40 clases Java en src/, javac -d out src/*.java, tres corridas y mediana.

| forma | corridas (ms) | mediana |
|---|---|---|
| arranque del contenedor solo (sh -c true) | 465 · 417 · 433 | **465 ms** |
| compilar sobre la carpeta montada del disco de Windows | 1229 · 1201 · 1187 | **1229 ms** |
| copiar primero a la capa del contenedor y compilar ahí | 714 · 623 · 671 | **714 ms** |

Lectura: montar desde el disco de Windows cuesta más que copiar dentro del contenedor; la
diferencia incluye la escritura de los .class sobre el mismo montaje. Es el orden de magnitud
que hay que esperar en cada corrida del taller. Con Gradle y dependencias el número sube y va a
depender de la red; se mide en la etapa 3, cuando exista el proyecto de ejemplo con gradlew.

Cómo se repite:

``text
# con las 40 clases en \C:\Users\maxim\AppData\Local\Temp\medicion-taller-src\src
docker run --rm -v \C:\Users\maxim\AppData\Local\Temp\medicion-taller-src:/taller -w /taller meso-taller-java17:latest 
  sh -c "rm -rf out && mkdir out && javac -d out src/*.java"
``

# Imagen de herramientas para un taller Java 21 (no lleva el código del repo).
FROM eclipse-temurin:21-jdk

RUN apt-get update \
 && apt-get install -y --no-install-recommends git unzip \
 && rm -rf /var/lib/apt/lists/*

ENV GRADLE_USER_HOME=/home/gradle/.gradle
WORKDIR /taller

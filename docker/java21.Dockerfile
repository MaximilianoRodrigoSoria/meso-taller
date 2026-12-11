# Imagen de herramientas para un taller Java 21 (no lleva el código del repo).
FROM eclipse-temurin:21-jdk

ARG GRADLE_VERSION=8.10.2
RUN apt-get update && apt-get install -y --no-install-recommends curl unzip git && rm -rf /var/lib/apt/lists/* && curl -fsSL -o /tmp/gradle.zip https://services.gradle.org/distributions/gradle-${GRADLE_VERSION}-bin.zip && unzip -q /tmp/gradle.zip -d /opt && ln -s /opt/gradle-${GRADLE_VERSION}/bin/gradle /usr/local/bin/gradle && rm /tmp/gradle.zip

ENV GRADLE_USER_HOME=/home/gradle/.gradle
WORKDIR /taller

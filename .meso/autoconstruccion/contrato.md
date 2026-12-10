# Contrato que debe cumplir meso-taller

Resumen propio de estas fuentes de Mesopotamia, en el commit `fbc09ff` (2026-12-09):

- `docs/contratos/modulo.md` — manifiesto `module.json` y estados de verificación.
- `docs/contratos/gateway.md` — llamada, sobre, límites, errores y registro.
- `docs/arquitectura/modulos-y-gateway.md` — por qué el módulo se ejecuta y no se importa.
- `docs/arquitectura/carpeta-modulos.md` — dónde se instala y qué queda en git.
- `docs/arquitectura/convenciones-python.md` — cómo se escribe el código.
- `packages/dominio_software/schema/module.schema.json` — esquema que valida el manifiesto.

Si este resumen y el código del núcleo difieren, manda el código (ADR 0012). Lo que no se pueda
resolver se marca «sin resolver»; no se adivina.

## 1. Qué es un módulo

Un módulo agrega una capacidad sin meter código en el núcleo. Vive en su propio repo
(`meso-<módulo>`, hermano de Mesopotamia dentro del ecosistema) y **no se importa**: es una CLI que
habla con el núcleo por `$MESO_CORE`, con JSON por entrada y salida estándar y con su token.

## 2. Manifiesto `module.json`

Va en la raíz del módulo. El esquema es `packages/dominio_software/schema/module.schema.json`;
`tools/modulos.py` valida con un chequeo propio, más laxo que el esquema: no prohíbe campos extra,
no exige `@N` en `core_apis` ni `comando` en `entrada`, y acepta `description` vacía. Contra el
esquema, validá con `jsonschema`.

| campo | qué dice |
|---|---|
| `schema_version` | siempre `1` |
| `id` | identificador en minúsculas, números y guiones; empieza con letra |
| `name` | nombre legible |
| `version` | versión semántica `X.Y.Z` |
| `description` | una línea de qué hace |
| `compatibility` | rango de `meso_core`, `module_api: 1` y la lista `core_apis` que usa |
| `components` | `kind: "cli"`, `id` y la `entrada` (comando y argumentos) |
| `permissions` | `network` y `filesystem`, booleanos |
| `install` | `runtime` y, si hace falta, `requiere` |
| `salud` | operación de humo y respuesta esperada (opcional; `verificar` solo mira el código de salida) |
| `integrity` | reservado: hashes del manifiesto y del artefacto |
| `capacidades` | reservado: `verbo`, `entrada` y `salida` |

`additionalProperties` es `false`: contra el esquema, un campo que no está invalida el manifiesto.
`verificar` no lo comprueba: un `module.json` con campos extra puede dar `usable`.

### Estados de `verificar`

`usable` · `incompatible` (el núcleo no ofrece alguna API declarada, **por nombre**; la versión `@N`
no se comprueba: `politica-consultar@2` da `usable` y falla recién al llamarla con
`version_no_soportada`) · `roto` (falta la entrada, el runtime no está, falla la prueba de humo, o el
módulo no está instalado) · `manifiesto-invalido` (incluye `meso_core` cuyo rango no cubre la versión
del núcleo, `module_api != 1` y un `module.json` con BOM) · `deshabilitado`. **Siempre con motivo.**
La firma hoy es `sin-firmar (permitido)`; los estados de firma están reservados.

La prueba de humo **solo mira el código de salida**: no compara `salud.esperado`. Un `salud` que
imprime `{"ok": false}` y sale con 0 da `usable`; sin `salud` declarada, también.

### Paquete `.meso`

Es un zip con el manifiesto en la raíz, orden fijo y fechas fijas: dos corridas de `empaquetar` dan el
mismo `sha256` **si la carpeta está limpia**. El zip lleva todos los archivos menos `__pycache__`: si
empaquetás con `.pytest_cache/`, un `.meso` anterior o `.git` adentro, viajan y cambian el hash. La
salida por defecto va a `carpeta.parent`; `--salida` dentro de la carpeta embebe el `.meso` anterior y
el `sha256` deja de ser estable. `instalar` valida antes de descomprimir, después verifica y acepta
**solo un archivo**: con una carpeta responde `no existe <carpeta>`.

## 3. Cómo habla con el núcleo (gateway)

`tools/meso_core.py` es el gateway. El módulo lo invoca como programa, nunca lo importa:

```text
$MESO_CORE <api>[@N] <operacion>      # sobre JSON por stdin, respuesta JSON por stdout
```

Sobre de entrada:

```json
{"api": "...", "op": "...", "args": {}, "request_id": "..."}
```

`api` y `op` son opcionales si ya van en los argumentos; si vienen, tienen que coincidir.

Respuesta correcta:

```json
{"ok": true, "api": "...", "result": {}}
```

Respuesta con error:

```json
{"ok": false, "api": "...", "code": "...", "mensaje": "..."}
```

Códigos de salida: `0` ok · `1` error de negocio (`ok:false`) · `2` uso inválido.

Las respuestas con error traen `ok: false`, `api`, `code` y `mensaje`; si el sobre traía
`request_id`, la respuesta lo repite. El error interno del gateway es `nucleo_no_disponible`
(`ok: false`, exit 1), nunca un traceback.

`MESO_CORE` es el lanzador que el núcleo deja en `state/core/bin/` y que fija `MESO_HOME`.
`MESO_CORE_TOKEN` identifica al proceso; el gateway resuelve la identidad **solo** por el token. Si el
módulo declara otro id recibe `identidad_inconsistente`. Pedir una API que no está en
`compatibility.core_apis` devuelve `api_no_declarada`.

### APIs del gateway

- `registry-capacidades@1`: listar y obtener módulos.
- `politica-consultar@1`: ¿puede este módulo hacer este efecto? El valor por defecto es deny. Con
  `permissions` booleanos se pueden conceder `network` y los efectos de disco (`writes-data`,
  `db-read`, `git-read`, `spawns-process`); `sends-email` y `reads-credentials` no se pueden
  declarar (deny) y `encolar-tarea`/`abrir-terminal` quedan pendientes (deny).
- `eventos-emitir@1`: un evento al registro único del núcleo. El `tipo` tiene que empezar con
  `<id del módulo>.` (si no, `tipo_invalido`).
- `contexto-consultar@1`: `consultar` (la puerta), `grafo` (el ecosistema) e `impacto` (el motor de
  alcance). Necesita `MESO_ECOSYSTEM_ROOT` o un `ecosystem/` junto al núcleo; sin eso responde
  `nucleo_no_disponible`.

Un módulo de entornos de fabricación necesita `eventos-emitir@1` (para dejar registro de cada corrida). No necesita datos del ecosistema: recibe la orden completa (mínimo privilegio).

## 4. Límites y errores

- Entrada: **256 KiB** (262144 bytes pasan; 262145 dan `payload_demasiado_grande`).
- Datos de un evento: **16 KiB** (16384 bytes pasan; 16385 dan `payload_demasiado_grande`), sin
  claves con nombre de secreto **en `datos`**: la comprobación es por subcadena, sin distinguir
  mayúsculas, sobre 8 patrones (`token`, `password`, `passwd`, `secret`, `authorization`,
  `api_key`, `apikey`, `credential`). Una clave como `tokenizado` también se rechaza; una clave
  sensible fuera de `datos` no se mira.
- Errores que el módulo puede recibir: `entrada_invalida`, `payload_demasiado_grande`,
  `api_inexistente`, `version_no_soportada`, `api_no_declarada`, `token_invalido`,
  `identidad_inconsistente`, `op_inexistente`, `tipo_invalido`, `datos_sensibles`, `no_existe`,
  `no_implementado`, `nucleo_no_disponible`.
- Todos los errores traen `mensaje` en castellano y **ninguno** filtra un traceback ni una ruta del
  módulo.
- Cada decisión de política y cada evento aceptado queda en `logs/core-events.jsonl` bajo
  `$MESO_HOME` (ADR 0004).

## 5. Ciclo de vida e instalación

1. La carpeta se copia a mano en `modulos/<id>/`; `instalar` solo acepta un `.meso`:
   `python tools/modulos.py instalar <id>-<version>.meso` (con una carpeta responde `no existe`).
2. `python tools/modulos.py verificar` dice si se puede usar, siempre con motivo.
3. `habilitar` / `deshabilitar` marcan `modulos/estado.json`; no borran nada.
4. `modules.lock.json` guarda la versión y el estado verificados.
5. `.gitignore` ignora `modulos/` entero: no se versiona nada de lo instalado (`modulos/*/`,
   `estado.json`, `observado.json`, `modules.lock.json`).

## 6. Convenciones Python

- Nombres: `snake_case` para funciones y variables, `CapWords` para clases, `UPPER_CASE` para
  constantes de módulo.
- Largo de línea: 100 columnas. Lo fija el `pyproject.toml` del módulo (`line-length = 100`); ruff
  lo marca solo con la regla E en `select` (la plantilla del núcleo la incluye; el `pyproject.toml`
  del núcleo no).
- Docstrings en módulos, clases y funciones públicas.
- Constantes de módulo antes que una clase contenedora; `StrEnum` cuando el valor viaja a JSON.
- Composición antes que herencia; `@dataclass(frozen=True)` para valores inmutables.
- Excepciones específicas, con sufijo `Error`, y `raise ... from` para no perder la causa. Nada de
  `except: pass` ni de tragar el error sin registrarlo.
- CLI con `argparse` y subparsers; `main` devuelve `int` y el entrypoint hace `sys.exit(main())`.
- Archivo de hasta 800 líneas y función de hasta 80. Un archivo que ya pasa el límite no crece.
- Cada cambio de patrón se mide con las pruebas que ya existen.

## 7. Ejemplo de `module.json` para meso-taller

```json
{
  "schema_version": 1,
  "id": "taller",
  "name": "Taller",
  "version": "0.1.0",
  "description": "Entornos efímeros de fabricación: un contenedor limpio por orden que clona, fabrica, prueba, deja artefactos y pushea solo con dictamen aprobado.",
  "compatibility": {
    "meso_core": ">=0.1.0",
    "module_api": 1,
    "core_apis": [
      "eventos-emitir@1"
    ]
  },
  "components": [
    {
      "kind": "cli",
      "id": "taller",
      "descripcion": "fabricar · estado · artefactos · publicar, en JSON.",
      "entrada": {
        "comando": "python",
        "args": [
          "taller.py"
        ]
      }
    }
  ],
  "permissions": {
    "network": true,
    "filesystem": true
  },
  "install": {
    "runtime": "python>=3.11"
  },
  "salud": {
    "operacion": "salud",
    "esperado": {
      "ok": true
    }
  },
  "integrity": {},
  "capacidades": [
    {
      "verbo": "taller:fabricar",
      "entrada": "orden",
      "salida": "corrida"
    },
    {
      "verbo": "taller:estado",
      "entrada": "corrida",
      "salida": "estado"
    },
    {
      "verbo": "taller:artefactos",
      "entrada": "corrida",
      "salida": "archivos"
    },
    {
      "verbo": "taller:publicar",
      "entrada": "corrida",
      "salida": "resultado"
    }
  ]
}
```

Notas del ejemplo:

- `permissions.network: true` para clonar y pushear a GitHub y para el motor de IA; nada más.
- `permissions.filesystem: true` por los artefactos de cada corrida; el clon vive dentro del contenedor.
- Efectos que requieren decisión explícita: pushear a un repo. Sin dictamen aprobado, `publicar` falla.
- `integrity` queda vacío: es reservado. No se inventan hashes.
- Los verbos de `capacidades` son una propuesta para la etapa 2.

## 8. Lo que este módulo necesita del contrato

Deja registro con `eventos-emitir@1`. No declara otras APIs del núcleo en v1 (mínimo privilegio). Todo lo demás lo recibe por su CLI.

## 9. Preguntas de alcance (se cierran en la etapa 1, con OK de Maxi)

1. ¿Ejecutor de la nube en v1? (A: solo diseñado; B: CodeBuild andando.) Recomendada: A.
2. ¿Imagen base? (A: Dockerfile propio; B: devcontainer.) Recomendada: decidir en la etapa 1.
3. ¿Push de rama o merge a master? (A: rama `fabrica/<tarea>-<n>` y el merge lo hace el publicador; B: merge directo.) Recomendada: A.

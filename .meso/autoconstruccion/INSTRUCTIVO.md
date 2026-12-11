# Instructivo de autoconstrucción · meso-taller

> Para un agente que no conoce Mesopotamia. Leé este archivo completo, después `contrato.md`, y
> ejecutá `orden-1.md`. No hace falta el bus ni otra documentación para empezar.
>
> Versión 1 · 2026-12-10 · contrato del núcleo resumido desde `fbc09ff`.


> **REEMPLAZADO (2026-12-11).** Este instructivo describía un **contenedor por orden con el
> agente adentro** y las operaciones `fabricar`, `estado`, `artefactos` y `publicar`. La
> definición vigente está en `.meso/completar/HOJA-DE-RUTA.md` y en `docs/contrato-taller.md`:
> **el taller fabrica entornos, no código**. Una imagen por perfil de herramientas (java17,
> java21, node20) con el worktree montado y las cachés en volúmenes con nombre; no corre agentes
> y no pushea por orden. Lo que sigue de cada etapa se pide en
> `.meso/autoconstruccion/orden-2.md` y siguientes. Este archivo queda sólo como historia del
> diseño del 10/12.

## 1. Propósito

Fabricar `meso-taller`: **entornos efímeros de fabricación**. Por cada orden, un contenedor limpio que se comporta como un checkout local: clona el repo de la orden en el sha base, en una rama `fabrica/<tarea>-<n>`; corre el agente con la orden y solo las credenciales que necesita; corre las pruebas; deja reporte y diff como artefactos y, **solo con dictamen aprobado**, pushea la rama al repo que corresponde. Después el contenedor se destruye. En local con Docker; en AWS con CodeBuild o ECS Fargate y secretos en Secrets Manager. Cada orden en su clon elimina la carrera del publicador y los temporales imborrables del sandbox de Windows.

**Estado: diseño. No se fabrica hasta que estén construidos el núcleo y sus módulos principales (Maxi, 10/12). Es el segundo objetivo: portar la fábrica a la nube (AWS/Bedrock) y después fabricar en lote.** Diseño de origen: `mesopotamia/.local-work/claude-chat/plan-modulos/diseno-transporte-y-taller-2026-12-10.md`.

## 2. Alcance

**Entra**

- El manifiesto `module.json` y una CLI (`fabricar`, `estado`, `artefactos`, `publicar`) que hable con el núcleo solo por el gateway.
- La imagen base de la fábrica (Python, git y herramientas) y su receta versionada.
- Clon por orden en el sha base, rama propia y destrucción al terminar.
- Artefactos de cada corrida: reporte, diff, log de pruebas.
- `publicar` que pushea solo con dictamen aprobado y nunca con force-push.
- Un ejecutor local (Docker) y la interfaz para un ejecutor en la nube (CodeBuild o Fargate), este último solo diseñado en v1.

**No entra**

- Decidir qué orden va (eso es la cola y la máquina de estados).
- Guardar credenciales en la imagen o en el repo: se inyectan por corrida y vencen.
- Revisar el trabajo: el dictamen sigue siendo del revisor.
- Correr en la Mac del trabajo.

## 3. Dependencias

- Usa el motor de agentes configurado (dsh o Bedrock) y el bus (o `meso-transporte` cuando exista).
- Python 3.11 o posterior; `pytest`; Docker local para el ejecutor local.
- Sale a la red para clonar y pushear a GitHub y, en la nube, para el motor de IA (`permissions.network: true`, justificado).
- El repo de Mesopotamia disponible solo para validar el manifiesto y leer el contrato.

## 4. Etapas (en este orden)

No pases a la etapa siguiente sin cerrar la anterior.

### Etapa 1 · Investigar

Dejá `docs/investigacion-taller.md` con al menos cuatro fuentes públicas (estándares, documentación y herramientas de
referencia), cada una con URL y fecha de consulta. Para cada fuente anotá: qué problema resuelve, qué
adoptamos, qué no adoptamos y por qué. Cubrí como mínimo:

- runners efímeros (GitHub Actions efímeros, AWS CodeBuild, ECS Fargate): ciclo de vida, costo y límites;
- entornos reproducibles: devcontainers, Nix, Dagger; qué se adopta para la imagen base;
- sandboxes de agentes de código (arneses tipo SWE-bench, OpenHands): aislamiento, artefactos y trazas;
- credenciales de corta vida por tarea y mínimo privilegio (tokens con alcance a un repo, Secrets Manager);
- git en entornos efímeros: clon superficial, sha fijo, ramas por tarea y push sin force;
- costo y tiempo de arranque de un contenedor por orden frente a reutilizar.

Cerrá con dos listas: **decisiones para la etapa 2** y **preguntas abiertas para Maxi**. No inventes
fuentes ni datos: lo que no puedas resolver va como «sin resolver».

### Etapa 2 · Definir el contrato del módulo

Partí del ejemplo de `module.json` de `contrato.md` y ajustalo solo si la investigación lo justifica.
Definí:

- el `id`, `name`, `version` y `description`;
- las `core_apis` que realmente vas a usar;
- los verbos de `capacidades` y el formato JSON de entrada y salida de cada uno;
- qué hace `salud` y qué devuelve.

Escribí `docs/contrato-taller.md` con los formatos de `orden`, `corrida`, `estado`, `archivos` y `resultado`. Ningún campo puede llamarse como un
secreto (`token`, `password`, `secret`, `authorization`, `api_key`…). Las credenciales, si hicieran
falta, se leen del entorno o de un almacén de secretos; nunca del repo.

### Etapa 3 · Construir el mínimo que cumple el contrato

Una CLI con, como mínimo, estas operaciones:

- `salud`: responde `{"ok": true}` sin salir a la red y avisa si Docker no está.
- `fabricar`: recibe una `orden` (repo, sha base, tarea y texto de la orden) y devuelve una `corrida` con su id; levanta el contenedor, clona, corre el agente y las pruebas.
- `estado`: devuelve el estado de una `corrida` (preparando, fabricando, probando, lista, fallida, publicada).
- `artefactos`: devuelve los `archivos` de la corrida (reporte, diff, log de pruebas).
- `publicar`: con dictamen aprobado, pushea la rama de la corrida sin force; sin dictamen, falla con un error claro.

El módulo habla con el núcleo solo por `$MESO_CORE <api>[@N] <operacion>`, con JSON por stdin y
stdout. Nunca importa el núcleo. En Windows `MESO_CORE` apunta a `meso-core.cmd`: la sonda del núcleo
lo invoca como `cmd /c "$MESO_CORE" <api> <operacion>`, y conviene hacerlo así por portabilidad. Si
falta un dato o una dependencia, falla con un error claro y no con un traceback.

### Etapa 4 · Probar

- Pruebas unitarias con un doble o con datos grabados: **nunca salen a la red**.
- La operación `salud` responde `ok: true`.
- El manifiesto valida con `python <MESOPOTAMIA>/tools/modulos.py verificar` y, además, con
  `jsonschema` contra `packages/dominio_software/schema/module.schema.json`. `verificar` usa un
  chequeo propio más laxo: acepta campos extra, `description` vacía o `core_apis` sin `@N`.
- Para verificar, el módulo tiene que estar en `$MESO_HOME/modulos/taller/`: copiá la carpeta o
  instalá el `.meso`. `verificar` lee ahí y reescribe `modules.lock.json`; con `MESO_HOME` en un
  temporal no escribís en el repo del núcleo.
- Casos golden si el módulo responde preguntas.
- Un caso que demuestre que dos corridas sobre el mismo repo no se pisan (cada una en su clon), que el contenedor se destruye al terminar y que `publicar` sin dictamen aprobado falla sin tocar el remoto.

### Etapa 5 · Documentar solo lo entregado

`README.md` dice qué hace el módulo, cómo se instala y cómo se usa, con ejemplos. En `docs/` queda la
investigación y el contrato. No documentes lo que no existe. No pegues valores de credenciales: solo
los nombres de las variables de entorno.

## 5. Reglas

1. **Bien probado antes que rápido.** Una entrega rota o un dato mal guardado es peor que un módulo
   que tarda un día más.
2. **Ninguna clave ni `.env` en el repo.** Credenciales solo por variables de entorno o almacén de
   secretos. Tampoco en pruebas, reportes ni documentación.
3. **No copies código ni texto de `C:\workspace\magi-toolkit`.** Investigá y escribí lo propio.
4. **Convenciones Python de Mesopotamia:** `snake_case`; líneas de hasta 100 columnas (el
   `pyproject.toml` del módulo fija `line-length = 100`; ruff solo lo marca con la regla E en
   `select`, como en la plantilla del núcleo); docstrings en lo público; archivos de hasta 800
   líneas y funciones de hasta 80; excepciones específicas con `raise ... from`; nada de
   `except: pass`; `argparse` para la CLI; pruebas con `pytest`.
5. **Nada de nombres de clientes, empresas usuarias, personas ni hosts internos** en el repo.
   Estándares y productos públicos se pueden citar.
6. **El módulo habla con el núcleo solo por el contrato.** Si necesita algo que el núcleo no ofrece,
   se anota como pregunta; no se inventa una API.
7. **Lo generado se puede abrir sin red:** plantillas, estilos y fuentes salen del repo o van embebidos; si algo externo es imprescindible, se declara en `permissions.network` y se justifica.

## 6. Entregables de la fabricación

```text
meso-taller/
├── module.json
├── pyproject.toml
├── pytest.ini
├── taller.py                (o el paquete taller/ con su entrada)
├── tests/
│   └── test_taller.py
├── README.md
└── docs/
    ├── investigacion-taller.md
    └── contrato-taller.md
```

En la orden que crea este instructivo **no** se entrega nada de esto: solo estos tres Markdown. La
fabricación del módulo es un trabajo posterior.

## 7. Aceptación (la que hereda la fabricación)

| ID | Comando | Resultado esperado |
|---|---|---|
| AC-F1 | `python -m pytest -q` | 0 fallas, código 0 |
| AC-F2 | `python taller.py salud` | JSON con `ok: true`, código 0 |
| AC-F3 | `python <MESOPOTAMIA>/tools/modulos.py verificar taller` | estado `usable` (o `incompatible` con el motivo concreto), nunca `manifiesto-invalido` |
| AC-F4 | `python -c "import pathlib; r=pathlib.Path('README.md'); d=pathlib.Path('docs'); assert r.is_file() and len(r.read_text(encoding='utf-8').strip().splitlines()) > 1, 'README vacio'; assert len(list(d.glob('*.md'))) >= 2, 'faltan docs'; print('README y docs presentes')"` | código 0; README con contenido y los dos documentos de `docs/`; que digan solo lo entregado se revisa a mano |
| AC-F5 | `python -c "import pathlib; assert not list(pathlib.Path('.').rglob('.env'))"` | código 0 |
| AC-F6 | red apagada + `python -m pytest -q` | 0 fallas: las pruebas no salen a la red |

AC-F3 lee `$MESO_HOME/modulos/` (por defecto, la raíz de `<MESOPOTAMIA>`): el módulo tiene que estar
instalado ahí antes de correrlo. Si el núcleo es de solo lectura, poné `MESO_HOME` en un temporal con
`modulos/taller/` adentro; `verificar` reescribe `modules.lock.json` en ese home.

Si el ambiente no permite comprobar alguna, se escribe `NO VERIFICADO` con el motivo. No se inventa un
resultado.

## 8. Si algo no cierra

- **Regla 0:** si traba algo trivial (formato, un archivo accesorio) y no toca diseño, seguridad ni
  datos, recortalo, anotalo bajo `Recortado:` y seguí.
- Si falta una decisión de alcance, preguntá a Maxi con **opciones numeradas** y qué hacés con cada
  una; no decidas por tu cuenta.
- Si el contrato de Mesopotamia se contradice o le falta algo para este módulo, anotalo como
  «pregunta abierta para Maxi» y seguí con lo que no dependa de eso.
- Si necesitás tocar un archivo fuera de la lista permitida, no lo toques: escalá con la opción
  recomendada marcada.

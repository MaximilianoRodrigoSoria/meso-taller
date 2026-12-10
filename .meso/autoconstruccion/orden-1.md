# Orden de fabricación 1 · meso-taller · Etapa 1: investigación

> Esta orden la ejecuta el agente que fabrique el módulo en otra máquina. Su fuente es este mismo
> instructivo (`.meso/autoconstruccion/INSTRUCTIVO.md`); **no es una orden del bus de Mesopotamia**.
> Antes de empezar, leé `INSTRUCTIVO.md` y `contrato.md` completos.

`estado: pendiente` · `prioridad: 1` · `estimado: 45 min` · `riesgo: bajo` · `repo: meso-taller`

`contexto:` primera de las cinco etapas de la autoconstrucción de `meso-taller`.

`objetivo:` dejar la investigación que decide cómo se construye el módulo, con fuentes y con lo que se
adopta o se descarta.

## Objetivo único

Dejar `docs/investigacion-taller.md` con la investigación de la etapa 1: al menos cuatro fuentes públicas, qué resuelve
cada una, qué se adopta y qué no, más las decisiones que pasan a la etapa 2 y las preguntas abiertas
para Maxi. **No se escribe código en esta orden.**

## Alcance

- **Escribís solo:** `docs/investigacion-taller.md`.
- **Crear/borrar/mover:** crear ese archivo y su carpeta `docs/` si no existe. Nada más.
- **Prohibido:** código, tests, `module.json`, `README.md`, tocar otros archivos del repo, leer o
  copiar de `C:\workspace\magi-toolkit`.
- **Nada de datos inventados.** Una fuente que no se pudo abrir va como «sin resolver», no como «no
  hay».
- **Sin nombres de clientes, empresas usuarias, personas ni hosts internos.** Estándares y productos
  públicos se pueden citar.

## Qué investigar

Cubrí estos temas, con al menos una fuente por tema cuando exista:

1. Runners efímeros (GitHub Actions efímeros, AWS CodeBuild, ECS Fargate): ciclo de vida, costo y límites.
2. Entornos reproducibles: devcontainers, Nix, Dagger; qué se adopta para la imagen base.
3. Sandboxes de agentes de código (arneses tipo SWE-bench, OpenHands): aislamiento, artefactos y trazas.
4. Credenciales de corta vida por tarea y mínimo privilegio (tokens con alcance a un repo, Secrets Manager).
5. Git en entornos efímeros: clon superficial, sha fijo, ramas por tarea y push sin force.
6. Costo y tiempo de arranque de un contenedor por orden frente a reutilizar.

## Formato del entregable

`docs/investigacion-taller.md` con esta forma:

```markdown
# Investigación · taller

## Fuentes
| # | Fuente (URL y fecha de consulta) | Qué problema resuelve | Qué adoptamos | Qué no adoptamos y por qué |
|---|---|---|---|---|
| 1 | ... | ... | ... | ... |
| 2 | ... | ... | ... | ... |
| 3 | ... | ... | ... | ... |
| 4 | ... | ... | ... | ... |

## Decisiones para la etapa 2
- ...

## Preguntas abiertas para Maxi
- ...

## Sin resolver
- ...
```

Cada fila de la tabla tiene que decir algo en «Qué adoptamos» y en «Qué no adoptamos y por qué». Una
fila con «depende» no sirve: si no se puede decidir, va en «Preguntas abiertas» o en «Sin resolver».

## Aceptación

| ID | Comando | Resultado esperado |
|---|---|---|
| AC-01 | `python -c "import pathlib; p=pathlib.Path('docs/investigacion-taller.md'); assert p.is_file(), 'falta el archivo'; assert p.stat().st_size > 0, 'archivo vacio'; print(p.stat().st_size)"` | código 0 y un tamaño mayor que 0 |
| AC-02 | `python -c "import pathlib; lineas=pathlib.Path('docs/investigacion-taller.md').read_text(encoding='utf-8').splitlines(); n=sum(1 for l in lineas if 'http' in l); assert n >= 4, n; print('fuentes', n)"` | código 0; al menos 4 líneas con URL |
| AC-03 | `python -c "import pathlib; lineas=pathlib.Path('docs/investigacion-taller.md').read_text(encoding='utf-8').splitlines(); n=sum(1 for l in lineas if l.startswith(chr(124))); assert n >= 6, n; print('filas de tabla', n)"` | código 0; la tabla tiene encabezado y al menos 4 fuentes |
| AC-04 | `python -c "import subprocess; r=subprocess.run(['git','status','--porcelain','-uall'],capture_output=True,text=True); assert r.returncode == 0, 'no es un repo git'; assert '.py' not in r.stdout and '.json' not in r.stdout, r.stdout; print('solo docs')"` | código 0; no se agregó código ni manifiesto |
| AC-05 | `python -c "import pathlib; t=pathlib.Path('docs/investigacion-taller.md').read_text(encoding='utf-8'); assert 'Preguntas abiertas' in t and 'Sin resolver' in t; print('secciones ok')"` | código 0; las dos secciones existen |

Si un comando no se puede correr en el ambiente, se anota `NO VERIFICADO` con el motivo. No se
inventa la salida.

## Cómo se prueba

Caso: un agente que no conoce Mesopotamia abre `INSTRUCTIVO.md`, corre esta orden y produce un archivo
que permite empezar la etapa 2 sin preguntar nada que ya esté respondido.

Oráculo: los comandos de la tabla de aceptación, más una lectura humana de la tabla de fuentes. La
salida real de cada comando se pega en el reporte de la fabricación.

## Si pasa algo

- **Regla 0:** si traba algo trivial (formato, una tilde, un enlace) y no toca diseño, seguridad ni
  datos, recortalo, anotalo bajo `Recortado:` y seguí.
- Si una fuente no carga o no es confiable: anotala como «sin resolver» y seguí con las demás. No la
  reemplaces por una inventada.
- Si aparece una decisión de alcance, no la tomes: va a «Preguntas abiertas para Maxi» con opciones
  numeradas y qué harías con cada una.
- Si necesitás tocar un archivo fuera de «Escribís solo», no lo toques: escalá con la opción
  recomendada marcada.
- Si el contrato de `contrato.md` se contradice con lo que encontrás, anotalo como pregunta abierta y
  seguí con lo que no dependa de eso.

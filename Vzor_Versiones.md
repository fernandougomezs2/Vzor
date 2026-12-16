# Vzor — Versiones y etapas de desarrollo

## Propósito

Este documento mantiene el alcance real de cada versión. Vzor es una capa de
confianza para datos que complementa pandas y otros backends; no es un reemplazo
de pandas ni un motor general de ingesta.

## Estado actual

```text
v0.1 — Core                                      COMPLETE
v0.2 — Validación, drift y uso operativo         COMPLETE
v0.3 — Madurez, reporting y UX avanzada          COMPLETE
v0.4 — Hardening, performance y backends         COMPLETE
v0.5 — Detección conservadora de anomalías y reportes HTML bilingües (ES/EN)  COMPLETE
v0.6 — Data Contracts explícitos                  PLANNED
v0.7 — Join Risk Analysis                         PLANNED
```

# v0.1 — Core — COMPLETE

Objetivo cumplido: Vzor entiende y representa datasets mediante un core Rust y
una API Python para pandas.

Incluye:

- workspace Rust, PyO3 y maturin;
- profiling estructural y estadísticas numéricas;
- tipos lógicos;
- schema observado;
- schema sugerido conservador;
- API pública `version`, `profile`, `observed_schema`, `suggest_schema` e
  `inspect`;
- modelos Python inmutables.

Invariante principal: una observación no se convierte automáticamente en una
restricción de negocio. En particular, los rangos numéricos observados no se
promueven a constraints sugeridos.

# v0.2 — Functional — COMPLETE

Objetivo cumplido: Vzor puede validar contratos persistidos, comparar datasets,
interpretar schema drift y operar desde una CLI determinista.

## Subfases cerradas

```text
2.1 — Modelos de validación
2.2 — Motor de validación
2.3 — Modelos de comparación
2.4 — Motor de comparación
2.5 — Schema drift
2.6 — Persistencia JSON versionada
2.7 — CLI
2.8 — Outputs agent-ready
2.9 — UX vertical y cierre
```

## Capacidades reales

- validación de columnas requeridas e inesperadas, tipos, nullability, valores
  permitidos y rangos explícitos;
- comparación factual de row count, columnas, tipos lógicos, nullability,
  cardinalidad, rangos y valores observados;
- interpretación separada de schema drift únicamente para cambios
  estructurales;
- persistencia JSON de suggested schemas;
- CLI para `profile`, `inspect`, `suggest-schema`, `validate`, `compare` y
  `drift`;
- outputs JSON agent-ready con códigos externos estables;
- representación vertical de los modelos públicos en notebook y REPL.

La subfase v0.3.1 publica reportes Python sobre los mismos resultados
estructurados, sin modificar la versión del paquete (`0.2.0`) ni los formatos
externos. La API pública actual es:

```python
vzor.version()
vzor.profile(df)
vzor.observed_schema(df)
vzor.suggest_schema(df)
vzor.inspect(df)
vzor.validate(df, schema)
vzor.compare(before, after)
vzor.schema_drift(before, after)
```

Las nuevas funciones devuelven reportes inmutables con un resultado completo y
un resumen; las reglas de negocio se mantienen en Rust.

## Contratos de versión independientes

```text
Package version:             0.5.0
Persistence format_version:  1
Agent output_version:         1
```

El número de versión del paquete no modifica automáticamente ninguno de los dos
formatos externos.

## v0.4.2 — Licencia MIT y metadata de PyPI

Release de mantenimiento sin cambios de runtime, API, CLI, dependencias ni
formatos. Vzor v0.4.2 y releases futuras usan la licencia MIT estándar y
metadata PEP 639. Los artefactos ya publicados conservan la licencia histórica
incluida en cada artefacto; no se reescriben tags ni releases anteriores.

## v0.4.1 — Licencia Vzor Community and SaaS License 1.0

Actualización legal sin cambios de runtime, API, CLI, dependencias ni formatos.
Vzor pasa de MIT a una licencia source-available: sigue siendo gratuito salvo
para cada producto SaaS comercial que use Vzor y supere USD 5,000 de ingresos
brutos acumulados; en ese caso aplica USD 149/año por producto tras 30 días de
gracia. `output_version = 1` y `format_version = 1` no cambian.

# v0.3 — Madurez, reporting y UX avanzada — COMPLETE

Objetivo cumplido: mejorar la experiencia de uso recurrente y la presentación
sin debilitar los contratos estructurados.

## v0.3.1 — Reporting y resúmenes

**COMPLETE.** `validate`, `compare` y `schema_drift` exponen reportes Python
inmutables, deterministas y orientados a notebook/REPL. La CLI, los outputs
agent-ready y el formato de persistencia no cambian.

## v0.3.2 — Human-readable summaries

**COMPLETE.** `InspectionReport`, `ValidationReport`, `ComparisonReport` y
`SchemaDriftReport` exponen la propiedad derivada `human_summary`. Sus textos
son breves, deterministas y se generan exclusivamente desde sus summaries; no
se modifican el payload agent-ready, la CLI ni los formatos externos.

## v0.3.3 — UX Python avanzada

**COMPLETE.** Los reportes delegan estados y conteos frecuentes y ofrecen
tuplas filtradas (`errors`, `warnings`, `added`, `removed`, `changed` y
`unchanged`) sin duplicar estado. Los modelos de profile, observed schema y
suggested schema conservan su lookup exacto y case-sensitive `column(name)`.
El `repr`, la igualdad, la CLI y los formatos externos permanecen intactos.

## v0.3.4 — UX CLI

**COMPLETE.** La ayuda general y por comando explica propósito, archivos y
exit codes. Errores de rutas, formatos de entrada, carga y persistencia se
presentan limpiamente en stderr con exit code `2`; la JSON agent-ready, sus
exit codes condicionales y los formatos externos no cambian.

## v0.3.5 — AGENTS.md

**COMPLETE.** La raíz del repositorio incluye `AGENTS.md`, una guía opcional en
inglés para asistentes/agentes sobre API pública, arquitectura, semánticas y
contratos estables. No forma parte del runtime ni modifica CLI, persistencia o
formatos externos.

## v0.3.6 — Documentación y ejemplos profesionales

**COMPLETE.** Se añaden README en inglés, documentación de inicio/conceptos/
workflows y un ejemplo autocontenido que usa exclusivamente la API pública.
No se modifican runtime, CLI, persistencia ni formatos externos.

## v0.3.7 — Hardening final y cierre

**COMPLETE.** Se auditan API, contratos, documentación, determinismo,
dependencias, empaquetado y casos límite; se incorpora la licencia MIT formal
(sustituida temporalmente por Vzor Community and SaaS License 1.0 en v0.4.1 y
restaurada para v0.4.2),
se valida un wheel release desde un entorno limpio y se cierra el paquete como
`0.3.0`. `output_version = 1` y `format_version = 1` permanecen sin cambios.

## Package release v0.3.2 — Compact Report Repr

**COMPLETE.** Los cuatro reportes públicos muestran en `repr` su summary
completo y previews estructurales de hasta cinco elementos. Inspection evita
expandir perfiles, schemas y estadísticas; validation y drift muestran issues
compactos; comparison no incluye snapshots before/after. Los datos, accessors,
`human_summary`, HTML, CLI y contratos versionados permanecen sin cambios.

## Package release v0.3.1 — HTML reporting + bounded repr

**COMPLETE.** Los cuatro reportes públicos incorporan `to_html(path)` para una
vista completa, local y autosuficiente. El `repr` limita cada colección a cinco
elementos completos y muestra `... N more items`, sin modificar los datos ni
los accessors. La CLI y los contratos versionados permanecen sin cambios.

No convertir reportes o recomendaciones en la fuente de verdad: los resultados
estructurados siguen siendo el contrato.

# v0.4 — Hardening, performance, escalabilidad y backends

## v0.4.1 — Benchmark Baseline & Memory Inventory — COMPLETE

La subfase crea infraestructura local y reproducible para medir runtime,
throughput, tiempos de carga y peak working set/RSS contextualizado por
hardware. Los perfiles incluyen baseline, numeric, many_nulls,
high_cardinality, heavy_strings, categorical y wide; los objetivos de 5M filas
son stress-test targets bajo evaluación, no una afirmación de soporte general.

No cambia runtime, bindings, API, contratos, persistencia, CLI, HTML, `repr`,
ni las versiones `0.3.2`, `output_version = 1` y `format_version = 1`.

## v0.4.2-A — Eliminar clones redundantes — COMPLETE

Esta subfase limita el cambio a ownership interno Rust: profiling toma una
referencia a `DatasetInput` para que observed schema, suggested schema e
inspection no clonen sus vectores y strings de entrada. No cambia API, datos
factuales, semánticas ni formatos. El conteo exacto de únicos, strings,
normalización Python, buffers, GIL, Arrow, Polars y compare/drift quedan fuera
de alcance para subfases posteriores.

## v0.4.2-B — Reducción de materialización Python/Rust — COMPLETE

Esta subfase elimina la lista Python normalizada completa y el
`Vec<Py<PyAny>>` redundante en la frontera privada pandas/PyO3. Las series de
enteros signed sin nulos, float y Boolean sin nulos se consumen directamente;
los dtypes que requieren normalización conservan un generador para preservar
nulls, overflow, errores y transporte datetime existentes. Rust conserva su
`Vec<ProfileValue>` propio. No hay API nueva, cambios semánticos, dependencias,
Arrow, Polars, unsafe, paralelismo ni cambio de versión.

## v0.4.2-C — Optimización String y unique_count exacto — COMPLETE

El conteo exacto de únicos presta `&str` desde `DatasetInput` mientras perfila,
en lugar de clonar cada string distinto para `HashSet<String>`. Los valores
observados siguen siendo propios, ordenados y limitados a 50; alta cardinalidad
mantiene `observed_values = None` sin clonar masivamente. No cambia API,
exactitud, orden, hasher, dependencias, unsafe ni versiones.

## v0.4.2-D — Optimización Compare y Schema Drift — COMPLETE

Compare conserva snapshots completos porque son parte de su resultado. Schema
drift reutiliza un recorrido factual interno y usa una ruta estructural privada
que evita unique count, rangos, valores observados y snapshots que drift no
interpreta. Mantiene orden, códigos, severidades, errores numéricos y API; no
hay caché, estado global, unsafe, dependencias ni cambio de versión.

## v0.4.2-E — Performance Hardening & Final Benchmark — COMPLETE

La subfase cierra v0.4.2 con una auditoría de contratos, dependencias y
determinismo, las suites Rust/Python y una matriz final reproducible de 100k y
1M filas. El reporte `docs/v0.4.2-e-final-performance-report.md` conserva los
tiempos, throughput, lectura y peak working set, junto con la comparación
contra v0.4.1. El stress test 5M queda sin ejecutar: no existía fixture y la
extrapolación conservadora requería ~8.36 GiB en un equipo de 15.34 GiB sin
telemetría fiable de memoria libre; no se generó bajo riesgo de paginación.
No se cambiaron runtime, API, semánticas, dependencias, versiones ni formatos.

## v0.4.3 — Polars Backend — COMPLETE

Vzor acepta `polars.DataFrame` materializado mediante el extra opcional
`vzor[polars]`, sin conversión a pandas ni API nueva. Pandas sigue intacto;
LazyFrame queda fuera de alcance. La normalización privada permite también
compare y drift entre ambos backends. Detalles y límites: `docs/v0.4.3-polars-backend.md`.

## v0.4.4 — Cross-Backend Parity & Efficient Buffers — COMPLETE

La frontera privada conserva un `DatasetInput` propio en Rust. Polars evita su
generador/normalizador Python para numéricos y Boolean no-null mediante la ruta
typed existente; nullables, UInt64, strings, categorías y temporal conservan
fallbacks comprobados. No hay zero-copy, Arrow obligatorio, unsafe, GIL release
ni cambio de contratos. Auditoría, clasificación y benchmarks en
`docs/v0.4.4-cross-backend-buffers.md`.

## v0.4.5 — Large-Data Hardening — COMPLETE

La infraestructura de benchmarks ahora registra memoria física disponible y el
delta peak sobre el DataFrame cargado, con un guardrail externo del 70% para
decidir escalado progresivo. En el hardware documentado se stress-testearon
baseline Polars hasta 2M filas; 3M y 5M quedaron bloqueados por seguridad, no
como una afirmación de soporte. Detalles: `docs/v0.4.5-large-data-hardening.md`.

## v0.4.6 — Compatibility, CI & Wheels — COMPLETE

La subfase formaliza el soporte de CPython 3.12 y 3.13 para Windows y Linux
x86-64, con pandas por defecto y Polars opcional. Incluye rangos de dependencias
conservadores, matriz CI para versiones mínima y actual de ambos backends,
builds de wheels por intérprete y smoke tests de instalación limpia. La matriz
remota pasó en Windows/Linux x86-64 y CPython 3.12/3.13, incluidos pandas y
Polars mínimo/actual, backends mixtos, instalaciones limpias y cuatro wheels.
No publica artefactos, ni modifica API, semánticas, runtime, formatos o versión
del paquete.

## v0.4.7 — Fuzzing, Documentation & Release Hardening — COMPLETE

La subfase final de v0.4 agrega targets Rust de propiedades con semilla fija,
regresiones públicas de bordes y documentación de release. Mantiene API,
semánticas, CLI, HTML, persistencia, `output_version = 1` y
`format_version = 1`; no añade Hypothesis, cargo-fuzz, nightly ni dependencias
runtime. La evidencia y los límites de release están en
`docs/v0.4.7-hardening.md` y `docs/release-checklist-v0.4.0.md`.

Objetivo: robustecer y medir el motor para datasets mayores y backends
adicionales.

Áreas candidatas:

- hardening y casos límite;
- profiling y validación de rendimiento;
- reducción medida de copias;
- paralelización donde los benchmarks la justifiquen;
- interoperabilidad con Arrow;
- evaluación de un backend Polars;
- escalabilidad y consumo de memoria.

Vzor seguirá complementando pandas/Polars. No son objetivos centrales de v0.4:

- un `read_csv` propio;
- un `read_excel` propio;
- una ingestion layer pública;
- reemplazar los lectores o DataFrames del ecosistema.

# v0.5 — Detección conservadora de anomalías y reportes HTML bilingües

Objetivo: incorporar detección conservadora y determinista de anomalías de
calidad de datos en el núcleo Rust y ofrecer reportes HTML profesionales,
accesibles y bilingües (español/inglés), manteniendo el machine payload como
fuente de verdad y sin añadir limpieza ni transformación automática.

Áreas candidatas:

- advertencias deterministas y conservadoras de anomalías de calidad;
- extensiones controladas de validación para reglas explícitas;
- reportes HTML profesionales, accesibles y bilingües (español/inglés);
- preservación del machine payload como fuente de verdad.

# Fuera del roadmap comprometido

- plataforma cloud;
- base de datos propia;
- dashboard SaaS;
- ETL completo;
- agente IA integrado;
- LLM como dependencia;
- corrección automática de reglas de negocio;
- sistema de plugins complejo.

# Regla de desarrollo

Cada versión debe cerrar sus invariantes, pruebas y contratos antes de ampliar
la siguiente:

```text
v0.1 = entender
v0.2 = validar y operar
v0.3 = madurar y reportar
v0.4 = robustecer y escalar
v0.5 = detectar anomalías y reportar
```

Principio rector:

> Detectar antes de corregir. Observar antes de restringir. Validar antes de
> confiar.

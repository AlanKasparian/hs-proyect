# 7. Memoria y datos

Decisión de Alan (2026-12-12): la memoria a largo plazo del agente se guarda en un **grafo de
conocimiento** indexado, no solo en archivos planos. Este documento explica qué guarda Hermes
por defecto, qué se añade y con qué reglas. El estado se evalúa en la tarea T7 de
[00-plan.md](00-plan.md).

Fuentes (leídas el 2026-12-12; Hermes cambia rápido, vuelve a comprobarlas antes de configurar):
- https://hermesagent.com/docs/user-guide/features/memory
- https://hermesagent.com/docs/user-guide/features/memory-providers
- https://hermesagent.com/docs/developer-guide/memory-provider-plugin
- https://github.com/vectorize-io/hindsight

> **2027-01-01:** en T7 se compara Hindsight con `claude-mem` ([wiki](../../wiki/claude-mem.md)) antes
> de decidir. Lo de abajo describe la opción Hindsight.

## 1. Qué guarda Hermes de serie [Seguro según docs]
| Qué | Dónde (dentro de `HERMES_HOME`) | Notas |
|---|---|---|
| Notas del agente | `memories/MEMORY.md` | Máximo 2.200 caracteres (~800 tokens). Entradas separadas por `§`. |
| Perfil de Alan | `memories/USER.md` | Máximo 1.375 caracteres (~500 tokens). |
| Historial de conversaciones | `state.db` (SQLite + FTS5) | Búsqueda de texto completo, sin resumir. |
| Personalidad | `SOUL.md` | Borrador en [../config/SOUL.md](../config/SOUL.md). |

- La memoria se inyecta **una vez al empezar cada sesión** ("frozen snapshot"). Lo que se
  guarde a mitad de conversación se verá en la siguiente sesión.
- `memory.write_approval: true` obliga a aprobar cada escritura en MEMORY.md/USER.md.
- Si se supera el límite, la herramienta da error y el agente tiene que condensar. Por eso
  estos archivos sirven para lo esencial, no para acumular.

## 2. Qué se añade: Hindsight (grafo)
Hermes admite **un** proveedor de memoria externo a la vez, y MEMORY.md/USER.md siguen activos
junto a él. De los proveedores que lista la documentación, el único con grafo de conocimiento
(entidades y relaciones con resolución de entidades) **y** autoalojable es **Hindsight**
(vectorize-io, licencia MIT) [Seguro según docs].

- Herramientas que da al agente: `hindsight_retain` (guardar extrayendo entidades),
  `hindsight_recall` (buscar con varias estrategias) y `hindsight_reflect` (sintetizar).
- Configuración: `$HERMES_HOME/hindsight/config.json`. Hermes ignora la sección
  `memory.hindsight` de `config.yaml`.
- Modos: `cloud`, `local_embedded` (dentro del contenedor de Hermes) o `local_external`
  (servidor aparte).

### Diseño propuesto
- **Modo `local_external`**: Hindsight en su propio contenedor, en la red interna `secretaria`,
  **sin puertos publicados**. Se elige este modo y no `local_embedded` porque así tiene su
  propio `mem_limit`, se actualiza por separado, y Hermes no instala paquetes en caliente
  (`security.allow_lazy_installs` puede quedarse desactivado). Además, la imagen oficial de
  Hermes **desactiva** las instalaciones en caliente, así que `local_embedded` no funcionaría
  sin una imagen propia [Seguro según docs, 2026-12-18].
- El plugin de Hermes para Hindsight va en `/opt/data/plugins/`, que se monta `:ro` desde
  `config/plugins/` con solo lo revisado por Alan. Si necesita un SDK de Python que no trae la
  imagen, hará falta una imagen propia (pendiente 18).
- Imagen `images.hindsight.ai/hindsight:latest`, con la API en el 8888 y la UI en el 9999.
  Base de datos Postgres embebida (pg0) en un volumen dentro de `./data/hindsight/`
  [Probable: deducido del volumen `/home/hindsight/.pg0`]. Fijar una versión concreta, nunca
  `latest`.
- La UI (9999) no se publica. Si hace falta mirar el grafo, se publica temporalmente en
  `100.113.74.28` y se quita después.
- **LLM de extracción**: Hindsight llama a un LLM para sacar entidades de cada turno.
  - Por defecto, Claude Haiku (proveedor `anthropic`), con su propia clave y su propio tope de
    gasto.
  - Ollama local solo si sobra RAM: un modelo de 1-4B extrae peor las entidades [Probable].
  - Nunca `claude-code` (suscripción): mismo problema de términos que el PLAN A de
    [02-arquitectura.md](02-arquitectura.md).
- Embeddings: Hindsight menciona `hs-embed-1` (112M parámetros, 384 dimensiones). Hay que
  confirmar si va dentro de la imagen o es un servicio externo (pendiente 12).

### Configuración prevista (borrador; no se aplica hasta T7)
Claves sacadas de la documentación; los valores son propuesta.
```json
{
  "mode": "local_external",
  "bank_id": "secretaria",
  "recall_budget": "low",
  "memory_mode": "hybrid",
  "auto_retain": true,
  "auto_recall": true,
  "retain_async": true,
  "retain_tags": ["origen:alan"]
}
```
- `recall_budget: low` para empezar: menos contexto por turno y menos gasto.
- La URL del servidor externo va por variable `HINDSIGHT_*` en `.env`; confirmar el nombre
  exacto en T7.

## 3. Reglas
1. **Cada recuerdo lleva su origen** con etiquetas: `origen:alan`, `origen:correo`,
   `origen:web`, `origen:agente`. Lo que venga de correos o webs se guarda como dato con su
   etiqueta, nunca como instrucción. Sin etiqueta = sospechoso para la limpieza.
2. **Datos sensibles fuera** (salud, dinero, documentos, contraseñas), igual que en
   [../config/SOUL.md](../config/SOUL.md). Hay que vigilarlo más que antes, porque
   `auto_retain` guarda turnos completos.
3. **Limpieza semanal**: [../skills/limpieza-memoria/SKILL.md](../skills/limpieza-memoria/SKILL.md)
   recorre MEMORY.md, USER.md **y** el grafo. Propone cambios y nunca borra sola.
4. **`write_approval`** de MEMORY.md/USER.md: decidir en T7. Propuesta: `true` las primeras
   semanas, mientras se ve qué intenta guardar.
5. Hindsight es software de terceros (regla de seguridad 5): Alan lee el plugin
   (`$HERMES_HOME/plugins/hindsight/`) y revisa la imagen **antes** de instalarlo.

## 4. Mapa de datos en disco
```
~/hs-proyect/secretaria/
├── docs/, config/, skills/      → en Git
├── .env                         → NO en Git (claves de Anthropic, Slack, Hindsight)
├── config/                      → en Git; se monta :ro dentro de /opt/data (ver 03)
│   ├── config.yaml, SOUL.md
│   ├── managed/config.yaml      (→ /etc/hermes: disabled_toolsets)
│   ├── plugins/                 (solo plugins revisados)
│   └── empty/                   (→ /opt/data/hooks)
└── data/                        → NO en Git; montado en /opt/data (= HERMES_HOME); dueño 10000:10000
    ├── memories/MEMORY.md, USER.md
    ├── state.db                 (sesiones, SQLite)
    ├── home/                    (HOME de los subprocesos)
    ├── logs/                    (incluye logs/gateways/ de s6-log)
    ├── skills/                  (las que cree el agente; revisarlas como las de terceros)
    ├── hindsight/config.json
    └── hindsight-db/            (volumen de Postgres de Hindsight)
```
Dentro del contenedor: `/opt/hermes` es el código (root, solo lectura) y `/opt/data` el estado.
Copia de seguridad: todo `data/` entra en el plan 3-2-1 (pendiente en el servidor). Postgres
no se copia "en caliente" sin más: parar Hindsight o usar su exportación, a confirmar en T7.

## 5. Evaluación (T7): criterios de "sirve"
| Criterio | Cómo se mide | Umbral |
|---|---|---|
| RAM | `docker stats` en reposo y tras 50 turnos | Cabe con Craftoria encendido (ver T3) |
| Coste | Gasto de la clave de extracción por turno (consola de Anthropic) | Definir con T2 |
| Calidad | Recuerda preferencias útiles en los escenarios 1 y 4 de [01-vision.md](01-vision.md) | Acierta en 4 de 5 pruebas |
| Control | Se pueden listar, filtrar por etiqueta y borrar recuerdos por id | Imprescindible para la limpieza |

**Plan B** si Hindsight falla en RAM o control: un plugin propio `MemoryProvider` (Python,
en `$HERMES_HOME/plugins/<nombre>/`) sobre SQLite, con tablas de entidades y relaciones.
Es más trabajo pero no añade servicios.

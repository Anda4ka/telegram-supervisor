

<h1 align="center">Supervisor Telegram</h1>

<p align="center">
  <em>Plataforma de gestión de comunidades para Telegram impulsada por IA</em>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/status-alpha-orange" alt="Alpha">
  <img src="https://img.shields.io/badge/python-3.12-blue?logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/aiogram-3.x-blue?logo=telegram" alt="aiogram 3.x">
  <img src="https://img.shields.io/badge/PydanticAI-agents-purple" alt="PydanticAI">
  <img src="https://img.shields.io/badge/PostgreSQL-17-blue?logo=postgresql&logoColor=white" alt="PostgreSQL 17">
  <img src="https://img.shields.io/badge/pgvector-semantic_search-green" alt="pgvector">
  <img src="https://img.shields.io/badge/tests-600+-brightgreen" alt="Tests">
</p>

---

> **Alpha** — en desarrollo activo, las funciones principales funcionan en producción, pero las API y la arquitectura pueden cambiar.

Un sistema multiagente que gestiona comunidades de Telegram y automatiza pipelines de contenido. Una plataforma de propósito general que combina **moderación mecánica**, **generación de contenido impulsada por IA** y una **interfaz de administración conversacional**.

El sistema ejecuta **tres identidades separadas de Telegram** que trabajan en conjunto: un bot moderador que aplica reglas, un asistente potenciado por LLM y un userbot de Telethon para funciones de la Client API no disponibles para bots estándar.

## Novedades

Mejoras recientes de confiabilidad y calidad incluidas en esta actualización:

- **Condición de carrera en la escalación corregida** — la resolución por administradores y el manejo de tiempos de espera ahora utilizan actualizaciones atómicas protegidas, por lo que solo una ruta puede finalizar una escalación
- **Flujo de revisión/publicación reforzado** — flujo de aprobación/rechazo/publicación más seguro con mejor reserva de espacios, manejo de fallos de publicación y comportamiento de rechazo para programaciones
- **Alternancia de fuentes corregida** — las acciones de activación/desactivación de fuentes del asistente ahora apuntan a IDs de fuente en lugar de prefijos de URL
- **Sanitización de prompts de moderación mejorada** — los mensajes reportados y el contexto reciente se sanitizan antes de ingresar a los prompts del LLM
- **Agregado control de velocidad para /report y /spam** — los reportes duplicados se deduplican y el abuso repetido de reportes de spam tiene limitación de tasa
- **Limpieza de verificación de tipos y seguridad de callbacks** — se corrigieron varios bordes de tipado Optional/callback/Telethon
- **Configuración de CI y local más estricta** — flujo `uv sync` fijado para Python 3.12, verificación básica de Alembic en CI y comportamiento de limpieza más seguro
- **Las pruebas de integración funcionan correctamente sin Docker** — las pruebas de PostgreSQL con backend Docker ahora se omiten limpiamente cuando no hay un demonio Docker disponible, en lugar de fallar durante la configuración

## Arquitectura del Sistema

```mermaid
graph TB
    subgraph Telegram["Telegram"]
        Users["👥 Community Members"]
        Admins["👮 Admins"]
        Channel["📢 Channel"]
        ReviewGroup["📝 Review Group"]
    end

    subgraph System["Supervisor Platform"]
        ModBot["🤖 Moderator Bot<br/><i>Mechanical commands</i><br/>/mute /ban /black /report"]
        Assistant["🧠 Assistant Bot<br/><i>Claude Sonnet 4.6</i><br/>30+ tools, conversational"]
        Userbot["👤 Telethon Userbot<br/><i>Client API access</i><br/>history, search, schedule"]
    end

    subgraph AI["AI Layer"]
        ModAgent["⚖️ Moderation Agent<br/><i>Gemini Flash Lite</i>"]
        Pipeline["📰 Content Pipeline<br/><i>Burr state machine</i>"]
        ReviewAgent["✏️ Review Agent<br/><i>Multi-turn editor</i>"]
    end

    subgraph Data["Data Layer"]
        PG[("PostgreSQL 17<br/>+ pgvector")]
        Sources["RSS / Brave / Perplexity"]
    end

    Users -->|messages| ModBot
    Users -->|/report /spam| ModBot
    Admins -->|natural language| Assistant
    ModBot -->|forwards reports| ModAgent
    ModAgent -->|escalates uncertain cases| Admins
    Assistant -->|manages| Pipeline
    Pipeline -->|fetches| Sources
    Pipeline -->|generates posts| ReviewGroup
    ReviewAgent -->|edits via conversation| ReviewGroup
    Admins -->|approve/reject| ReviewGroup
    Pipeline -->|publishes| Channel
    Userbot -->|schedules messages| Channel
    Assistant -->|delegates| Userbot
    ModBot --> PG
    Assistant --> PG
    Pipeline --> PG
```

## Arquitectura de Agentes

La plataforma utiliza agentes **PydanticAI** con dependencias tipadas y salidas estructuradas, todos enrutados a través de **OpenRouter** para acceder a diferentes modelos en distintos niveles de costo y capacidad.

```mermaid
graph LR
    subgraph Agents
        A1["🧠 Assistant Agent<br/>Claude Sonnet 4.6<br/><i>$3/$15 per 1M tokens</i>"]
        A2["⚖️ Moderation Agent<br/>Gemini Flash Lite<br/><i>$0.25/$1.50</i>"]
        A3["📰 Screening Agent<br/>Gemini 2.0 Flash<br/><i>$0.10/$0.40</i>"]
        A4["✏️ Generation Agent<br/>Gemini Flash Lite<br/><i>$0.25/$1.50</i>"]
        A5["🔍 Review Agent<br/>Gemini Flash Lite<br/><i>conversational</i>"]
    end

    subgraph Tools["30+ Tools"]
        T1["Channel Management<br/>add/remove channels,<br/>sources, schedules"]
        T2["Moderation<br/>mute, ban, blacklist,<br/>risk profiles"]
        T3["Content Intelligence<br/>semantic dedup,<br/>topic search, Brave"]
        T4["Telethon<br/>chat history, search,<br/>member lists"]
        T5["Post Editing<br/>get/update post,<br/>image search/replace"]
    end

    A1 --> T1
    A1 --> T2
    A1 --> T3
    A1 --> T4
    A5 --> T5
```

### Agente de Moderación

El agente de moderación recibe reportes y banderas de spam, recopila contexto a través de 4 herramientas de recopilación de información y devuelve un `ModerationResult` tipado con una de 7 acciones posibles.

**Autocalibrable**: Antes de cada ejecución, las 5 correcciones de anulación más recientes por administradores se inyectan en el prompt del sistema — el agente aprende de donde los humanos discrepan con él.

```mermaid
flowchart LR
    Report["🚩 /report or /spam"] --> Gather["Gather Context"]
    Gather --> History["User mod history"]
    Gather --> Risk["Risk profile<br/><i>cross-chat stats</i>"]
    Gather --> Recent["Recent chat actions"]
    Gather --> Corrections["Admin corrections"]
    History & Risk & Recent & Corrections --> Decide["LLM Decision"]
    Decide --> Actions{Action}
    Actions -->|confident| Execute["mute / ban / delete<br/>warn / blacklist / ignore"]
    Actions -->|uncertain| Escalate["⏱️ Escalate to Admin<br/><i>inline buttons + timeout</i>"]
    Escalate -->|admin responds| Execute
    Escalate -->|timeout| Default["Default action fires"]
```

### Pipeline de Contenido

Una **máquina de estados Burr** orquesta el ciclo de vida completo del contenido — desde la obtención de fuentes hasta la publicación — con un paso de revisión humana en el ciclo (HITL) que detiene la ejecución hasta que un administrador aprueba.

```mermaid
flowchart TB
    subgraph Sources["Content Sources"]
        RSS["📡 RSS Feeds<br/><i>health-tracked,<br/>auto-disable on failure</i>"]
        Brave["🔍 Brave Search<br/><i>freshness-filtered</i>"]
        Sonar["🌐 Perplexity Sonar<br/><i>synthesized summaries</i>"]
    end

    Sources --> Fetch["fetch_sources"]
    Fetch --> Split["split_and_enrich_topics<br/><i>LLM splits multi-topic summaries</i>"]
    Split --> Dedup["Semantic Dedup<br/><i>pgvector cosine similarity</i><br/><i>threshold: 0.85</i>"]
    Dedup --> Screen["screen_content<br/><i>LLM relevance scoring 0–10</i><br/><i>batched JSON</i>"]
    Screen --> Feedback["Load Admin Feedback<br/><i>last 20 approve/reject<br/>summarized as preferences</i>"]
    Feedback --> Generate["generate_post<br/><i>LLM + image search</i><br/><i>900 char limit</i>"]
    Generate --> Review["send_for_review<br/><i>→ Review Group</i>"]
    Review --> HITL{"⏸️ HITL Halt"}
    HITL -->|"✅ Approve"| Publish["publish_post<br/><i>→ Channel</i>"]
    HITL -->|"✏️ Edit"| Agent["Review Agent<br/><i>multi-turn conversation</i>"]
    Agent --> HITL
    HITL -->|"❌ Reject"| Reject["handle_rejection<br/><i>feedback stored</i>"]
    HITL -->|"🔄 Regenerate"| Generate
    HITL -->|"📅 Schedule"| Schedule["Telethon scheduled message"]

    style HITL fill:#ffd700,stroke:#333,color:#000
```

**Bucle de retroalimentación**: El pipeline aprende de las decisiones de los administradores. Antes de generar cada publicación, resume las últimas 20 decisiones de aprobación/rechazo en viñetas de preferencia y las inyecta en el prompt de generación.

**Descubrimiento de fuentes**: Periódicamente, Perplexity Sonar descubre nuevas fuentes RSS para el tema de cada canal. Cada URL descubierta se valida obteniéndola realmente y pasa las verificaciones SSRF antes de ser almacenada.

### Bot Asistente

Una interfaz conversacional donde los administradores gestionan todo mediante lenguaje natural. El agente PydanticAI tiene acceso a **más de 30 herramientas** en 5 dominios y mantiene el historial de conversación por usuario con un recorte seguro que respeta los límites de las llamadas a herramientas.

```
Admin: "Run the pipeline for @my_channel"
{🔧 Channel status} ✓ — @my_channel: active
{🔧 Run pipeline} ✓

Pipeline started for @my_channel. 3 sources will be fetched,
screened, and sent to review.
```

```
Admin: "Ban user 123456 in all chats"
{🔧 User info} ✓ — User: @spammer, 47 messages across 3 chats
{🔧 Add to blacklist} ✓

User @spammer added to global blacklist.
Messages revoked in 3 chats.
```

## Características Principales

| Área | Qué hace |
|---|---|
| **Motor de Voz de Marca** | Analiza automáticamente las publicaciones del canal para extraer el estilo de escritura único. Múltiples presets de voz (degen, serio, meme). Todas las generaciones coinciden con tu tono automáticamente |
| **Traducción Multilingüe** | Traduce publicaciones a más de 13 idiomas mientras preserva la voz de tu marca: tono, jerga y patrones de emojis se mantienen consistentes |
| **Informes de Analítica** | Informes semanales/mensuales: participación, mejores publicaciones, costos de LLM, tasas de aprobación, recomendaciones accionables |
| **Moderación con IA** | Análisis de mensajes basado en LLM con decisiones autocalibrables, escalación a administradores con tiempo de espera, perfiles de riesgo entre chats |
| **Pipeline de Contenido** | Obtención → filtrado → generación → revisión → publicación automatizada con máquina de estados Burr y HITL |
| **Deduplicación Semántica** | Los embeddings de pgvector evitan temas duplicados en una ventana de tiempo configurable |
| **Revisión Conversacional** | Edición de publicaciones de varios turnos a través de lenguaje natural en un grupo de revisión de Telegram |
| **Bucle de Retroalimentación del Admin** | La generación aprende de decisiones pasadas de aprobación/rechazo |
| **Gestión de Fuentes** | Seguimiento de salud RSS, autodescubrimiento vía Perplexity Sonar, validación protegida contra SSRF |
| **Publicación Programada** | Client API de Telegram (Telethon) para mensajes programados nativos |
| **Calendario de Contenido** | `/calendar` — vista de 7 días de publicaciones programadas con recomendaciones de mejor horario |
| **Inteligencia Competitiva** | Monitorea canales de competidores, rastrea frecuencia de publicación y temas principales |
| **Predicción de Participación** | Puntuación basada en LLM antes de la publicación: 🟢/🟡/🔴 con estimaciones de vistas |
| **Notificaciones Inteligentes** | Alertas de publicaciones virales (2x+ vistas), alertas de costos de LLM, con cooldown anti-spam |
| **Verificaciones de Salud al Inicio** | Auto-valida DB, Bot API, OpenRouter, Telethon al iniciar con degradación elegante |
| **Asistente de Configuración** | El comando `/setup` guía a los nuevos administradores a través de la configuración del canal paso a paso |
| **Moderación Mecánica** | /mute, /ban, /blacklist, mensajes de bienvenida, detección de spam: sin sobrecarga de LLM |
| **Seguimiento de Costos** | Desglose de costos de LLM por operación con ahorros de caché, persistido en la BD |
| **Más de 600 Pruebas** | Unitarias, de integración, e2e con FakeTelegramServer y testcontainers |

### Motor de Voz de Marca

La mayoría de los bots de contenido generan texto genérico. Supervisor aprende **tu** estilo de escritura.

```
Admin: "Analyze the channel voice"
{🔧 Analyze channel voice} ✓ — 50 posts analyzed

Voice profile "default" saved:
  Tone: casual degen, like texting a friend
  Addressing: ты/пацаны
  Emoji: medium density
  Signature phrases: "лутаем халяву 🤙", "DYOR", "пока лавочку не прикрыли"
  Forbidden: bullet points, corporate tone, press-release style
```

Después del análisis, **todas las publicaciones generadas coinciden automáticamente con tu estilo** — no se necesita ajuste manual de prompts. Crea múltiples presets para diferentes estados de ánimo:

```
Admin: "Analyze voice as 'serious' preset"
Admin: "Analyze voice as 'meme' preset"
```

## Por Qué Supervisor es Diferente

| Característica | Combot | Shieldy | Rose Bot | Bot IA Genérico | **Supervisor** |
|---|:---:|:---:|:---:|:---:|:---:|
| Moderación de spam | ✅ | ✅ | ✅ | ❌ | ✅ IA + reglas |
| Generación de contenido | ❌ | ❌ | ❌ | ✅ genérico | ✅ **tu voz** |
| Aprendizaje de Voz de Marca | ❌ | ❌ | ❌ | ❌ | ✅ |
| Multilingüe + tono | ❌ | ❌ | ❌ | ❌ | ✅ |
| Flujo de revisión HITL | ❌ | ❌ | ❌ | ❌ | ✅ |
| Deduplicación semántica | ❌ | ❌ | ❌ | ❌ | ✅ pgvector |
| Informes de analítica | ❌ | ❌ | ❌ | ❌ | ✅ |
| IA autocalibrable | ❌ | ❌ | ❌ | ❌ | ✅ aprende de correcciones |
| Bucle de retroalimentación del admin | ❌ | ❌ | ❌ | ❌ | ✅ |
| Admin conversacional | ❌ | ❌ | ❌ | parcial | ✅ 30+ herramientas |
| Seguimiento de costos | ❌ | ❌ | ❌ | ❌ | ✅ por operación |
| Código abierto | ❌ | ✅ | ❌ | varía | ✅ MIT |

## Stack Tecnológico

| Capa | Tecnologías |
|---|---|
| **Framework de Bots** | aiogram 3.x, Telethon (Client API) |
| **IA/Agentes** | PydanticAI, OpenRouter (Claude Sonnet, Gemini Flash, Perplexity Sonar) |
| **Máquina de Estados** | Burr (flujo de trabajo HITL con puntos de control) |
| **Base de Datos** | PostgreSQL 17 + pgvector, SQLAlchemy 2.x async, Alembic |
| **Búsqueda** | Brave Search API (web + imágenes), Perplexity Sonar (síntesis) |
| **Arquitectura** | Modular basada en características (moderación/canal/asistente), inyección de dependencias tipo service locator |
| **Calidad** | ruff, ty (comprobador de tipos Astral), pytest, pre-commit, structlog |
| **Infraestructura** | Docker multi-etapa, gestor de paquetes uv |

## Estructura del Proyecto

> Consulte [`docs/architecture.md`](docs/architecture.md) para el mapa completo de módulos, jerarquía de configuración, flujo de datos y decisiones de diseño.

```
app/
├── core/                   # Config, logging, DI container, enums, healthcheck
├── moderation/             # AI moderation: agent, escalation, blacklist, report
├── agent/
│   └── channel/            # Content pipeline
│       ├── orchestrator.py # Per-channel scheduling + graceful shutdown
│       ├── workflow.py     # Burr state machine (10 actions)
│       ├── generator.py    # LLM screening + post generation
│       ├── brand_voice.py  # Brand Voice Engine (cached style profiles)
│       ├── reports.py      # Analytics + competitor intelligence reports
│       ├── notifications.py# Smart alerts (viral posts, cost spikes)
│       ├── translate.py    # Multi-language translation with voice
│       ├── review/         # Review submodule (agent, presentation, service)
│       ├── semantic_dedup.py
│       ├── sources.py      # RSS fetching + health tracking
│       └── http.py         # SSRF-protected HTTP client
├── assistant/              # Conversational admin bot
│   ├── agent.py            # PydanticAI agent
│   ├── commands.py         # /stats /sources /settings /calendar /setup /healthcheck
│   ├── bot.py              # Conversation management
│   └── tools/              # 35+ tools across 7 modules
├── infrastructure/         # DB models, BaseRepository, Telethon client
└── presentation/           # Telegram handlers, middlewares
```

## Inicio Rápido

### Prerrequisitos

- **Python 3.12** y [uv](https://docs.astral.sh/uv/) (para desarrollo local)
- **PostgreSQL 17** con la extensión [pgvector](https://github.com/pgvector/pgvector)
- **Token de Bot de Telegram** desde [@BotFather](https://t.me/BotFather)
- **Clave API de OpenRouter** desde [openrouter.ai](https://openrouter.ai) (para funciones de IA)

### Instalación con un solo comando (Docker)

```bash
curl -fsSL https://raw.githubusercontent.com/Anda4ka/telegram-supervisor/main/install.sh | bash
```

El script verifica Docker, clona el repositorio, lo guía a través de 3 preguntas (token del bot, ID de admin, clave OpenRouter), genera `.env` y inicia todo con `docker compose up -d`.

### Configuración Manual con Docker

```bash
git clone https://github.com/Anda4ka/telegram-supervisor.git
cd telegram-supervisor
cp .env.example .env   # complete tokens, credenciales de BD, claves API

# Todo en uno: bot + PostgreSQL + pgvector
docker compose -f docker-compose.full.yaml up -d

# O modo de desarrollo (compila desde el código fuente):
docker compose up -d
```

Las migraciones se ejecutan automáticamente al iniciar mediante `scripts/entrypoint.sh`. Las funciones de IA se desactivan elegantemente si no se establece `OPENROUTER_API_KEY`.

### Desarrollo Local

```bash
git clone https://github.com/Anda4ka/telegram-supervisor.git
cd telegram-supervisor
cp .env.example .env   # complete tokens, configure DB_HOST=localhost

# Inicia PostgreSQL (omite si ya tienes el tuyo)
docker compose up -d db

# Instala dependencias + ejecuta
uv sync --frozen --dev --python 3.12
uv run alembic upgrade head
uv run -m app.presentation.telegram
```

### Scripts de Utilidad

```bash
uv run python auth_telethon.py        # Autenticación de sesión de Telethon por primera vez
uv run python list_channels.py        # Lista todos los canales/grupos accesibles
uv run python dump_channel_posts.py   # Volcado de publicaciones del canal para análisis de estilo
```

### Pruebas y Validación

```bash
# Verificación completa del repositorio
uv run pytest -q
uv run ruff check app tests
uv run ty check

# Opcional: verifica migraciones de BD localmente
uv run alembic upgrade head
```

Notas:

- Las pruebas de integración que requieren **PostgreSQL vía testcontainers** necesitan un demonio Docker funcional
- Si Docker no está disponible, esas pruebas se **omiten limpiamente** en lugar de fallar al configurar
- Para desarrollo local, la instalación de dependencias recomendada es:

```bash
uv sync --frozen --dev --python 3.12
```

### Comandos Make Disponibles

```bash
make help          # Muestra todos los comandos
make setup-dev     # Instala dependencias + ganchos pre-commit
make test          # Ejecuta todas las pruebas
make lint          # Lint con ruff
make db-upgrade    # Aplica migraciones
make run-bot       # Inicia el bot
```

## Seguridad

- **Protección contra SSRF** — validación asíncrona de DNS en todas las URLs devueltas por el LLM antes de obtenerlas (14 pruebas dedicadas)
- **Defensa contra inyección de prompts** — contenido externo aislado en etiquetas de límite XML, marcadores de límite escapados en el saneador
- **Middleware de lista negra global** — con caché TTL, auto-banea en todos los chats gestionados
- **Tiempos de espera de escalación** — las decisiones de IA inciertas se resuelven automáticamente, nunca quedan pendientes

## Licencia

MIT

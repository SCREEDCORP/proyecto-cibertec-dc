# Machu Picchu Analytics

Pipeline automatizado de ingesta, transformación y visualización de datos del flujo turístico al Santuario Histórico de Machu Picchu.

Proyecto académico desarrollado para el curso **Lenguaje de Ciencia de Datos II (4364)** — CIBERTEC, Cuarto ciclo.

---

## Descripción

Solución analítica end-to-end que integra cuatro fuentes heterogéneas de datos (API REST, web scraping, generación a partir de fuentes públicas y archivos CSV), aplica un pipeline robusto de limpieza y validación con Pydantic, y expone los resultados en una Data App interactiva construida con Streamlit. El objetivo es apoyar la toma de decisiones comerciales en el contexto de venta de tickets a Machu Picchu, considerando volumen de visitantes, sensibilidad cambiaria y mercados emisores.

## Arquitectura

```
┌──────────────────────────────────────────────────────────────┐
│  INGESTA (src/ingestion/)                                    │
│  ├─ Frankfurter API ─────────► exchange_rates.parquet        │
│  ├─ tuboleto.cultura.pe ─────► tarifas_oficiales.parquet     │
│  ├─ MINCUL/MINCETUR ─────────► visitantes_mapi.parquet       │
│  └─ INEI (CSV) ──────────────► turismo_receptivo.parquet     │
└──────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌──────────────────────────────────────────────────────────────┐
│  TRANSFORMACIÓN (src/transformation/)                        │
│  ├─ Schemas Pydantic (validación fila a fila)                │
│  ├─ Limpieza (normalización, deduplicación, imputación)      │
│  ├─ Reglas de negocio (aforo, jerarquía de tarifas)          │
│  └─ Consolidación → mapi_consolidado.parquet                 │
└──────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌──────────────────────────────────────────────────────────────┐
│  DATA APP (app/)                                             │
│  ├─ Visión general (KPIs + serie histórica)                  │
│  ├─ Tarifas y monedas (conversor multimoneda)                │
│  ├─ Análisis temporal (estacionalidad, CAGR)                 │
│  └─ Mercados emisores (treemap, drill-down por país)         │
└──────────────────────────────────────────────────────────────┘
                              │
                              ▼
              Streamlit Community Cloud (público)
```

## Estructura de carpetas

```
mapi-analytics/
├── app/                       # Data App (Streamlit)
│   ├── streamlit_app.py       # Entry point — Visión general
│   ├── data_loader.py         # Capa de datos con caché
│   ├── components/ui.py       # Componentes reutilizables
│   └── pages/                 # Páginas adicionales
├── src/
│   ├── ingestion/             # Scripts de ingesta por fuente
│   ├── transformation/        # Pipeline de limpieza y validación
│   └── utils/logger.py        # Logger central
├── data/
│   ├── raw/                   # Datos crudos descargados
│   ├── interim/               # Datos intermedios
│   └── processed/             # Dataset analítico final
├── docs/                      # Informe y presentación
├── tests/                     # Pruebas unitarias
├── notebooks/                 # Exploración
├── requirements.txt           # Dependencias
├── .streamlit/config.toml     # Tema visual de la app
└── README.md
```

## Requisitos

- Python 3.11 o superior
- pip o conda

## Instalación

```bash
git clone <url-del-repo>
cd mapi-analytics
python -m venv .venv
source .venv/bin/activate          # Linux / macOS
.venv\Scripts\activate             # Windows
pip install -r requirements.txt
```

## Uso

### 1) Ejecutar el pipeline de ingesta

Descarga los datos desde las cuatro fuentes y los guarda en `data/raw/`.

```bash
python -m src.ingestion.run_all
```

Cada fuente tiene fallback documentado: si la API o el sitio están caídos, el script registra el error en `logs/pipeline.log` y continúa con un dataset semilla calibrado contra cifras públicas (BCRP, RM del MINCUL).

### 2) Ejecutar el pipeline de transformación

Limpia, valida con Pydantic y consolida los datos en `data/processed/`.

```bash
python -m src.transformation.pipeline
```

El output principal es `data/processed/mapi_consolidado.parquet`, que es el insumo de la Data App.

### 3) Levantar la Data App

```bash
streamlit run app/streamlit_app.py
```

La app abre en `http://localhost:8501`. Streamlit detecta automáticamente las páginas adicionales en `app/pages/`.

### Pipeline completo (un solo comando)

```bash
python -m src.ingestion.run_all && \
python -m src.transformation.pipeline && \
streamlit run app/streamlit_app.py
```

## Despliegue en Streamlit Community Cloud

1. Hacer push del repositorio a GitHub.
2. Iniciar sesión en [share.streamlit.io](https://share.streamlit.io) con la cuenta de GitHub.
3. Pulsar **New app** y seleccionar el repositorio.
4. Configurar:
   - Branch: `main`
   - Main file path: `app/streamlit_app.py`
   - Python version: 3.11
5. Pulsar **Deploy**.

La app queda disponible en una URL pública del tipo `https://mapi-analytics.streamlit.app`.

> **Nota:** los archivos en `data/processed/` deben estar versionados en el repositorio para que la app despliegue con datos. En producción se sustituirían por una conexión a un bucket S3 o una base de datos gestionada.

## Fuentes de datos

| Fuente | Tipo | Endpoint / referencia |
|---|---|---|
| Frankfurter API | API REST pública | `https://api.frankfurter.app` |
| tuboleto.cultura.pe | Web scraping | Portal oficial MINCUL |
| MINCUL / MINCETUR | Modelado calibrado | Reportes públicos de visitas anuales |
| INEI Turismo | Archivo CSV | Series de turismo receptivo |
| BCRP | Tabla histórica | TC promedio anual USD/PEN |

## Buenas prácticas aplicadas

- **Separación de capas:** ingesta, transformación y presentación en módulos independientes y testeables.
- **Logging estructurado** con `loguru`: logs por consola y archivo rotado en `logs/pipeline.log`.
- **Manejo robusto de errores:** cada fuente tiene fallback documentado.
- **Validación de schema** con Pydantic, fila por fila, separando datos válidos de inválidos.
- **Almacenamiento optimizado** en Parquet con compresión Snappy (reduce tamaño 4–10× vs CSV).
- **Caché de datos** en Streamlit (`@st.cache_data`, TTL 1h) para evitar I/O en cada interacción.
- **Type hints** en todas las funciones públicas.
- **Docstrings** descriptivas en cada módulo y función.
- **Reproducibilidad:** datos sintéticos con `seed` fijo; pipeline determinístico.

## Limitaciones conocidas

- Los datos de visitantes son modelados a partir de cifras agregadas públicas (no granulares por día).
- El conversor de moneda usa el promedio de los últimos 7 días del TC; un sistema productivo debería refrescar en tiempo real.
- El proyecto no incluye modelos predictivos: el alcance es analítico y de visualización, según lo establecido en la especificación del curso.

## Autor

**Jesús Hernández Figueroa** — Coordinador del proyecto
Curso: Lenguaje de Ciencia de Datos II (4364)
Docente: Carlos Alberto Acosta Cortez
CIBERTEC · 2026-1

## Licencia

Proyecto académico. Uso permitido con atribución.

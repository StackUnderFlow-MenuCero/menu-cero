# Menú Cero

**Menú Cero** es una herramienta local para negocios de comida con menú fijo (como cocinas económicas) que reduce la merma de ingredientes perecederos proponiendo cada día un **menú del día** con lo más próximo a caducar. A partir de tres archivos CSV (inventario, recetas existentes y demanda diaria), resuelve una variante multidimensional de la mochila 0/1 de forma aproximada con una estrategia voraz, sin quitarle inventario al menú fijo ni requerir servidor o conexión a internet.

Desarrollado por el equipo **StackUnderFlow** para el *Seminario de Integración de Desarrollo* (CUCEI).

- **Página del proyecto:** https://stackunderflow-menucero.github.io/menu-cero/ (problema, algoritmos, metodología, resultados y evidencias; se regenera con `uv run python scripts/pagina.py`).
- **Simulador web:** https://stackunderflow-menucero.github.io/menu-cero/simulador.html (arma un restaurante con su cocina, platillos e inventario y simúlalo día por día en el navegador; catálogo en `data/catalogo.json`).

---

## Requisitos

- **Python ≥ 3.12** (el proyecto fija `3.13` en `.python-version`).
- **[`uv`](https://docs.astral.sh/uv/)** (recomendado) o `pip` + `venv`.

---

## Instalación

### Opción recomendada: con `uv`

1. Instala `uv` si aún no lo tienes:

   **Linux y macOS:**
   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

   **Windows (PowerShell):**
   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

2. Clona el repositorio e instala las dependencias exactas del lockfile:

   ```bash
   git clone https://github.com/StackUnderFlow-MenuCero/menu-cero.git
   cd menu-cero
   uv sync --locked
   ```

### Alternativa: con `pip` + `venv`

1. Clona el repositorio y crea un entorno virtual con Python ≥ 3.12:

   **Linux y macOS:**
   ```bash
   git clone https://github.com/StackUnderFlow-MenuCero/menu-cero.git
   cd menu-cero
   python3 -m venv .venv
   source .venv/bin/activate
   ```

   **Windows (PowerShell):**
   ```powershell
   git clone https://github.com/StackUnderFlow-MenuCero/menu-cero.git
   cd menu-cero
   py -3.13 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. Instala el paquete (y las herramientas de desarrollo si vas a correr pruebas o lint):

   ```bash
   pip install -e .
   pip install pytest pytest-cov ruff
   ```

---

## Uso, pruebas y lint

Con `uv` todo corre en un solo comando:

```bash
uv run menucero              # abre la aplicación de Streamlit en el navegador
uv run pytest                # ejecuta la suite de pruebas
uv run ruff check            # revisa reglas de lint
uv run ruff format --check   # verifica el formato del código
```

> Si instalaste con `pip` + `venv`, activa el entorno virtual y ejecuta los mismos comandos sin el prefijo `uv run` (`menucero`, `pytest`, `ruff check`).  
> Puedes pasar opciones adicionales de Streamlit directamente al comando, por ejemplo: `uv run menucero --server.port 8502`.

Otros comandos útiles del proyecto:

```bash
uv run python scripts/simular.py   # corre las simulaciones A vs B y regenera resultados/
uv run python scripts/calidad.py   # compara el voraz contra fuerza bruta en instancias pequeñas
uv run python scripts/pagina.py    # regenera la página pública estática
```

---

## Formato de los datos (CSV)

La herramienta recibe tres archivos CSV en **UTF-8** (con o sin BOM), separados por coma, con punto decimal, cantidades en **kilogramos (`kg`)**, costos en **MXN/kg** y fechas en formato **`AAAA-MM-DD`**. La fecha de referencia («hoy») no se guarda en los CSV: se pasa como parámetro para que los resultados sean reproducibles.

| Archivo | Qué representa cada fila | Columnas obligatorias |
|---|---|---|
| `inventario.csv` | Un ingrediente en existencia | `ingrediente_id`, `nombre`, `cantidad_kg`, `fecha_caducidad`, `costo_kg` *(opcionales: `kcal_kg`, `proteina_g_kg`)* |
| `recetas.csv` | Un ingrediente de una receta (formato largo) | `receta_id`, `platillo`, `tipo` (`fijo` o `secundaria`), `ingrediente_id`, `kg_por_porcion` |
| `demanda.csv` | La demanda diaria estimada de una receta | `receta_id`, `demanda_fija`, `demanda_menu_dia` |

Relaciones clave: `recetas.ingrediente_id → inventario.ingrediente_id` y `demanda.receta_id → recetas.receta_id`.  
Consulta el contrato completo, conversiones de piezas a kg y reglas de validación en **[`docs/datos.md`](docs/datos.md)**.

---

## Estructura del repositorio

```text
menu-cero/
├── src/menucero/       # Código fuente: modelos, prioridad, carga, voraz, fuerza bruta,
│                       # métricas, simulación, generador, app (Streamlit) y cli
├── data/               # Datos de ejemplo (ejemplo/), demostración (demo/),
│                       # escenarios de simulación (escenarios/) y catalogo.json
├── docs/               # Contrato de datos (datos.md), diseño formal (diseno.md),
│                       # evaluación (evaluacion.md) y checkpoint1.md
├── scripts/            # Scripts reproducibles: simulación, calidad, demo y página web
├── resultados/         # Tablas CSV y gráficas generadas por los experimentos
├── pagina/             # Plantillas, estilos y simulador web de GitHub Pages
├── prototipo/          # Prototipo v0 del algoritmo voraz (Checkpoint 1)
├── tests/              # Pruebas unitarias y casos de datos inválidos
├── pyproject.toml      # Configuración del paquete, dependencias, ruff y pytest
└── CONTRIBUTING.md     # Flujo de trabajo con ramas, commits y Pull Requests
```

---

## Contribución

Consulta [`CONTRIBUTING.md`](CONTRIBUTING.md) para el flujo de ramas, formato de commits y verificaciones obligatorias antes de abrir un Pull Request.

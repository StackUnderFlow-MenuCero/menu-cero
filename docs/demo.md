# Guion de demostración — Menú Cero

Guion paso a paso para presentar **Menú Cero** en vivo de forma local (sin internet), usando el dataset de demostración (`data/demo`, **40 ingredientes**, **8 por vencer en menos de 48 horas**, fecha de referencia `2026-11-25`) y comparando el **Escenario A** (solo menú fijo) frente al **Escenario B** (menú fijo + menú del día generado).

## Preparación antes de empezar

1. Abrir terminal en la raíz del repositorio (`menu-cero`).
2. Verificar la suite de pruebas si hace falta: `uv run pytest -q`.
3. Iniciar la interfaz local: `uv run menucero`.
4. Tener listos los CSV de `data/demo/` (`inventario.csv`, `recetas.csv`, `demanda.csv`) y la fecha de referencia `2026-11-25`.

---

## Guion de demostración en vivo

### 1. Abrir la app y cargar `data/demo` con su fecha de referencia
* **Qué hacer:** configurar la **Fecha de referencia** en `2026-11-25`, cargar `inventario.csv`, `recetas.csv` y `demanda.csv` de `data/demo/`, y mostrar la pestaña **Inventario y propuestas**.
* **Qué decir:** *"Menú Cero corre de manera local a partir de tres archivos CSV —inventario, recetas y demanda— sin depender de internet ni de sistemas comerciales."*
* **Captura de respaldo:** `01_inventario.png`.

### 2. Mostrar el inventario priorizado (8 de 40 ingredientes en < 48 horas)
* **Qué hacer:** señalar el encabezado `40 ingredientes · 8 vencen en menos de 48 h` y las filas resaltadas con `Días` `0` y `1` (`Filete de tilapia`, `Aguacate Hass`, `Nopales`, `Carne molida de res`, `Pierna y muslo de pollo`, `Crema ácida`, `Champiñones`, `Chile poblano`).
* **Qué decir:** *"El desperdicio en puestos y cocinas con menú fijo suele concentrarse en ingredientes de platillos poco solicitados que se quedan hasta caducar. Aquí vemos los 40 ingredientes ordenados por urgencia, con 8 por vencer en menos de 48 horas."*
* **Captura de respaldo:** `01_inventario.png`.

### 3. Generar el menú del día y revisar el tiempo de generación y variantes
* **Qué hacer:** pulsar **«Generar menú del día»** y revisar la tabla comparativa (`base`, `sin_principal`, `secundarias`), señalando que la generación toma apenas unos milisegundos (meta de referencia ~120 ms) y observando los resultados de la variante `base` (**43 porciones**, **9 platillos**, **3.17 kg** rescatados, **58.6%** de aprovechamiento y **$231.35** recuperados).
* **Qué decir:** *"Con un clic, el algoritmo genera propuestas respetando el inventario disponible, la demanda máxima del menú del día y las recetas existentes, en cuestión de milisegundos."*
* **Captura de respaldo:** `02_propuestas.png`.

### 4. Abrir la propuesta `base`: orden de uso y kg rescatados
* **Qué hacer:** entrar a la pestaña `Propuesta: base` para mostrar las métricas resumidas, la tabla de **Platillos propuestos** y la tabla de **Orden de uso de ingredientes** (comenzando por `Filete de tilapia` `ING13` con `1.08 kg`, `Aguacate Hass` `ING16` con `0.42 kg` y `Nopales` `ING21` con `0.40 kg`, todos a `0` días), además del botón **«Descargar orden de uso (base.csv)»**.
* **Qué decir:** *"Además de proponer qué porciones ofrecer hoy, la app ordena los ingredientes del más urgente al menos urgente, indica cuántos kilogramos usar y en qué platillos entran, y permite descargar ese orden de uso en CSV."*
* **Capturas de respaldo:** `03_detalle_propuesta.png` y `04_orden_uso.png`.

### 5. Pestaña «Simulación A vs. B» a 7 días
* **Qué hacer:** cambiar a la pestaña **Simulación A vs. B**, dejar **7 días**, `Semilla` `42` y `Demanda con variación` desactivada, pulsar **«Correr simulación A vs. B»** y revisar:
  * **Métricas principales:** merma en Escenario A de **28.00 kg** (**$2,632.40**) frente a **22.92 kg** (**$2,352.33**) en Escenario B, con **18.2%** de **Desperdicio evitado** y **$280.07** de **Costo ahorrado**, y tiempo promedio de generación de **0.24 ms** por día (total 7 días: **1.66 ms**, carga de CSV: **0.00 ms**).
  * **Porciones fijas no atendidas:** `1084` en A y `1106` en B (`+22`), un punto a observar y comentar con transparencia al analizar cómo interactúan las jornadas y el consumo del menú del día.
  * **8 ingredientes por vencer en menos de 48 h** y **Detalle día por día**: mostrar qué ocurre con cada ingrediente urgente (rescates en `Filete de tilapia` `1.08 kg`, `Crema ácida` `0.75 kg`, `Champiñones` `0.54 kg`, `Chile poblano` `0.45 kg` y `Aguacate Hass` `0.42 kg`) y la evolución diaria.
* **Qué decir:** *"En una simulación de 7 días sin reposición, el Escenario B reduce la merma frente al menú fijo y recupera valor económico; además podemos inspeccionar exactamente qué pasó con cada uno de los 8 ingredientes por vencer y día por día."*
* **Capturas de respaldo:** `05_simulacion_resumen.png`, `06_simulacion_detalle.png` y `07_detalle_dias.png`.

### 6. Frase de cierre
* **Qué decir:** *"Con solo el menú fijo se perdían **28.00 kg** (**$2,632.40**); con Menú Cero, la merma baja a **22.92 kg**, evitando un **18.2%** del desperdicio y ahorrando **$280.07**."*

---

## Plan B si algo falla durante la presentación

* **Si el navegador, Streamlit o la corrida en vivo falla:** abrir directamente las capturas guardadas en `docs/demo/` en orden (`01_inventario.png` a `07_detalle_dias.png`) y seguir los mismos puntos del guion.
* **Si hay algún problema al cargar los CSV:** verificar que se seleccionen los tres archivos de `data/demo/` (`inventario.csv`, `recetas.csv`, `demanda.csv`) y que la fecha de referencia sea `2026-11-25`.
* **Si se necesita respaldo desde terminal:** ejecutar `uv run pytest -q` para comprobar que las pruebas automatizadas del proyecto pasan.
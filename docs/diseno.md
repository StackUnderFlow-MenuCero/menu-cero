# Diseño del algoritmo de Menú Cero

Este documento formaliza el problema de optimización que resuelve Menú Cero, define el modelo matemático y sus restricciones, y presenta el algoritmo voraz con ajuste que se implementa en `src/menucero/voraz.py` (#20 y #23) y se contrasta contra fuerza bruta en `src/menucero/fuerza_bruta.py` (#24). El contrato de los datos de entrada está en [`docs/datos.md`](datos.md).

---

## 1. Problema

En un restaurante o cocina económica con menú fijo, el desperdicio se concentra en ingredientes perecederos usados en platillos de baja rotación cuya existencia supera lo que el menú fijo consumirá antes de la fecha de caducidad. A partir de una fecha de referencia explícita (`hoy`), del inventario disponible (cantidades, caducidades y costos), del recetario existente (platillos fijos y recetas secundarias) y de la demanda diaria estimada, el algoritmo debe decidir **qué platillos proponer como menú del día y cuántas porciones adicionales preparar de cada uno**, priorizando los ingredientes más próximos a caducar sin exceder el inventario disponible ni la demanda esperada y usando exclusivamente recetas que el negocio ya sabe preparar.

---

## 2. Notación

### Conjuntos y tamaños

| Símbolo | Significado |
|---|---|
| $I$ | Conjunto de ingredientes vigentes ($d_i \ge 0$), con $n = \lvert I \rvert$. Los ingredientes ya caducados ($d_i < 0$) se excluyen antes de optimizar y se reportan como merma ya perdida. |
| $J$ | Conjunto de recetas existentes (`fijo` y `secundaria`), con $m = \lvert J \rvert$. |
| $J_{\text{fijo}}, J_{\text{sec}}$ | Partición de $J$ en recetas del menú fijo y recetas secundarias. |
| $E$ | Número total de pares ingrediente–receta ($E = \sum_{j \in J} \lvert \text{ingredientes}(j) \rvert$). |
| $k$ | Número máximo de ingredientes en una receta ($k = \max_{j \in J} \lvert \text{ingredientes}(j) \rvert$). |

### Parámetros (calculados respecto a `hoy`)

| Símbolo | Unidad | Definición |
|---|---|---|
| $s_i$ | kg | Cantidad en inventario del ingrediente $i \in I$ (`cantidad_kg`). |
| $c_i$ | MXN/kg | Costo unitario del ingrediente $i$ (`costo_kg`). |
| $d_i$ | días | Días para caducar: $\text{fecha\_caducidad}_i - \text{hoy}$ ($0$ si vence hoy). |
| $p_i$ | — | Prioridad por urgencia: $p_i = \dfrac{1}{d_i + 1} \in (0, 1]$ (hoy $= 1$, mañana $= 0.5$, en 7 días $= 0.125$). |
| $q_{ij}$ | kg/porción | Kilogramos del ingrediente $i$ requeridos por una porción de la receta $j$ ($0$ si $j$ no usa $i$). |
| $F_j$ | porciones/día | Demanda diaria estimada en el menú fijo (`demanda_fija`; $0$ para $j \in J_{\text{sec}}$). |
| $M_j$ | porciones/día | Demanda adicional máxima estimada si la receta $j$ se ofrece como menú del día (`demanda_menu_dia`). |

### Cantidades derivadas por ingrediente

Para cada ingrediente vigente $i \in I$:

1. **Reserva diaria del menú fijo ($r_i$, kg/día):** consumo esperado por los platillos de la carta fija cada día:
   $$r_i = \sum_{j \in J_{\text{fijo}}} F_j \cdot q_{ij}$$
2. **Inventario disponible hoy ($a_i$, kg):** existencia que puede destinarse hoy al menú del día sin quitarle ingredientes al menú fijo de hoy:
   $$a_i = \max(0,\; s_i - r_i)$$
   Para ingredientes faltantes en el inventario o ya caducados se toma $a_i = 0$, impidiendo preparar cualquier receta que los requiera.
3. **Kilogramos en riesgo ($R_i$, kg):** cantidad que el menú fijo no alcanzará a consumir durante los $d_i + 1$ días de vida útil restantes (incluyendo `hoy`):
   $$R_i = \max\bigl(0,\; s_i - r_i \cdot (d_i + 1)\bigr)$$
   El **valor económico en riesgo** es $R_i \cdot c_i$ (MXN).

---

## 3. Modelo formal

### Variables de decisión

$$x_j \in \{0, 1, \dots, M_j\} \qquad \forall\, j \in J$$

donde $x_j$ representa el número entero de porciones adicionales de la receta $j$ propuestas en el menú del día (equivalentemente, $y_j \in \{0, 1\}$ indica si la receta entra al menú del día y $x_j \le M_j \cdot y_j$).

### Restricciones

1. **Inventario disponible (sin afectar la reserva del menú fijo de hoy):**
   $$\sum_{j \in J} q_{ij} \cdot x_j \le a_i \qquad \forall\, i \in I$$
2. **Demanda estimada del menú del día:**
   $$0 \le x_j \le M_j, \quad x_j \in \mathbb{Z} \qquad \forall\, j \in J$$
3. **Solo recetas existentes:**
   $$j \in J = J_{\text{fijo}} \cup J_{\text{sec}}$$
   (no se inventan platillos ni se alteran las proporciones $q_{ij}$).

### Función objetivo

$$\text{maximizar} \quad V(x) = \sum_{i \in I} p_i \cdot \min\!\left(\sum_{j \in J} q_{ij} \cdot x_j,\; R_i\right)$$

- El término $\min(\text{usado}_i, R_i)$ asegura que solo suma valor el aprovechamiento de kilogramos realmente en riesgo: usar inventario sano por encima de $R_i$ no aporta ganancia en $V(x)$.
- Además, la regla de asignación acota las porciones a $\lceil \text{pendiente}_i / q_{ij} \rceil$ para evitar sobreconsumir stock sano que el menú fijo necesitará en días posteriores (evitando el sobreuso observado en estrategias que asignan hasta agotar $a_i$).

---

## 4. Relación con la mochila 0/1 y justificación de la estrategia voraz

Cada receta es un objeto que se incluye o no en el menú del día (decisión 0/1), con una cantidad de porciones acotada por su demanda $M_j$. Como existe una restricción de capacidad independiente por cada ingrediente disponible ($a_i$), el problema constituye una **variante multidimensional y acotada de la mochila 0/1**, un problema **NP-difícil** para el cual no se conoce ningún algoritmo exacto de tiempo polinomial.

Por ello se resuelve de **forma aproximada con una estrategia voraz**: es rápida y escala a cientos o miles de ingredientes en milisegundos, aunque no garantiza alcanzar el óptimo global en todas las instancias. La calidad de la aproximación (cociente $V_{\text{voraz}} / V_{\text{óptimo}}$) se mide empíricamente contra una búsqueda por fuerza bruta sobre los $2^m$ subconjuntos de recetas en instancias pequeñas ($m \le 20$).

---

## 5. Algoritmo voraz con ajuste

### Idea general

Para evitar repetir preprocesamientos en la generación de múltiples variantes y en la comparación con fuerza bruta, el algoritmo se divide en dos fases:

1. **`PREPARAR(ingredientes, recetas, hoy)`:** separa ingredientes caducados, calcula $d_i, p_i, r_i, a_i, R_i$, construye un **índice invertido** `usa[i]` con las recetas que contienen el ingrediente $i$, y ordena los ingredientes con $R_i > 0$ en la lista $L$ con desempate determinista por `(p_i desc, R_i * c_i desc, id asc)`.
2. **`LLENAR(estado, variante, excluidas, permitidas)`:** realiza hasta **dos pasadas**:
   - **Pasada 1 (`fijo`):** recorre $L$ del ingrediente más urgente al menos urgente; mientras quede `pendiente[i] > EPS`, evalúa las recetas fijas en `usa[i]` (permitidas y no excluidas) ordenadas por el criterio de la variante (con desempate por `receta.id` ascendente) y asigna el máximo de porciones permitido simultáneamente por demanda restante, inventario disponible y cantidad necesaria para cubrir `pendiente[i]`.
   - **Pasada 2 (`secundaria`):** si aún quedan ingredientes en riesgo sin cubrir tras la pasada principal, repite el proceso usando recetas `secundaria` (la variante `secundarias` ejecuta únicamente esta segunda pasada).

### Tolerancia numérica

En aritmética de punto flotante IEEE 754, cocientes exactos en base 10 como `1.16 / 0.04` producen `28.999999999999996`. Para evitar truncamientos erróneos se usa `EPS = 1e-9`:

- Tope de inventario: $\lfloor \text{resto}[h] / q_{hj} + \varepsilon \rfloor$
- Porciones necesarias: $\lceil \text{pendiente}[i] / q_{ij} - \varepsilon \rceil$
- Condición de pendiente cubierto: $\text{pendiente}[i] \le \varepsilon$

### Pseudocódigo

```text
GENERAR_PROPUESTAS(ingredientes, recetas, hoy, k = 5)
    estado ← PREPARAR(ingredientes, recetas, hoy)                   # O(n log n + E)
    propuestas ← []
    vistas ← ∅
    principal ← None
    para v en (base, sin_principal, economica, eficiencia, secundarias)[:k]:
        excluidas ← {principal} si (v == sin_principal y principal ≠ None) si no ∅
        porciones ← LLENAR(estado, v, excluidas, permitidas=None)
        si v == base y porciones ≠ ∅:
            principal ← argmax_j (porciones[j], j)
        si porciones ≠ ∅ y porciones no está en vistas:
            vistas.agregar(porciones)
            propuestas.agregar(MenuGenerado(v, porciones, VALOR_OBJETIVO(porciones, estado)))
    regresar propuestas ordenadas por valor V descendente (entre 3 y 5 si existen distintas)

PREPARAR(ingredientes, recetas, hoy)
    vigentes, _ ← separar_caducados(ingredientes, hoy)
    reserva ← reserva_diaria(recetas)                               # solo recetas fijo
    riesgo ← kg_en_riesgo(vigentes, recetas, hoy)
    disponible[i] ← max(0, s_i - reserva[i]) para i en vigentes     # 0 si falta o caducó
    p[i] ← 1 / (d_i + 1) para i en vigentes
    usa[i] ← lista de receta_id que contienen a i                   # índice invertido
    L ← [i en ordenar_por_prioridad(vigentes, hoy, riesgo) si riesgo[i] > EPS]
    regresar Estado(vigentes, recetas, p, disponible, riesgo, usa, L)

LLENAR(estado, variante, excluidas, permitidas)
    resto ← copia de estado.disponible
    pendiente ← copia de estado.riesgo
    porciones ← {}
    pasadas ← (secundaria,) si variante == secundarias si no (fijo, secundaria)
    para tipo en pasadas:
        para cada i en estado.orden:
            si pendiente[i] ≤ EPS: continuar
            candidatas ← [j en estado.usa[i] tal que
                          receta[j].tipo == tipo
                          y j no en excluidas
                          y (permitidas es None o j en permitidas)]
            ordenar candidatas por (-criterio(variante, j, estado), j)
            para cada j en candidatas:
                tope_demanda ← M_j - porciones.get(j, 0)
                tope_stock   ← min_{h en j} ⌊resto.get(h, 0) / q_hj + EPS⌋
                necesarias   ← ⌈pendiente[i] / q_ij - EPS⌉
                x ← min(tope_demanda, tope_stock, necesarias)
                si x ≥ 1:
                    porciones[j] ← porciones.get(j, 0) + x
                    para h en ingredientes de j:
                        resto[h] ← max(0, resto[h] - x · q_hj)
                        pendiente[h] ← max(0, pendiente[h] - x · q_hj)
                si pendiente[i] ≤ EPS:
                    salir del ciclo de candidatas
    regresar porciones
```

### Variantes (de 3 a 5 propuestas)

El orden de ingredientes $L$ es el mismo en todas las variantes; cada variante modifica el criterio de ordenamiento de recetas candidatas o el subconjunto permitido:

| Variante | Criterio de orden de recetas ($R_h > \varepsilon$) | Qué prioriza |
|---|---|---|
| `base` | $\sum_{h:\, R_h > \varepsilon} p_h \cdot q_{hj}$ | Máximo rescate ponderado por urgencia. |
| `sin_principal` | Igual que `base`, excluyendo la receta con más porciones de `base` (desempate por `id`) | Diversidad operativa cuando el encargado prefiere otra opción principal. |
| `economica` | $\sum_{h:\, R_h > \varepsilon} p_h \cdot q_{hj} \cdot c_h$ | Rescatar primero los ingredientes de mayor costo por kg. |
| `eficiencia` | $\dfrac{\sum_{h:\, R_h > \varepsilon} p_h \cdot q_{hj}}{\sum_{h} q_{hj}}$ | Maximizar rescate por kilogramo total consumido, cuidando el inventario sano. |
| `secundarias` | Igual que `base`, pero ejecutando únicamente la pasada `secundaria` | Ofrecer un menú del día nuevo sin promover platillos de la carta fija. |

Las propuestas con el mismo diccionario de porciones se eliminan por deduplicación y el conjunto resultante se ordena por $V(x)$ descendente. Si el inventario solo permite menos de 3 propuestas distintas, se devuelven únicamente las existentes sin fabricar duplicados.

---

## 6. Ejemplo resuelto

### Instancia de referencia (`hoy = 2026-11-16`)

**Inventario:**

| id | Ingrediente | $s_i$ (kg) | Caduca | $c_i$ (MXN/kg) | $d_i$ | $p_i$ | $r_i$ (kg/día) | $a_i$ (kg) | $R_i$ (kg) |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|
| `ING01` | Crema ácida | 2.0 | 2026-11-17 | 70 | 1 | 0.5000 | 0.42 | 1.58 | **1.16** |
| `ING02` | Champiñones | 1.5 | 2026-11-18 | 95 | 2 | 0.3333 | 0.09 | 1.41 | **1.23** |
| `ING03` | Pechuga de pollo | 8.0 | 2026-11-20 | 120 | 4 | 0.2000 | 1.05 | 6.95 | **2.75** |
| `ING04` | Tortilla de maíz | 6.0 | 2026-11-19 | 25 | 3 | 0.2500 | 2.73 | 3.27 | 0.00 |
| `ING05` | Bistec de res | 5.0 | 2026-11-18 | 180 | 2 | 0.3333 | 3.00 | 2.00 | 0.00 |

**Recetas y demanda:**

- `REC01` *Pollo a la crema con champiñones* (`fijo`, $F=3$, $M=12$): `ING03` 0.150, `ING01` 0.040, `ING02` 0.030. Puntaje `base` $= 0.0600$.
- `REC02` *Tacos de bistec* (`fijo`, $F=25$, $M=5$): `ING05` 0.120, `ING04` 0.090. Puntaje `base` $= 0.0000$.
- `REC03` *Enchiladas suizas* (`fijo`, $F=6$, $M=10$): `ING03` 0.100, `ING01` 0.050, `ING04` 0.080. Puntaje `base` $= 0.0450$.
- `REC07` *Crema de champiñones* (`secundaria`, $F=0$, $M=10$): `ING02` 0.080, `ING01` 0.050. Puntaje `base` $= 0.0517$.

Orden de ingredientes en riesgo: $L = [\text{ING01}, \text{ING02}, \text{ING03}]$.

### Traza paso a paso (variante `base`)

| Pasada | Ingrediente (pendiente) | Receta | Tope demanda | Tope inventario | Necesarias | $x$ asignado |
|---|---|---|---:|---:|---:|---:|
| `fijo` | `ING01` (1.16 kg) | `REC01` | 12 | 39 | 29 | **12** |
| `fijo` | `ING01` (0.68 kg) | `REC03` | 10 | 22 | 14 | **10** |
| `fijo` | `ING02` (0.87 kg) | `REC01` | 0 | 15 | 29 | 0 |
| `fijo` | `ING03` (0.00 kg) | — | — | — | — | *(ya cubierto)* |
| `secundaria` | `ING01` (0.18 kg) | `REC07` | 10 | 12 | 4 | **4** |
| `secundaria` | `ING02` (0.55 kg) | `REC07` | 6 | 8 | 7 | **6** |

### Resultado y propuestas generadas

- **Propuesta `base`:** `{REC01: 12, REC03: 10, REC07: 10}` (32 porciones, 3 platillos).
  - Rescatado: `ING01` 1.16 kg, `ING02` 1.16 kg, `ING03` 2.75 kg → **5.07 de 5.14 kg** (**98.6 %** de aprovechamiento).
  - Costo recuperado: **$521.40 MXN**.
  - Valor objetivo: **$V = 1.51667$** (coincide con el óptimo exacto de fuerza bruta sobre los 16 subconjuntos).
- **Conjunto de propuestas de `GENERAR_PROPUESTAS`:** devuelve **3 propuestas distintas** (`economica` y `eficiencia` coinciden con `base` y se descartan por repetidas):
  1. `base`: `REC01: 12, REC03: 10, REC07: 10` ($V = 1.51667$, 98.6 %).
  2. `sin_principal` (excluye `REC01`): `REC03: 10, REC07: 10` ($V = 0.96667$, 54.5 %).
  3. `secundarias`: `REC07: 10` ($V = 0.51667$, 25.3 %).

---

## 7. Análisis de complejidad

Esta sección deriva las cotas teóricas de tiempo y espacio a partir de la implementación real en `src/menucero/prioridad.py`, `src/menucero/voraz.py` y `src/menucero/fuerza_bruta.py`, y las contrasta con los experimentos de eficiencia (#27) y de calidad de aproximación (#24).

### 7.1 Algoritmo voraz: complejidad temporal y espacial

Se conservan los parámetros de la sección 2: $n = \lvert I \rvert$ ingredientes vigentes, $m = \lvert J \rvert$ recetas totales, $E = \sum_{j \in J} \lvert \text{ingredientes}(j) \rvert$ pares ingrediente–receta y $k = \max_{j \in J} \lvert \text{ingredientes}(j) \rvert$ ingredientes máximos por receta.

#### Complejidad temporal

| Función / paso | Operación dominante | Costo temporal |
|---|---|---|
| `preparar` | Deduplicación de entradas, `separar_caducados`, `reserva_diaria`, `kg_en_riesgo` y construcción del índice invertido `usa` | $O(n + m + E)$ |
| `ordenar_por_prioridad` (dentro de `preparar`) | Ordenamiento de los ingredientes vigentes por $(-p_i,\; -R_i c_i,\; \text{id})$ mediante Timsort | $O(n \log n)$ |
| `_obtener_candidatas_ordenadas` (cacheado por criterio) | Filtrado de recetas viables y cálculo de puntaje ($\sum_j \lvert \text{ing}(j) \rvert = E$), más ordenamiento de las recetas en `usa[i]` para cada $i \in L$ | $O\!\left(E + \sum_{i \in L} \lvert \text{usa}[i] \rvert \log \lvert \text{usa}[i] \rvert\right) = O(E \log m)$ |
| `llenar` (una variante, hasta 2 pasadas) | Copia inicial de `disponible` y `riesgo` ($O(n)$) y recorrido por cada par $(i, j)$ en `candidatas`: `_porciones_posibles` y la actualización de `resto` y `pendiente` recorren los $\le k$ ingredientes de $j$ | $O(n + E \cdot k)$ |
| `valor_objetivo` | Acumula el consumo por receta activa y evalúa $\sum_i p_i \cdot \min(\text{usado}_i, R_i)$ | $O(n + E)$ |
| `generar_propuestas` ($k_{\text{prop}} \le 5$ variantes) | Ejecuta `preparar` una sola vez, reutiliza `Estado._candidatas_cache` (como máximo 3 criterios distintos: `base`, `economica`, `eficiencia`), llama `llenar` hasta 5 veces y ordena $\le 5$ resultados | $O(n \log n + E \cdot (k + \log m))$ |

Sumando las fases, el costo en el peor caso de una ejecución completa (`generar_menu` o `generar_propuestas`, ya que $k_{\text{prop}} \le 5$ es constante y `_candidatas_cache` evita reordenar entre variantes que comparten criterio) es:

$$T_{\text{voraz}}(n, m, E, k) = O\!\bigl(n \log n + E \cdot (k + \log m)\bigr)$$

**Caso de recetas de tamaño acotado.** En cocinas y recetarios reales cada platillo utiliza un número acotado de ingredientes ($k = O(1)$, independiente de $n$ y $m$). Bajo esa condición se cumple $E \le k \cdot m = O(m)$, por lo que el segundo término colapsa a $O(m \log m)$ y la cota asintótica se simplifica a:

$$T_{\text{voraz}}(n, m) = O(n \log n + m \log m)$$

#### Complejidad espacial

| Estructura | Contenido | Espacio |
|---|---|---|
| `Estado` | Diccionarios `ingredientes`, `p`, `disponible`, `riesgo` y lista `orden` sobre $I$; `recetas` sobre $J$; índice invertido `usa` ($E$ referencias) | $O(n + m + E)$ |
| `Estado._candidatas_cache` | Tuplas ordenadas por tipo y por ingrediente para los $\le 3$ criterios evaluados | $O(m + E)$ |
| Variables de `llenar` y salida | Copias locales `resto` y `pendiente` ($O(n)$), diccionario `porciones` ($O(m)$) y hasta 5 objetos `MenuGenerado` ($O(m)$) | $O(n + m)$ |

En conjunto, el algoritmo voraz opera con memoria auxiliar lineal en el tamaño de la instancia:

$$S_{\text{voraz}}(n, m, E) = O(n + m + E)$$

### 7.2 Fuerza bruta: complejidad exponencial e inviabilidad combinatoria

El solver exacto `mejor_subconjunto` (`src/menucero/fuerza_bruta.py`) resuelve exactamente el mismo problema sobre las $m$ recetas candidatas (`demanda_menu_dia > 0`) evaluando cada uno de los $2^m$ subconjuntos posibles mediante máscaras de bits:

1. **Preprocesamiento único:** llama a `preparar` una sola vez ($O(n \log n + E)$) y extrae la lista ordenada de candidatas ($O(m \log m)$).
2. **Cacheado único de candidatas:** en la primera de las $2^m$ máscaras, `llenar(estado, "base", permitidas=S)` llena `estado._candidatas_cache["base"]` ($O(E \log m)$); todas las iteraciones restantes reutilizan ese ordenamiento ya calculado.
3. **Evaluación de cada subconjunto ($2^m$ iteraciones):** para cada máscara construye el conjunto `permitidas` ($O(m)$), ejecuta `llenar` recorriendo los pares autorizados ($O(n + E \cdot k)$) y evalúa `valor_objetivo` ($O(n + E)$).

Por lo tanto, el tiempo total en el caso general es $O\!\bigl(n \log n + E \log m + 2^m \cdot (n + E \cdot k)\bigr)$. Con recetas de tamaño acotado ($k$ constante, o agrupando las operaciones por receta bajo $E$), el costo por subconjunto es $O(n + E)$ y la complejidad temporal resulta:

$$T_{\text{FB}}(n, m, E) = O\!\bigl(2^m \cdot (n + E)\bigr)$$

En memoria, `mejor_subconjunto` reutiliza una única instancia de `Estado` y solo conserva el mejor diccionario `porciones` encontrado hasta el momento, por lo que su complejidad espacial sigue siendo $O(n + m + E)$ (no exponencial).

**Por qué es inviable para $m$ grande.** Cada receta candidata adicional **duplica** el espacio de búsqueda ($2^{m+1} = 2 \cdot 2^m$), y cuando además crece el tamaño de la instancia ($n$ y $E$) aumenta también el factor polinomial $(n + E)$ dentro de cada evaluación. Con $m = 20$ existen $2^{20} = 1\,048\,576$ subconjuntos y el cálculo ya toma decenas de segundos; en un recetario completo de escala realista ($m = 100$ o $m = 200$), $2^{100} \approx 1.27 \times 10^{30}$ y $2^{200} \approx 1.61 \times 10^{60}$ hacen físicamente imposible completar la búsqueda antes de que caduquen los ingredientes o incluso en escalas cosmológicas. Por esta razón el módulo fija el tope explícito `MAX_RECETAS = 20` y descarta la búsqueda exacta para operación real.

### 7.3 Contraste entre la teoría y las gráficas del benchmark

Los experimentos de eficiencia (#27, `scripts/benchmark.py`) midieron por separado el tiempo con `time.perf_counter_ns` (`gc.disable()` y calentamiento previo) y el pico de memoria con `tracemalloc`, en un equipo con `11th Gen Intel(R) Core(TM) i5-1155G7 @ 2.50GHz` y Python `3.13.17` (`hoy = 2026-11-25`).

#### Algoritmo voraz (`generar_propuestas`, 5 variantes)

| Ingredientes ($n$) | Recetas ($m$) | Mediana (ms) | Rango intercuartil $[p_{25}, p_{75}]$ (ms) | Pico de RAM (KiB) | KiB / ingrediente |
|---:|---:|---:|---:|---:|---:|
| 20 | 10 | 0.2935 | [0.2417, 0.3764] | 20.39 | 1.02 |
| 100 | 20 | 0.8537 | [0.8267, 0.9319] | 74.08 | 0.74 |
| 500 | 100 | 4.7043 | [4.5459, 4.9877] | 334.58 | 0.67 |
| 1000 | 200 | **9.7562** | [9.5811, 10.2907] | **666.30** | 0.67 |

*Fuente: `resultados/benchmark.csv` (5 semillas × 30 repeticiones por punto).*

![Tiempo del algoritmo voraz contra el tamaño de entrada n](../resultados/tiempo_vs_n.png)

**Lectura de tiempo (`tiempo_vs_n.png`):**

- De $n = 20$ a $n = 100$ el tamaño se multiplica por $5\times$, pero el tiempo solo crece $2.91\times$ (pendiente log-log `0.663`): en instancias muy pequeñas dominan las constantes fijas de Python (llamadas a función, creación de diccionarios y objetos `MenuGenerado` en 5 variantes).
- En la región asintótica ($n = 100 \to 500 \to 1000$) los incrementos pasan a ser de $5.51\times$ (para $5\times$ tamaño) y $2.07\times$ (para $2\times$ tamaño), arrojando una pendiente log-log global de **`1.058`** entre $n = 100$ y $n = 1000$. Esa pendiente ligeramente superior a `1.0` concuerda con la cota cuasi-lineal $O(n \log n + m \log m)$ y mantiene las 5 propuestas completas por debajo de `10 ms` incluso con $1\,000$ ingredientes y $200$ recetas.

![Pico de memoria RAM del algoritmo voraz contra n](../resultados/ram_vs_n.png)

**Lectura de memoria (`ram_vs_n.png`):**

- El pico asignado bajo `tracemalloc` pasa de `20.39 KiB` ($n = 20$) a `666.30 KiB` ($n = 1000$), estabilizando la razón memoria/ingrediente en **`0.67 KiB/ingrediente`** (`0.6692` en $n = 500$ y `0.6663` en $n = 1000$). Esta razón constante confirma experimentalmente la complejidad espacial lineal $O(n + m + E)$.

#### Fuerza bruta (`mejor_subconjunto`) y contraste exponencial

| Recetas ($m$) | Ingredientes ($n$) | Tiempo mediano (ms) | Pico de RAM (KiB) | Origen |
|---:|---:|---:|---:|---|
| 4 | 12 | 0.2467 | 12.88 | Medido |
| 6 | 18 | 1.0834 | 18.53 | Medido |
| 8 | 24 | 5.1404 | 23.23 | Medido |
| 10 | 30 | 26.7977 | 26.11 | Medido |
| 12 | 36 | 121.0808 | 28.25 | Medido |
| 14 | 42 | 545.0038 | 30.66 | Medido |
| 16 | 48 | 2,092.0990 | 36.54 | Medido |
| 18 | 54 | 11,396.9759 | 38.54 | Medido |
| 20 | 60 | **63,159.5943** | **41.78** | Medido |
| 100 | 500 | `2.7871e+31` | — | Extrapolado ($\approx 8.83 \times 10^{20}$ años) |
| 200 | 1000 | **`6.7086e+64`** | — | Extrapolado ($\approx 2.13 \times 10^{54}$ años) |

*Fuente: `resultados/benchmark.csv`. La extrapolación ajusta $\log_2(t_{\text{ms}}) = -6.4323 + 1.1089 \cdot m$ sobre $m \ge 10$.*

![Comparación de tiempo entre el algoritmo voraz y fuerza bruta](../resultados/voraz_vs_fuerza_bruta.png)

**Contraste directo teoría vs. mediciones (`voraz_vs_fuerza_bruta.png`):**

- **Pendiente exponencial confirmada:** para $m \ge 10$, cada receta candidata adicional multiplica el tiempo mediano por $2^{1.1089} \approx 2.16\times$ (`2.1568×`). El exponente es levemente mayor a $1.0$ porque junto con $m$ también crecen linealmente $n = 3m$ y $E$, manifestando con precisión el producto teórico $2^m \cdot (n + E)$.
- **RAM acotada vs. tiempo explosivo:** aunque el tiempo de fuerza bruta crece en cinco órdenes de magnitud entre $m = 4$ (`0.25 ms`) y $m = 20$ (`63.16 s`), su pico de memoria apenas pasa de `12.88 KiB` a `41.78 KiB`, validando que el espacio sigue siendo $O(n + m + E)$.
- **Brecha operativa:** en escala real de catálogo grande ($n = 1\,000,\; m = 200$), el voraz genera hasta 5 propuestas en **`9.76 ms`**, mientras la búsqueda exacta requeriría del orden de **$2.13 \times 10^{54}$ años** según la tendencia medida.

### 7.4 Calidad de aproximación: por qué el voraz no garantiza el óptimo

Como se estableció en la sección 4, Menú Cero resuelve una **variante multidimensional y acotada de la mochila 0/1** (un tope de capacidad $a_i$ por cada ingrediente y cotas $M_j$ por receta). Al ser un algoritmo voraz sin retroceso (*backtracking*), decide localmente en dos niveles:

1. Prioriza ingredientes de mayor urgencia $p_i$ y recorre las pasadas en orden fijo (`fijo` antes que `secundaria`).
2. Dentro de cada ingrediente asigna de inmediato el máximo de porciones posible a la receta de mayor puntaje local, sin anticipar qué recursos compartidos bloqueará a recetas posteriores.

Cuando dos o más recetas compiten por un ingrediente limitante (sea urgente o incluso un insumo sano $R_h = 0$ pero escaso), aceptar primero una receta con puntaje puntual alto —o una receta fija poco valiosa antes de la pasada secundaria— puede impedir combinaciones posteriores de mayor suma global $V(x)$.

#### Resumen experimental por tamaño (`resultados/calidad.csv`)

El script `scripts/calidad.py` comparó `generar_menu(..., variante="base")` contra el óptimo exacto de `mejor_subconjunto` en **30 instancias sintéticas** con $m \in \{6, \dots, 14\}$ recetas candidatas y $n = 3m$ ingredientes (`hoy = 2026-11-25`):

| Recetas ($m$) | Ingredientes ($n$) | Instancias | Voraz = óptimo | Cociente promedio (%) | Peor caso (%) | Mediana voraz (ms) | Mediana FB (ms) | Factor FB / voraz |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 6 | 18 | 4 | 4 de 4 | 100.0 | 100.0 | 0.114 | 1.18 | 10.4× |
| 7 | 21 | 4 | 2 de 4 | 97.7 | 92.3 | 0.118 | 2.83 | 24.0× |
| 8 | 24 | 4 | 4 de 4 | 100.0 | 100.0 | 0.126 | 5.80 | 46.0× |
| 9 | 27 | 3 | 1 de 3 | 87.2 | **79.9** | 0.129 | 10.41 | 80.7× |
| 10 | 30 | 3 | 1 de 3 | 96.7 | 93.2 | 0.164 | 26.51 | 162.1× |
| 11 | 33 | 3 | 3 de 3 | 100.0 | 100.0 | 0.156 | 45.57 | 293.1× |
| 12 | 36 | 3 | 3 de 3 | 100.0 | 100.0 | 0.168 | 95.12 | 567.9× |
| 13 | 39 | 3 | 0 de 3 | 94.4 | 86.1 | 0.203 | 264.31 | 1,303.3× |
| 14 | 42 | 3 | 2 de 3 | 99.8 | 99.3 | 0.206 | 472.80 | **2,292×** |
| **Global (6–14)** | **18–42** | **30** | **20 de 30 (66.7 %)** | **97.5** | **79.9** | — | — | — |

*Fuente: `resultados/calidad.csv` (instancias generadas con `m = 6..14`, `n = 3m`).*

- En **20 de 30** instancias el voraz alcanzó exactamente el óptimo global; la mediana de los cocientes $V_{\text{voraz}} / V_{\text{óptimo}}$ es **100.0 %** y el promedio global es **97.5 %** (pérdida promedio de `2.5 %`).
- Ya en $m = 14$ ($n = 42$), el costo de garantizar ese `0.2 %`–`2.5 %` restante de optimalidad mediante fuerza bruta supone multiplicar el tiempo mediano por **`2,292×`** (`472.80 ms` frente a `0.206 ms`).

#### Análisis del peor caso observado: instancia 22 (semilla 39, $m = 9$, 79.9 %)

El menor cociente de todo el experimento ocurre en la **instancia 22** (`semilla = 39`, $n = 27,\; m = 9$), donde el voraz `base` obtiene **$V_{\text{voraz}} = 4.307958$** frente al óptimo exacto **$V_{\text{óptimo}} = 5.394683$** (**79.86 %**, una brecha de **20.14 %**). Al trazar paso a paso la ejecución sobre esta instancia se observan **dos bloqueos miopes acoplados**:

1. **Estrangulamiento de un ingrediente urgente compartido (`ING0001`):** `ING0001` ($p = 1.0$, vence hoy) dispone de apenas `0.394 kg` (todo en riesgo). Al atender primero a `ING0009` ($p = 1.0$, `0.963 kg` en riesgo), la única receta `fijo` disponible es `REC0009`, que tiene el puntaje local más alto (`0.5711`) pero exige `0.248 kg` de `ING0001` por porción. El voraz asigna **1 porción** de `REC0009`, consumiendo `0.248 kg` de `ING0001` y dejando solo `0.146 kg`. Con ello estrangula a `REC0008` (`fijo`, puntaje `0.2112`), que únicamente necesita `0.053 kg` de `ING0001` por porción: en lugar de **7 porciones** (`0.371 kg` de `ING0001`), solo alcanza **2 porciones** (`0.106 kg`), dejando sin rescatar gran parte de `ING0020` (aportación `0.1153` vs `0.2947`) y de `ING0025` (`0.0987` vs `0.3453`).
2. **Agotamiento de un insumo sano compartido entre pasadas (`ING0007`):** `ING0007` no está en riesgo ($R = 0$), pero su existencia total es limitada (`1.588 kg`). Durante la pasada `fijo`, además de `REC0005` (`0.060 kg`), `REC0006` (`0.416 kg`) y `REC0009` (`0.064 kg`), el voraz asigna **6 porciones** de `REC0007` (puntaje bajo `0.0708`, orientada a ingredientes de menor urgencia como `ING0012` con $p = 0.1111$ o `ING0019` con $p = 0.1250$), consumiendo **`0.906 kg`** de `ING0007`. Al terminar la pasada `fijo`, solo quedan `0.142 kg` disponibles de `ING0007`, menos de los `0.150 kg` requeridos por una sola porción de `REC0001` (`secundaria`, puntaje `0.3527`).

En cambio, el subconjunto óptimo encontrado por fuerza bruta **excluye `REC0007` y `REC0009`**. Con ello libera `0.248 kg` de `ING0001` para subir `REC0008` de 2 a **7 porciones**, y conserva `1.112 kg` de `ING0007` para habilitar **4 porciones** de `REC0001` (`0.600 kg` de `ING0007`) en la pasada `secundaria`, rescatando `0.816 kg` de `ING0009` ($p = 1.0$, aportación `0.8160` vs `0.2390`) y `0.896 kg` adicionales de `ING0022` (`0.3857` vs `0.0870`).

**Alcance de las variantes en instancias subóptimas.** Al evaluar las 5 variantes de `generar_propuestas` sobre las 10 instancias subóptimas de `resultados/calidad.csv` (incluida la semilla 39), ninguna supera el valor de `base`: `sin_principal` excluye la receta con más porciones (`REC0003` con 9 porciones en la semilla 39, no `REC0007` ni `REC0009`), mientras que `economica` y `eficiencia` generan exactamente la misma asignación de porciones que `base` (descartándose por duplicadas) sin alterar la precedencia `fijo → secundaria`. Aun así, el promedio de **97.5 %** del óptimo con crecimiento cuasi-lineal $O(n \log n + m \log m)$ justifica elegir el voraz frente a un algoritmo exacto de tiempo exponencial.

### 7.5 Reproducibilidad

Las cifras y gráficas documentadas en esta sección se regeneran directamente desde la raíz del repositorio con:

```bash
uv run python scripts/calidad.py    # genera resultados/calidad.csv (#24)
uv run python scripts/benchmark.py  # genera resultados/benchmark.csv y las 3 gráficas (#27)
```

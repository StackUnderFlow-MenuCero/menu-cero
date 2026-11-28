"""Generador sintético provisional para comparar algoritmos (respaldo de #17).

Replica las reglas y rangos de ``docs/datos.md`` de forma reproducible con
``random.Random(semilla)`` mientras ``menucero.generador.generar`` (#17) no esté
disponible en ``main``. Cuando exista, ``obtener_generador()`` lo utiliza
automáticamente sin modificar los scripts consumidores.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta

from menucero.modelos import Ingrediente, Receta
from menucero.prioridad import reserva_diaria

GeneradorFn = Callable[[int, int, int, date, float], tuple[list[Ingrediente], list[Receta]]]


@dataclass(frozen=True, slots=True)
class CategoriaIngrediente:
    """Rangos de vida útil, costo y compra mínima por categoría (``docs/datos.md``)."""

    nombre: str
    vida_min: int
    vida_max: int
    costo_min: float
    costo_max: float
    compra_minima: float


CATEGORIAS: tuple[CategoriaIngrediente, ...] = (
    CategoriaIngrediente("Carne de res", 2, 5, 130.0, 200.0, 3.0),
    CategoriaIngrediente("Pollo", 2, 4, 100.0, 130.0, 3.0),
    CategoriaIngrediente("Cerdo", 3, 5, 95.0, 150.0, 2.0),
    CategoriaIngrediente("Pescado", 1, 3, 90.0, 120.0, 2.0),
    CategoriaIngrediente("Lácteos", 5, 10, 60.0, 130.0, 1.0),
    CategoriaIngrediente("Verduras", 4, 14, 20.0, 50.0, 2.0),
    CategoriaIngrediente("Hongos", 4, 7, 80.0, 110.0, 1.0),
    CategoriaIngrediente("Tortilla y pan", 1, 3, 22.0, 40.0, 3.0),
)


def _construir_recetas(
    rng: random.Random,
    ids_ing: list[str],
    m_recetas: int,
) -> list[Receta]:
    """Genera ``m_recetas`` recetas de 3 a 8 ingredientes cubriendo todo ``ids_ing``."""
    n_ing = len(ids_ing)
    min_ing = min(3, n_ing)
    max_ing = min(8, n_ing)

    n_fijas = max(1, round(m_recetas * 0.8))
    tipos = ["fijo"] * n_fijas + ["secundaria"] * (m_recetas - n_fijas)
    rng.shuffle(tipos)

    elegidos_por_receta: list[list[str]] = [
        rng.sample(ids_ing, rng.randint(min_ing, max_ing)) for _ in range(m_recetas)
    ]

    cubiertos = {ing_id for grupo in elegidos_por_receta for ing_id in grupo}
    faltantes = [ing_id for ing_id in ids_ing if ing_id not in cubiertos]
    for ing_id in faltantes:
        con_espacio = [idx for idx, grupo in enumerate(elegidos_por_receta) if len(grupo) < 8]
        destino = rng.choice(con_espacio) if con_espacio else rng.randrange(m_recetas)
        elegidos_por_receta[destino].append(ing_id)

    indices_fijas = [idx for idx, t in enumerate(tipos) if t == "fijo"]
    rng.shuffle(indices_fijas)
    n_pop = round(len(indices_fijas) * 0.3)
    n_poca = round(len(indices_fijas) * 0.3)
    populares = set(indices_fijas[:n_pop])
    poca_salida = set(indices_fijas[n_pop : n_pop + n_poca])

    recetas: list[Receta] = []
    for idx in range(m_recetas):
        tipo = tipos[idx]
        if tipo == "secundaria":
            demanda_fija = 0
            demanda_menu_dia = rng.randint(5, 15)
        elif idx in populares:
            demanda_fija = rng.randint(15, 30)
            demanda_menu_dia = rng.randint(0, 5)
        elif idx in poca_salida:
            demanda_fija = rng.randint(1, 4)
            demanda_menu_dia = rng.randint(5, 15)
        else:
            demanda_fija = rng.randint(5, 14)
            demanda_menu_dia = rng.randint(5, 15)

        ingredientes_receta = {
            ing_id: round(rng.uniform(0.02, 0.25), 3) for ing_id in elegidos_por_receta[idx]
        }
        recetas.append(
            Receta(
                id=f"REC{idx + 1:04d}",
                platillo=f"Platillo sintético {idx + 1}",
                tipo=tipo,
                ingredientes=ingredientes_receta,
                demanda_fija=demanda_fija,
                demanda_menu_dia=demanda_menu_dia,
            )
        )
    return recetas


def generar(
    n_ingredientes: int,
    m_recetas: int,
    semilla: int,
    hoy: date,
    fraccion_por_vencer: float = 0.2,
) -> tuple[list[Ingrediente], list[Receta]]:
    """Genera una instancia sintética reproducible de ``n_ingredientes`` y ``m_recetas``.

    Sigue exactamente la firma prevista para ``menucero.generador.generar`` (#17):
    misma semilla, fecha y tamaños producen siempre los mismos objetos.
    """
    if n_ingredientes < 1:
        raise ValueError(f"n_ingredientes debe ser al menos 1, no {n_ingredientes}")
    if m_recetas < 1:
        raise ValueError(f"m_recetas debe ser al menos 1, no {m_recetas}")
    if not 0.0 <= fraccion_por_vencer <= 1.0:
        raise ValueError(f"fraccion_por_vencer debe estar en [0, 1], no {fraccion_por_vencer}")

    rng = random.Random(semilla)
    k_vencer = round(n_ingredientes * fraccion_por_vencer)
    por_vencer = set(rng.sample(range(n_ingredientes), k_vencer))

    base: list[tuple[str, str, CategoriaIngrediente, int, float]] = []
    for idx in range(n_ingredientes):
        cat = rng.choice(CATEGORIAS)
        dias = rng.randint(0, 1) if idx in por_vencer else rng.randint(2, max(2, cat.vida_max))
        costo = round(rng.uniform(cat.costo_min, cat.costo_max), 2)
        base.append((f"ING{idx + 1:04d}", f"{cat.nombre} {idx + 1}", cat, dias, costo))

    recetas = _construir_recetas(rng, [item[0] for item in base], m_recetas)
    reserva = reserva_diaria(recetas)

    ingredientes: list[Ingrediente] = []
    for ing_id, nombre, cat, dias, costo in base:
        compra = cat.compra_minima * rng.uniform(0.5, 1.5)
        consumo = reserva.get(ing_id, 0.0) * rng.uniform(0.8, 1.6) * (dias + 1)
        cantidad_kg = round(max(compra, consumo), 2)
        ingredientes.append(
            Ingrediente(
                id=ing_id,
                nombre=nombre,
                cantidad_kg=cantidad_kg,
                fecha_caducidad=hoy + timedelta(days=dias),
                costo_kg=costo,
            )
        )

    return ingredientes, recetas


def obtener_generador() -> GeneradorFn:
    """Devuelve ``menucero.generador.generar`` (#17) si existe, o ``generar`` como respaldo."""
    try:
        from menucero import generador as generador_oficial
    except ImportError:
        return generar
    fn = getattr(generador_oficial, "generar", None)
    return fn if callable(fn) else generar

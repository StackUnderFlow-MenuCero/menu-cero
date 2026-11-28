"""Fuerza bruta sobre subconjuntos de recetas, para comparar contra el voraz (issue #24).

Implementación independiente de Pandas, Streamlit y de la fecha del sistema.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import date
from time import perf_counter

from menucero.modelos import Ingrediente, MenuGenerado, Receta
from menucero.voraz import EPS, llenar, preparar, valor_objetivo

MAX_RECETAS = 20


def mejor_subconjunto(
    ingredientes: Iterable[Ingrediente] | Mapping[str, Ingrediente],
    recetas: Iterable[Receta] | Mapping[str, Receta],
    hoy: date,
    limite_s: float = 60.0,
) -> MenuGenerado:
    """Encuentra el subconjunto óptimo de recetas probando las ``2^m`` combinaciones.

    Prepara el estado una sola vez y evalúa cada subconjunto ``S`` de recetas
    candidatas (``demanda_menu_dia > 0``) con la misma regla de llenado
    (``llenar(estado, "base", permitidas=S)``) y la misma función objetivo
    (``valor_objetivo``) que el algoritmo voraz.

    Args:
        ingredientes: Colección o mapeo de ingredientes del inventario.
        recetas: Colección o mapeo de recetas disponibles.
        hoy: Fecha de referencia explícita.
        limite_s: Tiempo máximo de ejecución permitido en segundos.

    Returns:
        ``MenuGenerado`` con ``variante="fuerza_bruta"``, las porciones del
        subconjunto óptimo, su valor ``V`` y el tiempo de ejecución en ms.

    Raises:
        ValueError: Si hay más de ``MAX_RECETAS`` (20) recetas candidatas.
        TimeoutError: Si la búsqueda supera ``limite_s`` segundos.
    """
    t0 = perf_counter()
    estado = preparar(ingredientes, recetas, hoy)
    candidatas = sorted(r.id for r in estado.recetas.values() if r.demanda_menu_dia > 0)
    m = len(candidatas)
    if m > MAX_RECETAS:
        raise ValueError(f"fuerza bruta con m = {m} no es viable (2^{m} subconjuntos)")

    mejor_v = -1.0
    mejor: dict[str, int] = {}
    for mascara in range(1 << m):
        if perf_counter() - t0 > limite_s:
            raise TimeoutError(f"se superó el límite de {limite_s} s con m = {m}")
        permitidas = {candidatas[b] for b in range(m) if (mascara >> b) & 1}
        porciones = llenar(estado, "base", permitidas=permitidas)
        v = valor_objetivo(porciones, estado)
        if v > mejor_v + EPS:
            mejor_v, mejor = v, porciones

    tiempo_ms = (perf_counter() - t0) * 1000.0
    return MenuGenerado(
        variante="fuerza_bruta",
        porciones=mejor,
        valor=max(0.0, mejor_v),
        tiempo_ms=tiempo_ms,
    )

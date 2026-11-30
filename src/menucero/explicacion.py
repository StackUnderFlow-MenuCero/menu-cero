"""El voraz paso a paso: qué calcula y qué decide para armar un menú del día.

``explicar(ingredientes, recetas, hoy)`` repite ``generar_menu(..., variante="base")``
de ``menucero.voraz`` y anota cada paso para que el simulador de la página lo
muestre:

1. **Prioridades**: días para caducar ``d`` y prioridad ``p = 1 / (d + 1)``.
2. **Kg en riesgo**: lo que la carta fija no alcanza a usar antes de que caduque,
   ``riesgo = max(0, cantidad − reserva · (d + 1))``, y la lista ``L`` de
   ingredientes en riesgo en el orden en que el voraz los atiende.
3. **Puntajes**: qué recetas se pueden ofrecer y su puntaje
   ``Σ p_h · kg_h`` sobre los ingredientes en riesgo.
4. **Menú del día**: cada decisión de las dos pasadas (``fijo`` y ``secundaria``)
   con sus tres topes: demanda que falta, inventario y porciones necesarias para
   rescatar lo que queda en riesgo.

No reimplementa las reglas: usa ``preparar``, ``_es_receta_viable``,
``_puntaje_receta``, ``_obtener_candidatas_ordenadas`` y ``_porciones_posibles`` de
``menucero.voraz``, y recorre las pasadas en el mismo orden que ``llenar``. Las
pruebas comprueban que llega exactamente al mismo menú que ``generar_menu``; si el
voraz cambia y esto ya no coincide, fallan.

El resultado es un diccionario que se puede pasar a JSON tal cual.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import date
from math import ceil, floor
from typing import Any

from menucero.modelos import Ingrediente, Receta
from menucero.prioridad import dias_para_caducar, ordenar_por_prioridad, reserva_diaria
from menucero.voraz import (
    EPS,
    _es_receta_viable,
    _obtener_candidatas_ordenadas,
    _porciones_posibles,
    _puntaje_receta,
    preparar,
    valor_objetivo,
)

PASADAS = ("fijo", "secundaria")
DECIMALES = 4


def _r(x: float) -> float:
    """Redondea para la vista; los cálculos usan siempre el valor completo."""
    return round(x, DECIMALES)


def _valores[T](coleccion: Iterable[T] | Mapping[str, T]) -> list[T]:
    return list(coleccion.values()) if isinstance(coleccion, Mapping) else list(coleccion)


def _por_que_no(receta: Receta, disponible: Mapping[str, float], nombres: Mapping[str, str]) -> str:
    """Por qué ``receta`` no se puede ofrecer hoy como menú del día."""
    if receta.demanda_menu_dia <= 0:
        return "No se ofrece como menú del día (su demanda del menú del día es 0)."
    if not receta.ingredientes:
        return "No tiene ingredientes."
    faltan = []
    for h, kg in receta.ingredientes.items():
        hay = disponible.get(h, 0.0)
        if floor(hay / kg + EPS) < 1:
            nombre = nombres.get(h, h)
            detalle = "no hay" if hay <= EPS else f"hay {hay:.2f} kg, pide {kg:.3f} kg"
            faltan.append(f"{nombre} ({detalle})")
    return "No alcanza para 1 porción: " + ", ".join(faltan) + "."


def _ingredientes(
    unicos: list[Ingrediente], estado: Any, reserva: Mapping[str, float], hoy: date
) -> list[dict]:
    filas = []
    for ing in unicos:
        d = dias_para_caducar(ing, hoy)
        vigente = d >= 0
        r = reserva.get(ing.id, 0.0)
        riesgo = estado.riesgo.get(ing.id, 0.0) if vigente else 0.0
        filas.append(
            {
                "id": ing.id,
                "nombre": ing.nombre,
                "kg": _r(ing.cantidad_kg),
                "costo": ing.costo_kg,
                "dias": d,
                "caducado": not vigente,
                "p": _r(estado.p[ing.id]) if vigente else None,
                "reserva": _r(r),
                "reservado": _r(min(ing.cantidad_kg, r * (d + 1))) if vigente else 0.0,
                "riesgo": _r(riesgo),
                "valor_riesgo": _r(riesgo * ing.costo_kg),
                "disponible": _r(estado.disponible.get(ing.id, 0.0)),
            }
        )
    return filas


def _recetas(estado: Any, nombres: Mapping[str, str]) -> list[dict]:
    filas = []
    for rec in sorted(estado.recetas.values(), key=lambda r: r.id):
        viable = _es_receta_viable(rec, estado.disponible)
        filas.append(
            {
                "id": rec.id,
                "platillo": rec.platillo,
                "tipo": rec.tipo,
                "demanda_menu_dia": rec.demanda_menu_dia,
                "ingredientes": [
                    {
                        "id": h,
                        "kg": _r(kg),
                        "p": _r(estado.p[h]) if h in estado.p else None,
                        "en_riesgo": estado.riesgo.get(h, 0.0) > EPS,
                        "aporte": _r(estado.p[h] * kg) if estado.riesgo.get(h, 0.0) > EPS else 0.0,
                    }
                    for h, kg in rec.ingredientes.items()
                ],
                "viable": viable,
                "motivo": None if viable else _por_que_no(rec, estado.disponible, nombres),
                "puntaje": _r(_puntaje_receta(rec, "base", estado)) if viable else None,
            }
        )
    return filas


def _decision(
    receta: Receta,
    ing_id: str,
    porciones: Mapping[str, int],
    resto: Mapping[str, float],
    pendiente: Mapping[str, float],
) -> dict:
    """Los tres topes de ``_porciones_posibles`` y cuál de ellos decide."""
    q = receta.ingredientes
    tope_demanda = receta.demanda_menu_dia - porciones.get(receta.id, 0)
    alcanza = {h: floor(resto.get(h, 0.0) / kg + EPS) for h, kg in q.items()}
    limita = min(alcanza, key=lambda h: (alcanza[h], h))
    tope_stock = alcanza[limita]
    necesarias = ceil(pendiente[ing_id] / q[ing_id] - EPS)
    if tope_demanda <= 0:
        decide = "demanda"
    elif tope_stock <= 0:
        decide = "inventario"
    else:
        decide = min(
            (("demanda", tope_demanda), ("inventario", tope_stock), ("rescate", necesarias)),
            key=lambda t: t[1],
        )[0]
    return {
        "tope_demanda": max(0, tope_demanda),
        "tope_stock": max(0, tope_stock),
        "limita": limita,
        "necesarias": necesarias,
        "decide": decide,
    }


def _llenar_con_traza(estado: Any) -> tuple[dict[str, int], list[dict]]:
    """``llenar(estado, "base")`` anotando cada evento, en el mismo orden."""
    eventos: list[dict] = []
    porciones: dict[str, int] = {}
    if not estado.orden:
        return porciones, eventos

    candidatas_por_tipo = _obtener_candidatas_ordenadas(estado, "base")
    recetas = estado.recetas
    resto = dict(estado.disponible)
    pendiente = dict(estado.riesgo)

    for tipo in PASADAS:
        mapa_tipo = candidatas_por_tipo[tipo]
        eventos.append({"tipo": "pasada", "pasada": tipo, "hay": bool(mapa_tipo)})
        if not mapa_tipo:
            continue
        for ing_id in estado.orden:
            base = {"pasada": tipo, "ingrediente": ing_id, "pendiente": _r(pendiente[ing_id])}
            if pendiente[ing_id] <= EPS:
                eventos.append({"tipo": "rescatado", **base})
                continue
            candidatas = mapa_tipo.get(ing_id)
            if not candidatas:
                eventos.append({"tipo": "sin_candidatas", **base})
                continue
            for rec_id in candidatas:
                receta = recetas[rec_id]
                antes = pendiente[ing_id]
                detalle = _decision(receta, ing_id, porciones, resto, pendiente)
                x = _porciones_posibles(receta, ing_id, porciones, resto, pendiente)
                cambios = []
                if x >= 1:
                    porciones[rec_id] = porciones.get(rec_id, 0) + x
                    for h, kg in receta.ingredientes.items():
                        resto[h] = max(0.0, resto[h] - x * kg)
                        if h in pendiente:
                            pendiente[h] = max(0.0, pendiente[h] - x * kg)
                        cambios.append(
                            {
                                "id": h,
                                "kg": _r(x * kg),
                                "resto": _r(resto[h]),
                                "pendiente": _r(pendiente[h]) if h in pendiente else None,
                            }
                        )
                eventos.append(
                    {
                        "tipo": "decision",
                        **base,
                        "pendiente": _r(antes),
                        "receta": rec_id,
                        **detalle,
                        "porciones": x,
                        "total": porciones.get(rec_id, 0),
                        "cambios": cambios,
                        "despues": _r(pendiente[ing_id]),
                    }
                )
                if x >= 1 and pendiente[ing_id] <= EPS:
                    break

    return porciones, eventos


def explicar(
    ingredientes: Iterable[Ingrediente] | Mapping[str, Ingrediente],
    recetas: Iterable[Receta] | Mapping[str, Receta],
    hoy: date,
    nombres: Mapping[str, str] | None = None,
) -> dict:
    """Los cuatro pasos del voraz (variante ``base``) para el inventario de ``hoy``.

    ``nombres`` completa los nombres de ingredientes que piden las recetas pero no
    están en el inventario (por ejemplo, los del catálogo del simulador).
    """
    unicos = list({ing.id: ing for ing in _valores(ingredientes)}.values())
    estado = preparar(unicos, recetas, hoy)
    nombres = {**(nombres or {}), **{ing.id: ing.nombre for ing in unicos}}
    reserva = reserva_diaria(list(estado.recetas.values()))
    vigentes = list(estado.ingredientes.values())

    porciones, eventos = _llenar_con_traza(estado)
    candidatas = _obtener_candidatas_ordenadas(estado, "base") if estado.orden else {}
    valor = valor_objetivo(porciones, estado)

    return {
        "fecha": hoy.isoformat(),
        "ingredientes": _ingredientes(unicos, estado, reserva, hoy),
        "por_prioridad": [ing.id for ing in ordenar_por_prioridad(vigentes, hoy, estado.riesgo)],
        "orden": list(estado.orden),
        "recetas": _recetas(estado, nombres),
        "candidatas": {
            tipo: {i: list(ids) for i, ids in candidatas.get(tipo, {}).items()} for tipo in PASADAS
        },
        "eventos": eventos,
        "porciones": porciones,
        "valor": _r(valor),
        "riesgo_total": _r(sum(estado.riesgo.get(i, 0.0) for i in estado.orden)),
        "nombres": {h: nombres.get(h, h) for r in estado.recetas.values() for h in r.ingredientes},
    }

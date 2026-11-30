"""Generador de datos sintéticos reproducible (n ingredientes, m recetas, semilla).

Implementa el issue #17 siguiendo los rangos de ``docs/datos.md``:
- ``generar(n_ingredientes, m_recetas, semilla, hoy, fraccion_por_vencer)``
  produce listas reproducibles de :class:`~menucero.modelos.Ingrediente` y
  :class:`~menucero.modelos.Receta`.
- ``escribir_csv(ingredientes, recetas, salida)`` exporta ``inventario.csv``,
  ``recetas.csv`` y ``demanda.csv`` en el formato oficial.
- CLI ``menucero-generar`` para generar datasets de cualquier tamaño (en
  particular 20, 100, 500 y 1000 ingredientes con ``m = max(10, n // 5)``).
"""

from __future__ import annotations

import argparse
import csv
import random
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from menucero.modelos import Ingrediente, Receta
from menucero.prioridad import reserva_diaria

HOY_POR_OMISION = date(2026, 11, 25)
TAMANOS_BENCHMARK: tuple[int, ...] = (20, 100, 500, 1000)

MIN_INGREDIENTES_RECETA = 3
MAX_INGREDIENTES_RECETA = 8
MAX_DIAS_CADUCIDAD = 14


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


def recetas_por_omision(n_ingredientes: int) -> int:
    """Calcula ``m = max(10, n // 5)`` según los criterios del issue #17."""
    if n_ingredientes < 1:
        raise ValueError(f"n_ingredientes debe ser al menos 1, no {n_ingredientes}")
    return max(10, n_ingredientes // 5)


def _construir_recetas(
    rng: random.Random,
    ids_ing: list[str],
    m_recetas: int,
) -> list[Receta]:
    """Genera ``m_recetas`` recetas de 3 a 8 ingredientes cubriendo todo ``ids_ing``."""
    n_ing = len(ids_ing)
    min_ing = min(MIN_INGREDIENTES_RECETA, n_ing)
    max_ing = min(MAX_INGREDIENTES_RECETA, n_ing)

    n_fijas = max(1, round(m_recetas * 0.8))
    tipos = ["fijo"] * n_fijas + ["secundaria"] * (m_recetas - n_fijas)
    rng.shuffle(tipos)

    elegidos_por_receta: list[list[str]] = [
        rng.sample(ids_ing, rng.randint(min_ing, max_ing)) for _ in range(m_recetas)
    ]

    conteo = Counter(ing_id for grupo in elegidos_por_receta for ing_id in grupo)
    faltantes = [ing_id for ing_id in ids_ing if conteo[ing_id] == 0]
    for ing_id in faltantes:
        con_espacio = [
            idx
            for idx, grupo in enumerate(elegidos_por_receta)
            if len(grupo) < MAX_INGREDIENTES_RECETA
        ]
        if con_espacio:
            destino = rng.choice(con_espacio)
            elegidos_por_receta[destino].append(ing_id)
            conteo[ing_id] += 1
        elif n_ing <= MAX_INGREDIENTES_RECETA * m_recetas:
            # Todas las recetas tienen 8 ingredientes, pero existen duplicados reemplazables.
            candidatas = [
                (idx, pos, actual)
                for idx, grupo in enumerate(elegidos_por_receta)
                for pos, actual in enumerate(grupo)
                if conteo[actual] > 1
            ]
            idx_rec, pos_ing, anterior = rng.choice(candidatas)
            elegidos_por_receta[idx_rec][pos_ing] = ing_id
            conteo[anterior] -= 1
            conteo[ing_id] += 1
        else:
            destino = rng.randrange(m_recetas)
            elegidos_por_receta[destino].append(ing_id)
            conteo[ing_id] += 1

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

    Misma semilla, fecha y tamaños producen siempre los mismos ingredientes y
    recetas, respetando los rangos de vida útil, costo y compra mínima definidos
    en ``docs/datos.md``.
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
        max_dias = min(MAX_DIAS_CADUCIDAD, max(2, cat.vida_max))
        dias = rng.randint(0, 1) if idx in por_vencer else rng.randint(2, max_dias)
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


def _escribir_tabla(
    ruta: Path,
    columnas: Sequence[str],
    filas: Sequence[dict[str, str]],
) -> None:
    """Escribe un archivo CSV UTF-8 con separador coma y salto LF."""
    with open(ruta, "w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=list(columnas), lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(filas)


def escribir_csv(
    ingredientes: Sequence[Ingrediente],
    recetas: Sequence[Receta],
    salida: Path,
) -> Path:
    """Escribe ``inventario.csv``, ``recetas.csv`` y ``demanda.csv`` en ``salida``."""
    carpeta = Path(salida)
    carpeta.mkdir(parents=True, exist_ok=True)

    filas_inventario = [
        {
            "ingrediente_id": ing.id,
            "nombre": ing.nombre,
            "cantidad_kg": f"{ing.cantidad_kg:.2f}",
            "fecha_caducidad": ing.fecha_caducidad.isoformat(),
            "costo_kg": f"{ing.costo_kg:.2f}",
        }
        for ing in ingredientes
    ]
    filas_recetas = [
        {
            "receta_id": rec.id,
            "platillo": rec.platillo,
            "tipo": rec.tipo,
            "ingrediente_id": ing_id,
            "kg_por_porcion": f"{kg:.3f}",
        }
        for rec in recetas
        for ing_id, kg in rec.ingredientes.items()
    ]
    filas_demanda = [
        {
            "receta_id": rec.id,
            "demanda_fija": str(rec.demanda_fija),
            "demanda_menu_dia": str(rec.demanda_menu_dia),
        }
        for rec in recetas
    ]

    _escribir_tabla(
        carpeta / "inventario.csv",
        ("ingrediente_id", "nombre", "cantidad_kg", "fecha_caducidad", "costo_kg"),
        filas_inventario,
    )
    _escribir_tabla(
        carpeta / "recetas.csv",
        ("receta_id", "platillo", "tipo", "ingrediente_id", "kg_por_porcion"),
        filas_recetas,
    )
    _escribir_tabla(
        carpeta / "demanda.csv",
        ("receta_id", "demanda_fija", "demanda_menu_dia"),
        filas_demanda,
    )
    return carpeta


def main(argv: Sequence[str] | None = None) -> None:
    """CLI ``menucero-generar`` para generar los tres CSV sintéticos."""
    parser = argparse.ArgumentParser(
        prog="menucero-generar",
        description="Genera inventario.csv, recetas.csv y demanda.csv sintéticos reproducibles.",
    )
    parser.add_argument(
        "--n",
        type=int,
        default=100,
        help="número de ingredientes (por omisión 100)",
    )
    parser.add_argument(
        "--m",
        type=int,
        default=None,
        help="número de recetas (por omisión max(10, n // 5))",
    )
    parser.add_argument(
        "--semilla",
        type=int,
        default=1,
        help="semilla para reproducibilidad (por omisión 1)",
    )
    parser.add_argument(
        "--hoy",
        type=date.fromisoformat,
        default=HOY_POR_OMISION,
        help=f"fecha de referencia AAAA-MM-DD (por omisión {HOY_POR_OMISION})",
    )
    parser.add_argument(
        "--fraccion-por-vencer",
        type=float,
        default=0.2,
        help="fracción de ingredientes que caducan en 0 o 1 día (por omisión 0.2)",
    )
    parser.add_argument(
        "--salida",
        type=Path,
        default=None,
        help="carpeta donde se escriben los tres CSV (por omisión data/sintetico/n<N>)",
    )
    args = parser.parse_args(argv)

    m_recetas = args.m if args.m is not None else recetas_por_omision(args.n)
    salida = args.salida if args.salida is not None else Path("data") / "sintetico" / f"n{args.n}"

    ingredientes, recetas = generar(
        n_ingredientes=args.n,
        m_recetas=m_recetas,
        semilla=args.semilla,
        hoy=args.hoy,
        fraccion_por_vencer=args.fraccion_por_vencer,
    )
    escribir_csv(ingredientes, recetas, salida)
    print(
        f"Escritos inventario.csv, recetas.csv y demanda.csv en {salida} "
        f"(n={args.n}, m={m_recetas}, semilla={args.semilla}, hoy={args.hoy})"
    )


if __name__ == "__main__":
    main()

"""Comparación de calidad del voraz contra fuerza bruta en instancias pequeñas (#24).

Evalúa 30 instancias con ``m`` de 6 a 14 recetas candidatas (``n = 3 * m``) y
escribe ``resultados/calidad.csv`` con las columnas del contrato de publicación:

``instancia,semilla,n,m,valor_voraz,valor_optimo,tiempo_voraz_ms,tiempo_fuerza_bruta_ms``

Uso, desde la raíz del repositorio::

    uv run python scripts/calidad.py
"""

from __future__ import annotations

import argparse
import csv
import statistics
from collections.abc import Callable
from datetime import date
from pathlib import Path
from time import perf_counter_ns

from generador_temp import GeneradorFn, obtener_generador
from menucero.fuerza_bruta import mejor_subconjunto
from menucero.voraz import generar_menu

RAIZ = Path(__file__).resolve().parents[1]
HOY_CALIDAD = date(2026, 11, 25)
M_MIN = 6
M_MAX = 14
INSTANCIAS_POR_OMISION = 30
SALIDA_POR_OMISION = RAIZ / "resultados" / "calidad.csv"
COLUMNAS = (
    "instancia",
    "semilla",
    "n",
    "m",
    "valor_voraz",
    "valor_optimo",
    "tiempo_voraz_ms",
    "tiempo_fuerza_bruta_ms",
)


def _medir_ms[T](fn: Callable[[], T]) -> tuple[T, float]:
    t0 = perf_counter_ns()
    resultado = fn()
    elapsed_ms = (perf_counter_ns() - t0) / 1e6
    return resultado, elapsed_ms


def _generar_con_candidatas(
    generar_fn: GeneradorFn,
    n: int,
    m_objetivo: int,
    semilla_inicial: int,
    hoy: date,
):
    """Busca la primera semilla >= ``semilla_inicial`` con ``m_objetivo`` candidatas."""
    for offset in range(1000):
        semilla = semilla_inicial + offset
        ingredientes, recetas = generar_fn(n, m_objetivo, semilla, hoy, 0.2)
        candidatas = sum(1 for r in recetas if r.demanda_menu_dia > 0)
        if candidatas == m_objetivo:
            return semilla, ingredientes, recetas
    raise RuntimeError(
        f"No se encontró una instancia con m = {m_objetivo} candidatas "
        f"desde la semilla {semilla_inicial}."
    )


def correr(
    n_instancias: int = INSTANCIAS_POR_OMISION,
    hoy: date = HOY_CALIDAD,
    generar_fn: GeneradorFn | None = None,
) -> list[dict[str, str | int | float]]:
    """Ejecuta ``n_instancias`` comparaciones voraz vs fuerza bruta (``m = 6..14``)."""
    if n_instancias < 1:
        raise ValueError(f"n_instancias debe ser al menos 1, no {n_instancias}")

    gen = obtener_generador() if generar_fn is None else generar_fn
    rango_m = M_MAX - M_MIN + 1
    filas: list[dict[str, str | int | float]] = []
    siguiente_semilla = 1

    # Calentamiento ligero fuera de la medición para estabilizar cachés de importación.
    ing_cal, rec_cal = gen(18, M_MIN, 1, hoy, 0.2)
    generar_menu(ing_cal, rec_cal, hoy, variante="base")
    mejor_subconjunto(ing_cal, rec_cal, hoy)

    for idx in range(n_instancias):
        m_objetivo = M_MIN + (idx % rango_m)
        n = 3 * m_objetivo
        semilla, ingredientes, recetas = _generar_con_candidatas(
            gen, n, m_objetivo, siguiente_semilla, hoy
        )
        siguiente_semilla = semilla + 1

        menu_voraz, ms_voraz = _medir_ms(
            lambda ings=ingredientes, recs=recetas: generar_menu(ings, recs, hoy, variante="base")
        )
        menu_fb, ms_fb = _medir_ms(
            lambda ings=ingredientes, recs=recetas: mejor_subconjunto(ings, recs, hoy)
        )

        if menu_voraz.valor > menu_fb.valor + 1e-6:
            raise ValueError(
                f"instancia {idx + 1} (semilla {semilla}): el voraz ({menu_voraz.valor}) "
                f"superó al óptimo ({menu_fb.valor})"
            )

        filas.append(
            {
                "instancia": idx + 1,
                "semilla": semilla,
                "n": n,
                "m": m_objetivo,
                "valor_voraz": f"{menu_voraz.valor:.6f}",
                "valor_optimo": f"{menu_fb.valor:.6f}",
                "tiempo_voraz_ms": f"{ms_voraz:.4f}",
                "tiempo_fuerza_bruta_ms": f"{ms_fb:.4f}",
            }
        )

    return filas


def escribir_csv(ruta: Path, filas: list[dict[str, str | int | float]]) -> None:
    """Escribe las filas de calidad en ``ruta`` usando formato UTF-8."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=list(COLUMNAS), lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(filas)


def resumir_texto(filas: list[dict[str, str | int | float]]) -> str:
    """Genera un resumen legible del experimento para salida por consola."""
    cocientes: list[float] = []
    tiempos_v: list[float] = []
    tiempos_fb: list[float] = []
    optimos = 0

    for fila in filas:
        v = float(fila["valor_voraz"])
        opt = float(fila["valor_optimo"])
        cociente = 1.0 if opt <= 1e-12 else v / opt
        cocientes.append(cociente)
        if cociente >= 1.0 - 1e-9:
            optimos += 1
        tiempos_v.append(float(fila["tiempo_voraz_ms"]))
        tiempos_fb.append(float(fila["tiempo_fuerza_bruta_ms"]))

    return "\n".join(
        [
            f"Calidad voraz vs fuerza bruta ({len(filas)} instancias, m={M_MIN}..{M_MAX})",
            f"  Óptimos exactos : {optimos} / {len(filas)}",
            f"  Cociente prom.  : {100 * statistics.mean(cocientes):.2f} %",
            f"  Peor caso       : {100 * min(cocientes):.2f} %",
            f"  Mediana voraz   : {statistics.median(tiempos_v):.3f} ms",
            f"  Mediana FB      : {statistics.median(tiempos_fb):.3f} ms",
        ]
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--instancias",
        type=int,
        default=INSTANCIAS_POR_OMISION,
        help=f"número de instancias a evaluar (por omisión {INSTANCIAS_POR_OMISION})",
    )
    parser.add_argument(
        "--hoy",
        type=date.fromisoformat,
        default=HOY_CALIDAD,
        help=f"fecha de referencia AAAA-MM-DD (por omisión {HOY_CALIDAD})",
    )
    parser.add_argument(
        "--salida",
        type=Path,
        default=SALIDA_POR_OMISION,
        help=f"ruta del CSV de salida (por omisión {SALIDA_POR_OMISION})",
    )
    args = parser.parse_args(argv)

    filas = correr(n_instancias=args.instancias, hoy=args.hoy)
    escribir_csv(args.salida, filas)
    print(resumir_texto(filas))


if __name__ == "__main__":
    main()

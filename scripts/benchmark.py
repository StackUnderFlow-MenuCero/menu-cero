"""Benchmark de tiempo de ejecución y pico de memoria RAM (#27).

Mide el algoritmo voraz (``generar_propuestas`` con 5 variantes) para
``n in (20, 100, 500, 1000)`` con ``m = max(10, n // 5)`` y la fuerza bruta
(``mejor_subconjunto``) para ``m = 4, 6, ..., 20`` (``n = 3 * m``), extrapola la
curva exponencial a tamaños grandes, exporta ``resultados/benchmark.csv`` y
genera las gráficas ``tiempo_vs_n.png``, ``ram_vs_n.png`` y
``voraz_vs_fuerza_bruta.png`` en ``resultados/``.

Uso, desde la raíz del repositorio::

    uv run python scripts/benchmark.py
    uv run python scripts/benchmark.py --sin-graficas
    uv run python scripts/benchmark.py --solo-graficas
"""

from __future__ import annotations

import argparse
import csv
import gc
import math
import platform
import statistics
import tracemalloc
from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path
from time import perf_counter_ns
from typing import Any

import numpy as np

from generador_temp import GeneradorFn, obtener_generador
from menucero.fuerza_bruta import mejor_subconjunto
from menucero.voraz import generar_propuestas

RAIZ = Path(__file__).resolve().parents[1]
HOY_BENCHMARK = date(2026, 11, 25)
SALIDA_POR_OMISION = RAIZ / "resultados"

TAMANOS_VORAZ = (20, 100, 500, 1000)
MS_FUERZA_BRUTA = (4, 6, 8, 10, 12, 14, 16, 18, 20)
SEMILLAS_VORAZ = (1, 2, 3, 4, 5)
SEMILLAS_FUERZA_BRUTA = (1, 2, 3)
CALENTAMIENTO_VORAZ = 3
REPETICIONES_VORAZ = 30
LIMITE_FB_S = 600.0

COLUMNAS = (
    "algoritmo",
    "n",
    "m",
    "mediana_ms",
    "p25_ms",
    "p75_ms",
    "pico_kib",
    "extrapolado",
    "cpu",
    "python",
)

# Paleta coherente con scripts/simular.py
COLOR_VORAZ, COLOR_FB = "#2a78d6", "#eb6834"
FONDO, TINTA, TINTA_2, REJILLA = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"


def obtener_ambiente() -> dict[str, str]:
    """Obtiene el modelo de CPU y versión de Python para el registro."""
    cpu = ""
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.is_file():
        for linea in cpuinfo.read_text(encoding="utf-8", errors="ignore").splitlines():
            if linea.lower().startswith("model name"):
                _, _, valor = linea.partition(":")
                cpu = valor.strip()
                break
    if not cpu:
        cpu = platform.processor() or platform.machine() or "desconocido"
    return {"cpu": cpu, "python": platform.python_version()}


def medir_tiempo(
    fn: Callable[[], Any],
    repeticiones: int = REPETICIONES_VORAZ,
    calentamiento: int = CALENTAMIENTO_VORAZ,
) -> list[float]:
    """Ejecuta ``calentamiento`` corridas y mide ``repeticiones`` veces en ms."""
    if repeticiones < 1:
        raise ValueError(f"repeticiones debe ser al menos 1, no {repeticiones}")
    for _ in range(calentamiento):
        fn()

    tiempos_ms: list[float] = []
    gc.disable()
    try:
        for _ in range(repeticiones):
            t0 = perf_counter_ns()
            fn()
            tiempos_ms.append((perf_counter_ns() - t0) / 1e6)
    finally:
        gc.enable()
    return tiempos_ms


def medir_memoria(fn: Callable[[], Any]) -> float:
    """Mide el pico de RAM asignada por Python en KiB mediante ``tracemalloc``."""
    gc.collect()
    tracemalloc.start()
    try:
        fn()
        _, pico = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return pico / 1024.0


def resumir_tiempos(muestras_ms: Sequence[float]) -> tuple[float, float, float]:
    """Devuelve ``(mediana, p25, p75)`` sobre una muestra de tiempos en ms."""
    if not muestras_ms:
        raise ValueError("muestras_ms no puede estar vacío")
    if len(muestras_ms) == 1:
        x = float(muestras_ms[0])
        return x, x, x
    p25, mediana, p75 = statistics.quantiles(muestras_ms, n=4)
    return mediana, p25, p75


def _generar_con_candidatas(
    generar_fn: GeneradorFn,
    n: int,
    m_objetivo: int,
    semilla_inicial: int,
    hoy: date,
):
    """Busca una semilla >= ``semilla_inicial`` con ``m_objetivo`` candidatas."""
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


def _repeticiones_fuerza_bruta(m: int) -> tuple[int, int, bool]:
    """Devuelve ``(calentamiento, repeticiones, medir_ram_todas_semillas)`` por ``m``."""
    if m <= 12:
        return 3, 30, True
    if m == 14:
        return 2, 10, True
    if m == 16:
        return 1, 3, True
    return 0, 1, False


def medir_voraz(
    generar_fn: GeneradorFn,
    hoy: date,
    ambiente: dict[str, str],
    tamanos: Sequence[int] = TAMANOS_VORAZ,
    semillas: Sequence[int] = SEMILLAS_VORAZ,
    calentamiento: int = CALENTAMIENTO_VORAZ,
    repeticiones: int = REPETICIONES_VORAZ,
) -> list[dict[str, str]]:
    """Mide tiempo y memoria del voraz agrupando todas las semillas por tamaño."""
    filas: list[dict[str, str]] = []
    for n in tamanos:
        m = max(10, n // 5)
        tiempos: list[float] = []
        memorias: list[float] = []
        for semilla in semillas:
            ingredientes, recetas = generar_fn(n, m, semilla, hoy, 0.2)

            def corrida(ings=ingredientes, recs=recetas) -> None:
                generar_propuestas(ings, recs, hoy)

            tiempos.extend(
                medir_tiempo(corrida, repeticiones=repeticiones, calentamiento=calentamiento)
            )
            memorias.append(medir_memoria(corrida))

        mediana, p25, p75 = resumir_tiempos(tiempos)
        pico = statistics.median(memorias)
        filas.append(
            {
                "algoritmo": "voraz",
                "n": str(n),
                "m": str(m),
                "mediana_ms": f"{mediana:.4f}",
                "p25_ms": f"{p25:.4f}",
                "p75_ms": f"{p75:.4f}",
                "pico_kib": f"{pico:.2f}",
                "extrapolado": "0",
                **ambiente,
            }
        )
    return filas


def medir_fuerza_bruta(
    generar_fn: GeneradorFn,
    hoy: date,
    ambiente: dict[str, str],
    ms: Sequence[int] = MS_FUERZA_BRUTA,
    semillas: Sequence[int] = SEMILLAS_FUERZA_BRUTA,
    repeticiones_override: int | None = None,
    calentamiento_override: int | None = None,
) -> list[dict[str, str]]:
    """Mide tiempo y memoria de fuerza bruta para ``m`` en ``ms``."""
    filas: list[dict[str, str]] = []
    siguiente_semilla = 1

    for m in ms:
        n = 3 * m
        cal_def, rep_def, ram_todas = _repeticiones_fuerza_bruta(m)
        calentamiento = cal_def if calentamiento_override is None else calentamiento_override
        repeticiones = rep_def if repeticiones_override is None else repeticiones_override

        tiempos: list[float] = []
        memorias: list[float] = []
        for idx, _ in enumerate(semillas):
            semilla, ingredientes, recetas = _generar_con_candidatas(
                generar_fn, n, m, siguiente_semilla, hoy
            )
            siguiente_semilla = semilla + 1

            def corrida(ings=ingredientes, recs=recetas) -> None:
                mejor_subconjunto(ings, recs, hoy, limite_s=LIMITE_FB_S)

            tiempos.extend(
                medir_tiempo(corrida, repeticiones=repeticiones, calentamiento=calentamiento)
            )
            if ram_todas or idx == 0:
                memorias.append(medir_memoria(corrida))

        mediana, p25, p75 = resumir_tiempos(tiempos)
        pico = statistics.median(memorias)
        filas.append(
            {
                "algoritmo": "fuerza_bruta",
                "n": str(n),
                "m": str(m),
                "mediana_ms": f"{mediana:.4f}",
                "p25_ms": f"{p25:.4f}",
                "p75_ms": f"{p75:.4f}",
                "pico_kib": f"{pico:.2f}",
                "extrapolado": "0",
                **ambiente,
            }
        )
    return filas


def extrapolar_fuerza_bruta(
    filas_fb: Sequence[dict[str, str]],
    pares_objetivo: Sequence[tuple[int, int]],
    ambiente: dict[str, str],
) -> list[dict[str, str]]:
    """Ajusta ``log2(mediana_ms) = a + b * m`` y extrapola a ``pares_objetivo``."""
    medidas = [f for f in filas_fb if f["extrapolado"] == "0"]
    grandes = [f for f in medidas if int(f["m"]) >= 10]
    puntos = grandes if len(grandes) >= 2 else medidas
    if len(puntos) < 2:
        raise ValueError("se necesitan al menos 2 puntos medidos para extrapolar fuerza bruta")

    ms = np.array([float(f["m"]) for f in puntos], dtype=float)
    tiempos = np.array([float(f["mediana_ms"]) for f in puntos], dtype=float)
    pendiente, intercepto = np.polyfit(ms, np.log2(tiempos), 1)

    max_medido = max(int(f["m"]) for f in medidas)
    filas_ext: list[dict[str, str]] = []
    for n, m in pares_objetivo:
        if m <= max_medido:
            continue
        t_est = float(2.0 ** (intercepto + pendiente * m))
        filas_ext.append(
            {
                "algoritmo": "fuerza_bruta",
                "n": str(n),
                "m": str(m),
                "mediana_ms": f"{t_est:.4e}",
                "p25_ms": "",
                "p75_ms": "",
                "pico_kib": "",
                "extrapolado": "1",
                **ambiente,
            }
        )
    return filas_ext


def escribir_csv(ruta: Path, filas: Sequence[dict[str, str]]) -> None:
    """Escribe las mediciones en ``ruta`` con formato UTF-8."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=list(COLUMNAS), lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(filas)


def leer_csv(ruta: Path) -> list[dict[str, str]]:
    """Lee ``benchmark.csv`` desde ``ruta``."""
    with open(ruta, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _pyplot():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.size": 10,
            "axes.edgecolor": REJILLA,
            "axes.labelcolor": TINTA_2,
            "xtick.color": TINTA_2,
            "ytick.color": TINTA_2,
            "text.color": TINTA,
            "svg.hashsalt": "menucero",
        }
    )
    return plt


def _estilo(eje) -> None:
    eje.set_facecolor(FONDO)
    eje.grid(True, which="major", color=REJILLA, linewidth=0.8, zorder=0)
    eje.spines[["top", "right"]].set_visible(False)
    eje.tick_params(axis="both", length=3)


def graficar(filas: Sequence[dict[str, str]], salida: Path) -> list[Path]:
    """Genera las tres gráficas de rendimiento en ``salida``."""
    plt = _pyplot()
    salida.mkdir(parents=True, exist_ok=True)
    rutas: list[Path] = []

    voraz = sorted(
        (f for f in filas if f["algoritmo"] == "voraz" and f["extrapolado"] == "0"),
        key=lambda f: int(f["n"]),
    )
    fb_medido = sorted(
        (f for f in filas if f["algoritmo"] == "fuerza_bruta" and f["extrapolado"] == "0"),
        key=lambda f: int(f["m"]),
    )
    fb_ext = sorted(
        (f for f in filas if f["algoritmo"] == "fuerza_bruta" and f["extrapolado"] == "1"),
        key=lambda f: int(f["m"]),
    )

    # 1. Tiempo del voraz vs n (escala log-log) con curva c · n log n de referencia.
    ns = [int(f["n"]) for f in voraz]
    meds = [float(f["mediana_ms"]) for f in voraz]
    p25s = [float(f["p25_ms"]) for f in voraz]
    p75s = [float(f["p75_ms"]) for f in voraz]
    c_ref = meds[0] / (ns[0] * math.log2(ns[0]))
    ref_y = [c_ref * n * math.log2(n) for n in ns]

    fig, eje = plt.subplots(figsize=(6.4, 4.2))
    fig.patch.set_facecolor(FONDO)
    _estilo(eje)
    eje.fill_between(ns, p25s, p75s, color=COLOR_VORAZ, alpha=0.18, label="Banda p25–p75", zorder=2)
    eje.plot(
        ns, meds, marker="o", linewidth=2.0, color=COLOR_VORAZ, label="Voraz (mediana)", zorder=3
    )
    eje.plot(
        ns,
        ref_y,
        linestyle="--",
        linewidth=1.5,
        color=TINTA_2,
        label=r"Referencia $c \cdot n \log_2 n$",
        zorder=2,
    )
    eje.set_xscale("log")
    eje.set_yscale("log")
    eje.set_xticks(ns, [str(n) for n in ns])
    eje.set_xlabel("Ingredientes (n)")
    eje.set_ylabel("Tiempo (ms)")
    eje.legend(frameon=False, loc="upper left")
    fig.suptitle(
        "El tiempo del voraz crece casi linealmente con el inventario",
        x=0.02,
        ha="left",
        fontsize=11.5,
        color=TINTA,
    )
    fig.text(
        0.02,
        0.01,
        "Fuente: resultados/benchmark.csv (5 semillas × 30 repeticiones, escala log-log).",
        fontsize=8,
        color=TINTA_2,
    )
    fig.tight_layout(rect=(0, 0.04, 1, 0.94))
    ruta_t = salida / "tiempo_vs_n.png"
    fig.savefig(ruta_t, dpi=150, facecolor=FONDO, bbox_inches="tight", metadata={"Software": None})
    plt.close(fig)
    rutas.append(ruta_t)

    # 2. Pico de RAM del voraz vs n.
    kibs = [float(f["pico_kib"]) for f in voraz]
    fig, eje = plt.subplots(figsize=(6.4, 4.2))
    fig.patch.set_facecolor(FONDO)
    _estilo(eje)
    eje.plot(ns, kibs, marker="s", linewidth=2.0, color=COLOR_VORAZ, zorder=3)
    for n_val, kib_val in zip(ns, kibs, strict=True):
        eje.annotate(
            f"{kib_val:.0f}",
            (n_val, kib_val),
            textcoords="offset points",
            xytext=(0, 7),
            ha="center",
            fontsize=8,
            color=TINTA_2,
        )
    eje.set_xticks(ns, [str(n) for n in ns])
    eje.set_ylim(0, max(kibs) * 1.18)
    eje.set_xlabel("Ingredientes (n)")
    eje.set_ylabel("Pico de RAM (KiB)")
    fig.suptitle(
        "El pico de memoria del voraz crece linealmente (O(n + m))",
        x=0.02,
        ha="left",
        fontsize=11.5,
        color=TINTA,
    )
    fig.text(
        0.02,
        0.01,
        "Fuente: resultados/benchmark.csv (mediana del pico con tracemalloc por separado).",
        fontsize=8,
        color=TINTA_2,
    )
    fig.tight_layout(rect=(0, 0.04, 1, 0.94))
    ruta_ram = salida / "ram_vs_n.png"
    fig.savefig(
        ruta_ram, dpi=150, facecolor=FONDO, bbox_inches="tight", metadata={"Software": None}
    )
    plt.close(fig)
    rutas.append(ruta_ram)

    # 3. Voraz vs fuerza bruta por número de recetas (escala logarítmica).
    ms_v = [int(f["m"]) for f in voraz]
    ts_v = [float(f["mediana_ms"]) for f in voraz]
    ms_fb = [int(f["m"]) for f in fb_medido]
    ts_fb = [float(f["mediana_ms"]) for f in fb_medido]

    fig, eje = plt.subplots(figsize=(6.4, 4.2))
    fig.patch.set_facecolor(FONDO)
    _estilo(eje)
    eje.plot(ms_v, ts_v, marker="o", linewidth=2.0, color=COLOR_VORAZ, label="Voraz", zorder=3)
    eje.plot(
        ms_fb,
        ts_fb,
        marker="^",
        linewidth=2.0,
        color=COLOR_FB,
        label="Fuerza bruta (medido)",
        zorder=3,
    )
    if fb_ext:
        ms_ex = [ms_fb[-1], *(int(f["m"]) for f in fb_ext)]
        ts_ex = [ts_fb[-1], *(float(f["mediana_ms"]) for f in fb_ext)]
        eje.plot(
            ms_ex,
            ts_ex,
            linestyle="--",
            marker="^",
            linewidth=1.5,
            color=COLOR_FB,
            alpha=0.75,
            label="Fuerza bruta (extrapolado)",
            zorder=2,
        )
    eje.set_yscale("log")
    eje.set_xlabel("Recetas (m)")
    eje.set_ylabel("Tiempo (ms, escala log)")
    eje.legend(frameon=False, loc="upper left")
    fig.suptitle(
        "La fuerza bruta se duplica con cada receta; el voraz permanece en ms",
        x=0.02,
        ha="left",
        fontsize=11.5,
        color=TINTA,
    )
    fig.text(
        0.02,
        0.01,
        "Fuente: resultados/benchmark.csv (extrapolación log-lineal desde m >= 10).",
        fontsize=8,
        color=TINTA_2,
    )
    fig.tight_layout(rect=(0, 0.04, 1, 0.94))
    ruta_cmp = salida / "voraz_vs_fuerza_bruta.png"
    fig.savefig(
        ruta_cmp, dpi=150, facecolor=FONDO, bbox_inches="tight", metadata={"Software": None}
    )
    plt.close(fig)
    rutas.append(ruta_cmp)

    return rutas


def correr_benchmark(
    hoy: date = HOY_BENCHMARK,
    generar_fn: GeneradorFn | None = None,
    tamanos_voraz: Sequence[int] = TAMANOS_VORAZ,
    semillas_voraz: Sequence[int] = SEMILLAS_VORAZ,
    ms_fb: Sequence[int] = MS_FUERZA_BRUTA,
    semillas_fb: Sequence[int] = SEMILLAS_FUERZA_BRUTA,
) -> list[dict[str, str]]:
    """Ejecuta el benchmark completo y devuelve todas las filas listas para CSV."""
    gen = obtener_generador() if generar_fn is None else generar_fn
    ambiente = obtener_ambiente()

    filas_voraz = medir_voraz(
        gen,
        hoy=hoy,
        ambiente=ambiente,
        tamanos=tamanos_voraz,
        semillas=semillas_voraz,
    )
    filas_fb = medir_fuerza_bruta(
        gen,
        hoy=hoy,
        ambiente=ambiente,
        ms=ms_fb,
        semillas=semillas_fb,
    )
    pares_grandes = [(int(f["n"]), int(f["m"])) for f in filas_voraz]
    filas_ext = extrapolar_fuerza_bruta(filas_fb, pares_grandes, ambiente)
    return [*filas_voraz, *filas_fb, *filas_ext]


def resumir_texto(filas: Sequence[dict[str, str]]) -> str:
    """Devuelve un resumen legible por consola de los resultados del benchmark."""
    voraz_max = max(
        (f for f in filas if f["algoritmo"] == "voraz" and f["extrapolado"] == "0"),
        key=lambda f: int(f["n"]),
    )
    fb_max = max(
        (f for f in filas if f["algoritmo"] == "fuerza_bruta" and f["extrapolado"] == "0"),
        key=lambda f: int(f["m"]),
    )
    lineas = [
        f"Benchmark ({voraz_max['cpu']}, Python {voraz_max['python']})",
        f"  Voraz (n={voraz_max['n']}, m={voraz_max['m']}): "
        f"{voraz_max['mediana_ms']} ms, {voraz_max['pico_kib']} KiB",
        f"  Fuerza bruta medida (m={fb_max['m']}, n={fb_max['n']}): "
        f"{fb_max['mediana_ms']} ms, {fb_max['pico_kib']} KiB",
    ]
    ext = [f for f in filas if f["algoritmo"] == "fuerza_bruta" and f["extrapolado"] == "1"]
    if ext:
        lejos = max(ext, key=lambda f: int(f["m"]))
        anios = float(lejos["mediana_ms"]) / 1000.0 / (365.25 * 86_400.0)
        lineas.append(
            f"  Extrapolación (m={lejos['m']}): {lejos['mediana_ms']} ms (~{anios:.2e} años)"
        )
    return "\n".join(lineas)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--hoy",
        type=date.fromisoformat,
        default=HOY_BENCHMARK,
        help=f"fecha de referencia AAAA-MM-DD (por omisión {HOY_BENCHMARK})",
    )
    parser.add_argument(
        "--salida",
        type=Path,
        default=SALIDA_POR_OMISION,
        help=f"carpeta donde escribir benchmark.csv y gráficas (por omisión {SALIDA_POR_OMISION})",
    )
    parser.add_argument(
        "--sin-graficas",
        action="store_true",
        help="ejecuta las mediciones y guarda solo benchmark.csv",
    )
    parser.add_argument(
        "--solo-graficas",
        action="store_true",
        help="genera las 3 gráficas leyendo un benchmark.csv existente en --salida",
    )
    args = parser.parse_args(argv)

    csv_ruta = args.salida / "benchmark.csv"
    if args.solo_graficas:
        filas = leer_csv(csv_ruta)
        graficar(filas, args.salida)
        print(resumir_texto(filas))
        return

    filas = correr_benchmark(hoy=args.hoy)
    escribir_csv(csv_ruta, filas)
    if not args.sin_graficas:
        graficar(filas, args.salida)
    print(resumir_texto(filas))


if __name__ == "__main__":
    main()

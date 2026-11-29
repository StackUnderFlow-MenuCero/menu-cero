"""Pruebas del script de benchmark de tiempo y RAM (#27)."""

import csv

import pytest

import benchmark
import generador_temp


def _leer_csv(ruta):
    with open(ruta, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_medir_tiempo_restaura_gc_y_calcula_cuartiles():
    import gc

    was_enabled = gc.isenabled()
    gc.enable()
    try:
        muestras = benchmark.medir_tiempo(lambda: sum(range(100)), repeticiones=6, calentamiento=2)
        assert len(muestras) == 6
        assert all(t >= 0.0 for t in muestras)
        assert gc.isenabled()

        mediana, p25, p75 = benchmark.resumir_tiempos(muestras)
        assert p25 <= mediana <= p75
    finally:
        if not was_enabled:
            gc.disable()


def test_medir_memoria_devuelve_kib_y_detiene_tracemalloc():
    import tracemalloc

    assert not tracemalloc.is_tracing()
    pico = benchmark.medir_memoria(lambda: [i for i in range(5_000)])
    assert pico > 0.0
    assert not tracemalloc.is_tracing()


def test_extrapolacion_recupera_crecimiento_exponencial():
    ambiente = {"cpu": "CPU prueba", "python": "3.13.0"}
    filas_fb = [
        {
            "algoritmo": "fuerza_bruta",
            "n": str(3 * m),
            "m": str(m),
            "mediana_ms": f"{0.01 * (2**m):.4f}",
            "p25_ms": "0.0",
            "p75_ms": "0.0",
            "pico_kib": "20.0",
            "extrapolado": "0",
            **ambiente,
        }
        for m in (4, 8, 10, 12, 14)
    ]

    ext = benchmark.extrapolar_fuerza_bruta(filas_fb, [(100, 14), (500, 20)], ambiente)
    assert len(ext) == 1  # m=14 no supera max_medido=14
    assert ext[0]["m"] == "20"
    assert ext[0]["extrapolado"] == "1"
    assert ext[0]["p25_ms"] == "" and ext[0]["p75_ms"] == "" and ext[0]["pico_kib"] == ""
    assert float(ext[0]["mediana_ms"]) == pytest.approx(0.01 * (2**20), rel=1e-3)


def test_benchmark_completo_en_escala_reducida_genera_csv_y_graficas(tmp_path):
    ambiente = benchmark.obtener_ambiente()
    gen = generador_temp.obtener_generador()

    filas_v = benchmark.medir_voraz(
        gen,
        hoy=benchmark.HOY_BENCHMARK,
        ambiente=ambiente,
        tamanos=(20, 40, 80),
        semillas=(1, 2),
        calentamiento=1,
        repeticiones=4,
    )
    filas_fb = benchmark.medir_fuerza_bruta(
        gen,
        hoy=benchmark.HOY_BENCHMARK,
        ambiente=ambiente,
        ms=(4, 6, 8, 10),
        semillas=(1, 2),
        calentamiento_override=1,
        repeticiones_override=3,
    )
    pares = [(int(f["n"]), int(f["m"])) for f in filas_v]
    filas_ext = benchmark.extrapolar_fuerza_bruta(filas_fb, pares, ambiente)
    filas = [*filas_v, *filas_fb, *filas_ext]

    csv_ruta = tmp_path / "benchmark.csv"
    benchmark.escribir_csv(csv_ruta, filas)
    leidas = _leer_csv(csv_ruta)
    assert tuple(leidas[0]) == benchmark.COLUMNAS
    assert any(f["algoritmo"] == "voraz" and f["extrapolado"] == "0" for f in leidas)
    assert any(f["algoritmo"] == "fuerza_bruta" and f["extrapolado"] == "0" for f in leidas)
    assert any(f["algoritmo"] == "fuerza_bruta" and f["extrapolado"] == "1" for f in leidas)

    benchmark.main(["--solo-graficas", "--salida", str(tmp_path)])
    for nombre in ("tiempo_vs_n.png", "ram_vs_n.png", "voraz_vs_fuerza_bruta.png"):
        ruta = tmp_path / nombre
        assert ruta.is_file()
        assert ruta.stat().st_size > 5_000

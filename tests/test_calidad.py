"""Pruebas del script de comparación de calidad voraz vs fuerza bruta (#24)."""

import csv

import pytest

import calidad


def _leer_csv(ruta):
    with open(ruta, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_calidad_genera_csv_con_esquema_e_invariantes(tmp_path):
    salida = tmp_path / "calidad.csv"
    calidad.main(["--instancias", "9", "--salida", str(salida)])

    filas = _leer_csv(salida)
    assert len(filas) == 9
    assert tuple(filas[0]) == calidad.COLUMNAS

    ms = [int(f["m"]) for f in filas]
    assert ms == list(range(6, 15))
    semillas = [int(f["semilla"]) for f in filas]
    assert len(set(semillas)) == 9

    for idx, fila in enumerate(filas, start=1):
        assert int(fila["instancia"]) == idx
        assert int(fila["n"]) == 3 * int(fila["m"])
        voraz = float(fila["valor_voraz"])
        optimo = float(fila["valor_optimo"])
        assert 0.0 <= voraz <= optimo + 1e-6
        assert float(fila["tiempo_voraz_ms"]) >= 0.0
        assert float(fila["tiempo_fuerza_bruta_ms"]) >= 0.0


def test_calidad_reproduce_mismos_valores_y_semillas(tmp_path):
    uno = tmp_path / "uno.csv"
    dos = tmp_path / "dos.csv"
    calidad.main(["--instancias", "4", "--salida", str(uno)])
    calidad.main(["--instancias", "4", "--salida", str(dos)])

    filas_uno = _leer_csv(uno)
    filas_dos = _leer_csv(dos)
    columnas_deterministas = ("instancia", "semilla", "n", "m", "valor_voraz", "valor_optimo")
    assert [{c: f[c] for c in columnas_deterministas} for f in filas_uno] == [
        {c: f[c] for c in columnas_deterministas} for f in filas_dos
    ]


def test_calidad_rechaza_instancias_invalidas():
    with pytest.raises(ValueError, match="al menos 1"):
        calidad.correr(n_instancias=0)

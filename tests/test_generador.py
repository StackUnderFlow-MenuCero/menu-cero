"""Pruebas del generador de datos sintéticos parametrizable (issue #17)."""

import csv
import re
from collections import Counter
from datetime import date

import pytest

from menucero import generador
from menucero.prioridad import kg_en_riesgo
from menucero.voraz import generar_menu

HOY = date(2026, 11, 25)
ID_VALIDO = re.compile(r"[A-Za-z0-9_-]+")
RANGO_COSTO_POR_CATEGORIA = {c.nombre: (c.costo_min, c.costo_max) for c in generador.CATEGORIAS}
COLUMNAS = {
    "inventario.csv": ["ingrediente_id", "nombre", "cantidad_kg", "fecha_caducidad", "costo_kg"],
    "recetas.csv": ["receta_id", "platillo", "tipo", "ingrediente_id", "kg_por_porcion"],
    "demanda.csv": ["receta_id", "demanda_fija", "demanda_menu_dia"],
}


def _leer_csv(carpeta, nombre: str) -> list[dict[str, str]]:
    with open(carpeta / nombre, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _encabezado(carpeta, nombre: str) -> list[str]:
    with open(carpeta / nombre, encoding="utf-8", newline="") as f:
        return next(csv.reader(f))


def test_misma_semilla_reproducible_y_distinta_semilla_cambia():
    uno = generador.generar(40, 10, 1, HOY)
    dos = generador.generar(40, 10, 1, HOY)
    tres = generador.generar(40, 10, 2, HOY)
    assert uno == dos
    assert uno != tres


@pytest.mark.parametrize(
    ("n", "esperado"),
    [(5, 10), (20, 10), (100, 20), (500, 100), (1000, 200)],
)
def test_recetas_por_omision_tamanos_benchmark(n, esperado):
    assert generador.recetas_por_omision(n) == esperado


@pytest.mark.parametrize("n", generador.TAMANOS_BENCHMARK)
def test_tamanos_benchmark_cumplen_rangos_y_cobertura(n):
    m = generador.recetas_por_omision(n)
    ingredientes, recetas = generador.generar(n, m, semilla=1, hoy=HOY, fraccion_por_vencer=0.2)

    assert len(ingredientes) == n
    assert len(recetas) == m

    dias = [(ing.fecha_caducidad - HOY).days for ing in ingredientes]
    assert sum(d <= 1 for d in dias) == round(n * 0.2)
    assert all(0 <= d <= 14 for d in dias)

    for ing in ingredientes:
        assert ID_VALIDO.fullmatch(ing.id)
        assert ing.cantidad_kg > 0
        categoria = ing.nombre.rsplit(" ", 1)[0]
        costo_min, costo_max = RANGO_COSTO_POR_CATEGORIA[categoria]
        assert costo_min <= ing.costo_kg <= costo_max

    cubiertos: set[str] = set()
    assert any(r.tipo == "fijo" for r in recetas)
    for rec in recetas:
        assert ID_VALIDO.fullmatch(rec.id)
        assert 3 <= len(rec.ingredientes) <= 8
        assert all(0.02 <= kg <= 0.25 for kg in rec.ingredientes.values())
        if rec.tipo == "secundaria":
            assert rec.demanda_fija == 0
        cubiertos.update(rec.ingredientes)

    assert cubiertos == {ing.id for ing in ingredientes}

    riesgos = kg_en_riesgo(ingredientes, recetas, HOY)
    assert any(kg > 0 for kg in riesgos.values())
    assert any(kg == 0 for kg in riesgos.values())


def test_instancia_generada_es_compatible_con_el_voraz():
    ingredientes, recetas = generador.generar(100, 20, semilla=1, hoy=HOY)
    menu = generar_menu(ingredientes, recetas, HOY)
    assert menu.valor >= 0.0
    assert menu.total_porciones >= 0


def test_cobertura_sin_rebasar_ocho_ingredientes_cuando_es_factible():
    ingredientes, recetas = generador.generar(75, 10, semilla=7, hoy=HOY)
    cubiertos = {ing_id for rec in recetas for ing_id in rec.ingredientes}
    assert cubiertos == {ing.id for ing in ingredientes}
    assert all(3 <= len(rec.ingredientes) <= 8 for rec in recetas)


def test_rechaza_parametros_invalidos():
    with pytest.raises(ValueError, match="n_ingredientes"):
        generador.generar(0, 10, 1, HOY)
    with pytest.raises(ValueError, match="n_ingredientes"):
        generador.recetas_por_omision(0)
    with pytest.raises(ValueError, match="m_recetas"):
        generador.generar(20, 0, 1, HOY)
    with pytest.raises(ValueError, match="fraccion_por_vencer"):
        generador.generar(20, 10, 1, HOY, fraccion_por_vencer=-0.1)
    with pytest.raises(ValueError, match="fraccion_por_vencer"):
        generador.generar(20, 10, 1, HOY, fraccion_por_vencer=1.2)


def test_escribir_csv_cumple_contrato_de_datos_md(tmp_path):
    ingredientes, recetas = generador.generar(100, 20, semilla=1, hoy=HOY)
    salida_a = tmp_path / "a"
    salida_b = tmp_path / "b"
    generador.escribir_csv(ingredientes, recetas, salida_a)
    generador.escribir_csv(ingredientes, recetas, salida_b)

    for nombre, cols in COLUMNAS.items():
        assert _encabezado(salida_a, nombre) == cols
        assert (salida_a / nombre).read_bytes() == (salida_b / nombre).read_bytes()

    inv = _leer_csv(salida_a, "inventario.csv")
    recs = _leer_csv(salida_a, "recetas.csv")
    dem = _leer_csv(salida_a, "demanda.csv")

    ids_inv = [f["ingrediente_id"] for f in inv]
    assert len(ids_inv) == len(set(ids_inv)) == 100
    for fila in inv:
        assert ID_VALIDO.fullmatch(fila["ingrediente_id"])
        assert fila["nombre"]
        assert float(fila["cantidad_kg"]) > 0
        assert float(fila["costo_kg"]) > 0
        dias = (date.fromisoformat(fila["fecha_caducidad"]) - HOY).days
        assert 0 <= dias <= 14

    pares = Counter((f["receta_id"], f["ingrediente_id"]) for f in recs)
    assert max(pares.values()) == 1
    meta_recetas: dict[str, tuple[str, str]] = {}
    for fila in recs:
        rid = fila["receta_id"]
        assert ID_VALIDO.fullmatch(rid)
        assert fila["tipo"] in ("fijo", "secundaria")
        assert fila["ingrediente_id"] in set(ids_inv)
        kg = float(fila["kg_por_porcion"])
        assert 0 < kg <= 1
        actual = (fila["platillo"], fila["tipo"])
        assert meta_recetas.setdefault(rid, actual) == actual

    ids_dem = [f["receta_id"] for f in dem]
    assert len(ids_dem) == len(set(ids_dem)) == 20
    assert set(ids_dem) == set(meta_recetas)
    for fila in dem:
        fija = int(fila["demanda_fija"])
        menu = int(fila["demanda_menu_dia"])
        assert fija >= 0 and menu >= 0
        if meta_recetas[fila["receta_id"]][1] == "secundaria":
            assert fija == 0


def test_cli_menucero_generar_escribe_archivos_y_usa_m_por_omision(tmp_path, capsys):
    destino = tmp_path / "sintetico" / "n100"
    generador.main(["--n", "100", "--semilla", "1", "--salida", str(destino)])

    salida_texto = capsys.readouterr().out
    assert "n=100" in salida_texto and "m=20" in salida_texto
    assert len(_leer_csv(destino, "inventario.csv")) == 100
    assert len(_leer_csv(destino, "demanda.csv")) == 20
    assert (destino / "recetas.csv").is_file()

"""Pruebas de búsqueda exacta por fuerza bruta (issue #24)."""

import ast
import random
from datetime import date, timedelta
from pathlib import Path

import pytest

from menucero.fuerza_bruta import MAX_RECETAS, mejor_subconjunto
from menucero.modelos import Ingrediente, Receta
from menucero.voraz import generar_menu


def test_ejemplo_de_referencia(ingredientes, recetas, hoy):
    fb = mejor_subconjunto(ingredientes, recetas, hoy)

    assert fb.variante == "fuerza_bruta"
    assert fb.porciones == {"REC01": 12, "REC03": 10, "REC07": 10}
    assert fb.valor == pytest.approx(1.51667, abs=1e-5)
    assert fb.tiempo_ms >= 0.0


def test_instancia_manual_3_recetas_calculado_a_mano(hoy):
    # ING01: 1.0 kg (vence hoy -> p = 1.0, sin reserva -> riesgo = 1.0 kg)
    # ING02: 0.5 kg (vence mañana -> p = 0.5, sin reserva -> riesgo = 0.5 kg)
    # REC01 (fijo, M=4): 0.20 ING01 -> máx 4 porciones = 0.80 kg de ING01 (V = 0.80)
    # REC02 (fijo, M=2): 0.10 ING01 + 0.25 ING02 -> 2 porciones = 0.20 ING01 + 0.50 ING02 (V = 0.45)
    # REC03 (secundaria, M=3): 0.20 ING02 -> no suma si REC02 ya cubrió ING02
    # Óptimo: REC01 (4) + REC02 (2) = 1.00 ING01 (1.0) + 0.50 ING02 (0.25) -> V = 1.25
    ingredientes = [
        Ingrediente("ING01", "Crema", 1.0, hoy, 70.0),
        Ingrediente("ING02", "Champiñones", 0.5, hoy + timedelta(days=1), 95.0),
    ]
    recetas = [
        Receta("REC01", "Salsa crema", "fijo", {"ING01": 0.20}, demanda_menu_dia=4),
        Receta("REC02", "Pollo hongos", "fijo", {"ING01": 0.10, "ING02": 0.25}, demanda_menu_dia=2),
        Receta("REC03", "Crema hongos", "secundaria", {"ING02": 0.20}, demanda_menu_dia=3),
    ]

    fb = mejor_subconjunto(ingredientes, recetas, hoy)
    assert fb.porciones == {"REC01": 4, "REC02": 2}
    assert fb.valor == pytest.approx(1.25)


def test_instancia_manual_4_recetas_supera_al_voraz(hoy):
    # Caso donde el voraz se queda en un óptimo local inferior:
    # - ING01 (d=0, p=1.0): 0.10 kg en riesgo, 0.10 kg disponibles.
    # - ING02 (d=1, p=0.5): 1.00 kg en riesgo, 1.00 kg disponibles.
    # - ING03 (d=1, p=0.5): 0.20 kg, reserva 0.10/día (REC00 fija) -> riesgo 0, disponible 0.10.
    # Candidatas (3):
    # - REC01 (fijo, M=1): usa ING01 (0.10) e ING03 (0.10) -> V = 0.10
    # - REC02 (fijo, M=1): usa ING02 (1.00) e ING03 (0.10) -> V = 0.50
    # - REC03 (secundaria, M=1): usa ING01 (0.10)          -> V = 0.10
    # El voraz atiende primero a ING01 (p=1.0) con REC01 y agota ING03 (V = 0.10).
    # Fuerza bruta excluye REC01 y elige {REC02, REC03}: cubre ambos -> V = 0.60.
    ingredientes = [
        Ingrediente("ING01", "Crema", 0.10, hoy, 70.0),
        Ingrediente("ING02", "Champiñones", 1.00, hoy + timedelta(days=1), 95.0),
        Ingrediente("ING03", "Tortilla", 0.20, hoy + timedelta(days=1), 25.0),
    ]
    recetas = [
        Receta("REC00", "Base fija", "fijo", {"ING03": 0.10}, demanda_fija=1, demanda_menu_dia=0),
        Receta("REC01", "Taco crema", "fijo", {"ING01": 0.10, "ING03": 0.10}, demanda_menu_dia=1),
        Receta("REC02", "Taco hongos", "fijo", {"ING02": 1.00, "ING03": 0.10}, demanda_menu_dia=1),
        Receta("REC03", "Crema sola", "secundaria", {"ING01": 0.10}, demanda_menu_dia=1),
    ]

    voraz = generar_menu(ingredientes, recetas, hoy, variante="base")
    fb = mejor_subconjunto(ingredientes, recetas, hoy)

    assert voraz.porciones == {"REC01": 1}
    assert voraz.valor == pytest.approx(0.10)
    assert fb.porciones == {"REC02": 1, "REC03": 1}
    assert fb.valor == pytest.approx(0.60)
    assert fb.valor > voraz.valor


def test_sin_candidatas_devuelve_menu_vacio(hoy):
    ingredientes = [Ingrediente("ING01", "Crema", 2.0, hoy, 70.0)]
    recetas = [
        Receta("REC01", "Solo fija", "fijo", {"ING01": 0.10}, demanda_fija=1, demanda_menu_dia=0)
    ]

    fb = mejor_subconjunto(ingredientes, recetas, hoy)
    assert fb.porciones == {}
    assert fb.valor == 0.0


@pytest.mark.parametrize("semilla", range(15))
def test_nunca_peor_que_el_voraz(semilla: int, hoy: date):
    rng = random.Random(semilla)
    n_ing = 12
    m_rec = 4 + (semilla % 5)  # 4..8 recetas candidatas
    ids_ing = [f"ING{i + 1:02d}" for i in range(n_ing)]
    ingredientes = [
        Ingrediente(
            id=ing_id,
            nombre=f"Ingrediente {ing_id}",
            cantidad_kg=round(rng.uniform(0.5, 8.0), 2),
            fecha_caducidad=hoy + timedelta(days=rng.randint(0, 8)),
            costo_kg=round(rng.uniform(25.0, 180.0), 2),
        )
        for ing_id in ids_ing
    ]
    recetas = [
        Receta(
            id=f"REC{j + 1:02d}",
            platillo=f"Platillo {j + 1}",
            tipo="fijo" if rng.random() < 0.7 else "secundaria",
            ingredientes={i: round(rng.uniform(0.03, 0.25), 3) for i in rng.sample(ids_ing, 3)},
            demanda_fija=rng.randint(0, 6) if j == 0 else 0,
            demanda_menu_dia=rng.randint(1, 10),
        )
        for j in range(m_rec)
    ]

    fb = mejor_subconjunto(ingredientes, recetas, hoy)
    voraz = generar_menu(ingredientes, recetas, hoy, variante="base")
    assert fb.valor >= voraz.valor - 1e-9


def test_rechaza_mas_de_max_recetas(hoy):
    ingredientes = [Ingrediente("ING01", "Crema", 10.0, hoy, 70.0)]
    recetas = [
        Receta(f"REC{j:02d}", f"Platillo {j}", "fijo", {"ING01": 0.1}, demanda_menu_dia=1)
        for j in range(MAX_RECETAS + 1)
    ]

    with pytest.raises(ValueError, match="no es viable"):
        mejor_subconjunto(ingredientes, recetas, hoy)


def test_aborta_cuando_supera_limite_de_tiempo(ingredientes, recetas, hoy):
    with pytest.raises(TimeoutError, match="superó el límite"):
        mejor_subconjunto(ingredientes, recetas, hoy, limite_s=0.0)


def test_fuerza_bruta_no_usa_pandas_streamlit_ni_fecha_del_sistema():
    ruta = Path(__file__).resolve().parents[1] / "src" / "menucero" / "fuerza_bruta.py"
    codigo = ruta.read_text(encoding="utf-8")
    arbol = ast.parse(codigo)
    importados: set[str] = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            importados.update(alias.name.split(".")[0] for alias in nodo.names)
        elif isinstance(nodo, ast.ImportFrom) and nodo.module:
            importados.add(nodo.module.split(".")[0])
    assert "pandas" not in importados
    assert "streamlit" not in importados
    assert "today(" not in codigo
    assert "now(" not in codigo

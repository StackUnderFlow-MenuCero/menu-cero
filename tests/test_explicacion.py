"""Pruebas del voraz paso a paso (src/menucero/explicacion.py).

Lo importante: la explicación tiene que llegar exactamente al mismo menú que
``generar_menu``. Si el voraz cambia y la explicación ya no lo sigue, fallan.
"""

import json
from datetime import date, timedelta
from pathlib import Path

import pytest

import simular
from menucero import generador
from menucero.explicacion import explicar
from menucero.modelos import Ingrediente, Receta
from menucero.voraz import EPS, generar_menu, preparar

HOY = date(2026, 11, 25)
RAIZ = Path(__file__).resolve().parents[1]
CARPETAS = [RAIZ / "data" / "demo", *sorted((RAIZ / "data" / "escenarios").iterdir())]


def instancias():
    for n, m in ((6, 4), (12, 6), (20, 10), (40, 10), (60, 14), (100, 20)):
        for semilla in range(12):
            yield generador.generar(n, m, semilla, HOY)
    for carpeta in CARPETAS:
        if (carpeta / "inventario.csv").is_file():
            yield simular.leer_escenario(carpeta, HOY)


@pytest.mark.parametrize("instancia", list(instancias()))
def test_llega_al_mismo_menu_que_el_voraz(instancia):
    ingredientes, recetas = instancia
    menu = generar_menu(ingredientes, recetas, HOY)
    e = explicar(ingredientes, recetas, HOY)
    assert e["porciones"] == menu.porciones
    assert e["valor"] == pytest.approx(menu.valor, abs=1e-4)


@pytest.mark.parametrize("instancia", list(instancias())[::7])
def test_cada_paso_es_coherente(instancia):
    ingredientes, recetas = instancia
    estado = preparar(ingredientes, recetas, HOY)
    e = explicar(ingredientes, recetas, HOY)
    json.dumps(e)  # el navegador lo recibe en JSON

    # Paso 1 y 2: prioridades, riesgo y la lista L del voraz.
    filas = {f["id"]: f for f in e["ingredientes"]}
    for i, p in estado.p.items():
        assert filas[i]["p"] == pytest.approx(p, abs=1e-4)
        assert filas[i]["riesgo"] == pytest.approx(estado.riesgo[i], abs=1e-4)
    assert e["orden"] == estado.orden
    assert set(e["orden"]) <= set(e["por_prioridad"])
    assert [i for i in e["por_prioridad"] if filas[i]["riesgo"] > EPS] == e["orden"]

    # Paso 3: solo las viables tienen puntaje, y cada candidata lo es.
    recetas_e = {r["id"]: r for r in e["recetas"]}
    for r in recetas_e.values():
        assert (r["puntaje"] is None) == (not r["viable"]) == (r["motivo"] is not None)
    for tipo, mapa in e["candidatas"].items():
        for ing_id, ids in mapa.items():
            assert ing_id in e["orden"]
            puntajes = [recetas_e[j]["puntaje"] for j in ids]
            assert puntajes == sorted(puntajes, reverse=True)
            assert all(recetas_e[j]["tipo"] == tipo and recetas_e[j]["viable"] for j in ids)

    # Paso 4: cada decisión respeta sus tres topes y las porciones suman el menú.
    total: dict[str, int] = {}
    for ev in e["eventos"]:
        if ev["tipo"] != "decision":
            continue
        topes = (ev["tope_demanda"], ev["tope_stock"], ev["necesarias"])
        assert ev["porciones"] == max(0, min(topes))
        assert ev["despues"] <= ev["pendiente"] + 1e-9
        if ev["porciones"]:
            total[ev["receta"]] = total.get(ev["receta"], 0) + ev["porciones"]
            assert ev["total"] == total[ev["receta"]]
    assert total == e["porciones"]


def test_explica_por_que_una_receta_no_entra():
    hoy = HOY
    ings = [
        Ingrediente("jit", "Jitomate", 5.0, hoy, 20.0),
        Ingrediente("que", "Queso", 0.05, hoy + timedelta(days=5), 100.0),
    ]
    recs = [
        Receta("R1", "Ensalada", "secundaria", {"jit": 0.2}, 0, 10),
        Receta("R2", "Pizza", "secundaria", {"jit": 0.1, "que": 0.2}, 0, 10),
        Receta("R3", "Sopa", "fijo", {"jit": 0.3}, 4, 0),
        Receta("R4", "Tacos", "secundaria", {"tor": 0.1}, 0, 5),
    ]
    e = explicar(ings, recs, hoy)
    motivo = {r["id"]: r["motivo"] for r in e["recetas"]}
    assert motivo["R1"] is None
    assert "Queso (hay 0.05 kg, pide 0.200 kg)" in motivo["R2"]
    assert "demanda del menú del día es 0" in motivo["R3"]
    assert "tor (no hay)" in motivo["R4"]

    # Jitomate: 5 kg, la carta usa 4 × 0.3 = 1.2 kg/día y vence hoy → 3.8 kg en riesgo.
    jit = next(f for f in e["ingredientes"] if f["id"] == "jit")
    assert (jit["p"], jit["reserva"], jit["reservado"], jit["riesgo"]) == (1.0, 1.2, 1.2, 3.8)
    assert e["porciones"] == {"R1": 10}
    decision = next(ev for ev in e["eventos"] if ev["tipo"] == "decision")
    resumen = (decision["tope_demanda"], decision["necesarias"], decision["decide"])
    assert resumen == (10, 19, "demanda")


def test_caducados_y_sin_nada_en_riesgo():
    ings = [
        Ingrediente("a", "Arroz", 2.0, HOY - timedelta(days=1), 30.0),
        Ingrediente("b", "Frijol", 1.0, HOY + timedelta(days=3), 30.0),
    ]
    recs = [Receta("R1", "Frijoles", "fijo", {"b": 0.25}, 1, 3)]
    e = explicar(ings, recs, HOY)
    filas = {f["id"]: f for f in e["ingredientes"]}
    assert filas["a"]["caducado"] and filas["a"]["p"] is None
    assert e["orden"] == [] and e["eventos"] == [] and e["porciones"] == {}

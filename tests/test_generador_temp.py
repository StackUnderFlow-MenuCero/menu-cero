"""Pruebas del generador sintético provisional (respaldo de #17 para #24)."""

from datetime import date

import pytest

import generador_temp
from menucero import generador as generador_oficial
from menucero.prioridad import kg_en_riesgo

HOY = date(2026, 11, 25)


def test_misma_semilla_mismos_datos_y_distinta_semilla_cambia():
    assert generador_temp.generar(40, 10, 1, HOY) == generador_temp.generar(40, 10, 1, HOY)
    assert generador_temp.generar(40, 10, 1, HOY) != generador_temp.generar(40, 10, 2, HOY)


def test_por_vencer_exactos_y_caducidades_validas():
    ingredientes, _ = generador_temp.generar(40, 10, 7, HOY, fraccion_por_vencer=0.2)
    dias = [(ing.fecha_caducidad - HOY).days for ing in ingredientes]
    assert sum(d <= 1 for d in dias) == 8
    assert all(0 <= d <= 14 for d in dias)


def test_recetas_rangos_tipos_y_cobertura_total():
    ingredientes, recetas = generador_temp.generar(30, 10, 3, HOY)
    ids_ing = {ing.id for ing in ingredientes}
    cubiertos: set[str] = set()

    assert len(recetas) == 10
    assert any(r.tipo == "fijo" for r in recetas)
    for rec in recetas:
        assert 3 <= len(rec.ingredientes) <= 8
        assert all(0.02 <= kg <= 0.25 for kg in rec.ingredientes.values())
        cubiertos.update(rec.ingredientes)
        if rec.tipo == "secundaria":
            assert rec.demanda_fija == 0

    assert cubiertos == ids_ing


def test_genera_instancia_con_riesgo_y_sin_riesgo():
    ingredientes, recetas = generador_temp.generar(42, 14, 5, HOY)
    riesgos = kg_en_riesgo(ingredientes, recetas, HOY)
    assert any(kg > 0 for kg in riesgos.values())
    assert any(kg == 0 for kg in riesgos.values())


def test_rechaza_parametros_invalidos():
    with pytest.raises(ValueError, match="n_ingredientes"):
        generador_temp.generar(0, 5, 1, HOY)
    with pytest.raises(ValueError, match="m_recetas"):
        generador_temp.generar(10, 0, 1, HOY)
    with pytest.raises(ValueError, match="fraccion_por_vencer"):
        generador_temp.generar(10, 5, 1, HOY, fraccion_por_vencer=1.5)


def test_obtener_generador_usa_oficial_si_existe(monkeypatch):
    assert generador_temp.obtener_generador() is generador_oficial.generar

    def falso_generar(n, m, semilla, hoy, fraccion_por_vencer=0.2):
        return [], []

    monkeypatch.setattr(generador_oficial, "generar", falso_generar, raising=False)
    assert generador_temp.obtener_generador() is falso_generar

    monkeypatch.delattr(generador_oficial, "generar")
    assert generador_temp.obtener_generador() is generador_temp.generar

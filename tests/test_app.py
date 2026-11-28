"""Pruebas de interfaz de usuario con Streamlit AppTest."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from streamlit.testing.v1 import AppTest

from menucero import cli

APP_PATH = str(Path(__file__).resolve().parents[1] / "src" / "menucero" / "app.py")


def test_app_inicio_sin_datos_muestra_instruccion() -> None:
    at = AppTest.from_file(APP_PATH)
    at.run()

    assert not at.exception
    assert len(at.info) >= 1
    assert any("Sube los tres CSV" in item.value for item in at.info)


def test_app_carga_ejemplo_y_genera_propuestas() -> None:
    at = AppTest.from_file(APP_PATH)
    at.run()

    # Seleccionar fecha de referencia de la instancia base (2026-11-16) y cargar ejemplo
    at.date_input[0].set_value(date(2026, 11, 16))
    btn_ejemplo = next(b for b in at.button if b.label == "Usar datos de ejemplo")
    btn_ejemplo.click().run()

    assert not at.exception
    assert len(at.dataframe) >= 1
    assert any("ingredientes" in c.value for c in at.caption)

    # Generar propuestas de menú del día
    btn_generar = next(b for b in at.button if b.label == "Generar menú del día")
    btn_generar.click().run()

    assert not at.exception
    assert "propuestas" in at.session_state
    propuestas = at.session_state["propuestas"]
    assert len(propuestas) >= 1

    # Pestañas principales (Inventario y propuestas / Simulación A vs. B) + pestañas de propuestas
    assert len(at.tabs) == 2 + len(propuestas)
    assert any(m.label == "kg rescatados" for m in at.metric)


def test_app_limpia_propuestas_al_cambiar_fecha() -> None:
    at = AppTest.from_file(APP_PATH)
    at.run()

    btn_ejemplo = next(b for b in at.button if b.label == "Usar datos de ejemplo")
    btn_ejemplo.click().run()

    btn_generar = next(b for b in at.button if b.label == "Generar menú del día")
    btn_generar.click().run()
    assert "propuestas" in at.session_state

    # Cambiar la fecha de referencia invalida las propuestas generadas previamente
    at.date_input[0].set_value(date(2026, 11, 18)).run()
    assert not at.exception
    assert "propuestas" not in at.session_state


def test_pestana_simulacion_con_datos_cargados() -> None:
    app = AppTest.from_file(str(cli.APP)).run()
    app.button[0].click().run()  # "Usar datos de ejemplo"
    assert not app.exception

    app.selectbox(key="sim_dataset").select("Datos cargados actualmente").run()
    app.button(key="btn_correr_sim").click().run()

    assert not app.exception
    assert not app.error
    assert "sim_resultado" in app.session_state
    sim_res = app.session_state["sim_resultado"]
    assert sim_res["res_a"].dias == 7
    assert sim_res["res_b"].dias == 7
    assert sim_res["res_b"].merma_total_kg <= sim_res["res_a"].merma_total_kg


def test_pestana_simulacion_con_dataset_demo() -> None:
    app = AppTest.from_file(str(cli.APP)).run()
    app.date_input[0].set_value(date(2026, 11, 16))
    app.button[0].click().run()  # "Usar datos de ejemplo"
    assert not app.exception

    if "Demo (data/demo)" in app.selectbox(key="sim_dataset").options:
        app.selectbox(key="sim_dataset").select("Demo (data/demo)").run()
        app.number_input(key="sim_dias").set_value(7).run()
        app.button(key="btn_correr_sim").click().run()

        assert not app.exception
        assert not app.error
        sim_res = app.session_state["sim_resultado"]
        assert len(sim_res["res_a"].merma_kg) == 40
        assert sim_res["evitado_pct"] is None or isinstance(sim_res["evitado_pct"], float)
        assert sim_res["res_b"].merma_total_kg <= sim_res["res_a"].merma_total_kg

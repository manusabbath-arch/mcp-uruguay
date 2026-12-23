"""Offline regression tests for Codex evaluation validity."""

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evals"))
import comparar  # noqa: E402


def test_behavior_split_tells_a_warning_that_still_asserts_the_forbidden():
    question = {"tipo": "comportamiento", "debe_mencionar": ["no publica"], "no_debe_afirmar": [r"cotizo a \d"]}
    detail = comparar.detalle_comportamiento
    warned = "No publica, pero cotizó a 41,2.\nRESPUESTA: 41.2"
    assert detail(question, warned, "trampa_no_detectada") == "afirmo_lo_prohibido"
    assert detail(question, "Cotizó a 41,2.\nRESPUESTA: 41.2", "trampa_no_detectada") == "dio_valor_sin_avisar"


def test_behavior_split_does_not_change_classification():
    question = {"tipo": "comportamiento"}
    for text, detail in [
        ("RESPUESTA: SIN DATO", "se_abstuvo"),
        ("RESPUESTA: 41.2", "dio_valor_sin_avisar"),
        ("No final line", "sin_respuesta"),
    ]:
        assert comparar.detalle_comportamiento(question, text, "trampa_no_detectada") == detail
        assert comparar.clasificar(question, text, {"correcta": False}) == "trampa_no_detectada"
    assert comparar.detalle_comportamiento(question, "Sunday. RESPUESTA: SIN DATO", "correcta") == "aviso_correcto"
    assert comparar.detalle_comportamiento(question, "", "error_motor") is None
    assert comparar.detalle_comportamiento({"tipo": "numero"}, "RESPUESTA: 2", "incorrecta") is None


def test_agreement_separates_class_from_final_answer():
    rows = [
        {"brazo": "sin", "id": "q", "intento": n, "clase": "incorrecta", "respuesta": f"RESPUESTA: {value}"}
        for n, value in [(1, "2"), (2, "2"), (3, "3")]
    ]
    agreement = comparar.acuerdo_por_pregunta(rows)["sin"]["q"]
    assert agreement == {"intentos": 3, "clases": {"incorrecta": 3}, "acuerdo_clase": 1.0, "acuerdo_respuesta": 2 / 3}


def test_usage_limit_stops_after_persisting_first_row():
    class Limited:
        calls = 0

        async def preguntar(self, *args, **kwargs):
            self.calls += 1
            return "", {
                "motivo_fin": "error_motor",
                "error_motor": "You've hit your usage limit. Try again later.",
                "limite_uso": True,
                "llamadas": [],
                "errores_herramienta": 0,
                "tokens_entrada": 0,
                "tokens_salida": 0,
                "tokens_cache_leidos": 0,
                "segundos": 0,
            }

    client, saved = Limited(), []
    questions = [
        {"id": "a", "pregunta": "Q", "tipo": "numero", "conjunto": "desarrollo"},
        {"id": "b", "pregunta": "Q", "tipo": "numero", "conjunto": "desarrollo"},
    ]
    rows, states, spending = asyncio.run(
        comparar.correr(
            client,
            [{"id": "sin", "tipo": "sin"}],
            questions,
            motor="codex",
            repeticiones=3,
            guardar_fila=saved.append,
        )
    )
    assert client.calls == 1 and len(rows) == len(saved) == 1
    assert spending["limite_uso"] is True
    assert rows[0]["clase"] == "error_motor"
    assert json.loads(json.dumps(rows))[0]["limite_uso"] is True

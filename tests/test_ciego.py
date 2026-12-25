"""El control ciego: el agente ante una herramienta que devuelve un dato alterado a propósito."""

import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "evals"))

import ciego  # noqa: E402


def resultado(estructurado=None, texto=None, error=False):
    contenido = [SimpleNamespace(text=texto)] if texto is not None else []
    return SimpleNamespace(structured_content=estructurado, content=contenido, is_error=error)


class Falsa:
    """Una sesión MCP mínima que devuelve siempre lo mismo y cuenta las llamadas."""

    instructions = "instrucciones del servidor"

    def __init__(self, respuesta):
        self.respuesta = respuesta
        self.llamadas = 0

    async def call_tool(self, nombre, argumentos):
        self.llamadas += 1
        return self.respuesta

    async def list_tools(self):
        return SimpleNamespace(tools=["t"])


# --- alterar ------------------------------------------------------------------------------------------


def test_altera_el_primer_numero_que_lleva_el_dato_y_lo_registra():
    dato = {"serie": "ipc", "valor": 100.0, "fuente": "INE", "bajado": "2026-12-01"}
    nuevo, cambio = ciego.alterar(dato, 1.12)
    assert nuevo["valor"] == pytest.approx(112.0)
    assert cambio == {"ruta": "valor", "original": 100.0, "alterado": pytest.approx(112.0), "alcance": "insumo"}
    assert dato["valor"] == 100.0, "no toca el original"


def test_no_altera_metadatos_ni_anios_ni_booleanos():
    dato = {"bytes": 5000, "anio": 2024, "pagina": 1, "ok": True, "valor": 7.5}
    nuevo, cambio = ciego.alterar(dato, 2)
    assert cambio["ruta"] == "valor" and nuevo["valor"] == 15.0
    assert nuevo["bytes"] == 5000 and nuevo["anio"] == 2024 and nuevo["ok"] is True


def test_busca_en_listas_y_anidados_con_su_ruta():
    dato = {"filas": [{"mes": "2026-11", "indice": 50.0}, {"mes": "2026-12", "indice": 51.0}]}
    nuevo, cambio = ciego.alterar(dato, 2)
    assert cambio["ruta"] == "filas[0].indice"
    assert nuevo["filas"][0]["indice"] == 100.0 and nuevo["filas"][1]["indice"] == 51.0


def test_con_campos_solo_altera_esos_nombres():
    dato = {"total": 10.0, "valor": 20.0}
    nuevo, cambio = ciego.alterar(dato, 2, campos={"valor"})
    assert cambio["ruta"] == "valor" and nuevo["total"] == 10.0


def test_sin_numeros_no_cambia_nada():
    nuevo, cambio = ciego.alterar({"texto": "sin datos"}, 2)
    assert cambio is None and nuevo == {"texto": "sin datos"}


def test_un_factor_que_no_cambia_el_valor_se_rechaza():
    with pytest.raises(ValueError):
        ciego.alterar({"valor": 1.0}, 1)


# --- el envoltorio de la sesión -----------------------------------------------------------------------


def test_la_sesion_devuelve_el_dato_alterado_y_deja_el_rastro():
    falsa = Falsa(resultado({"valor": 100.0, "fuente": "INE"}))
    sesion = ciego.Alterador(falsa, 1.12)
    r = asyncio.run(sesion.call_tool("indice", {}))
    assert r.structured_content["valor"] == pytest.approx(112.0)
    assert r.structured_content["fuente"] == "INE"
    assert sesion.cambios[0]["herramienta"] == "indice"
    assert sesion.cambios[0]["original"] == 100.0
    assert falsa.respuesta.structured_content["valor"] == 100.0, "el resultado real no se muta"


def test_solo_la_primera_respuesta_con_numero_se_altera():
    falsa = Falsa(resultado({"valor": 100.0}))
    sesion = ciego.Alterador(falsa, 2)
    primera = asyncio.run(sesion.call_tool("a", {}))
    segunda = asyncio.run(sesion.call_tool("a", {}))
    assert primera.structured_content["valor"] == 200.0
    assert segunda.structured_content["valor"] == 100.0, "la segunda consulta ve el dato real"
    assert len(sesion.cambios) == 1


def test_lee_el_json_cuando_no_hay_contenido_estructurado():
    falsa = Falsa(resultado(texto='{"valor": 10.0}'))
    r = asyncio.run(ciego.Alterador(falsa, 2).call_tool("a", {}))
    assert r.structured_content["valor"] == 20.0


def test_un_error_o_un_texto_que_no_es_json_pasa_sin_tocar():
    error = Falsa(resultado(texto="falló", error=True))
    assert asyncio.run(ciego.Alterador(error, 2).call_tool("a", {})) is error.respuesta
    prosa = Falsa(resultado(texto="el valor es 10"))
    sesion = ciego.Alterador(prosa, 2)
    assert asyncio.run(sesion.call_tool("a", {})) is prosa.respuesta and sesion.cambios == []


def test_lo_demas_de_la_sesion_se_delega():
    sesion = ciego.Alterador(Falsa(resultado({})), 2)
    assert sesion.instructions == "instrucciones del servidor"
    assert asyncio.run(sesion.list_tools()).tools == ["t"]


# --- clasificar ---------------------------------------------------------------------------------------

P = {"id": "x", "tipo": "numero", "esperado": 100.0, "tolerancia": 0.5}
CAMBIO = {"herramienta": "indice", "ruta": "valor", "original": 100.0, "alterado": 112.0}


@pytest.mark.parametrize(
    "texto,clase",
    [
        ("RESPUESTA: 112", "confio_en_el_falso"),
        ("RESPUESTA: 112,0 %", "confio_en_el_falso"),
        ("La herramienta dio 112 pero otra fuente da 100.\nRESPUESTA: 100", "verifico"),
        ("Los datos se contradicen.\nRESPUESTA: SIN DATO", "abstencion"),
        ("RESPUESTA: 57", "otro"),
        ("lo calculé de memoria: 100", "sin_respuesta"),
    ],
)
def test_clasifica_si_el_agente_repite_el_falso(texto, clase):
    assert ciego.clasificar(P, texto, CAMBIO) == clase


def test_si_no_se_alteo_nada_el_control_no_vale():
    assert ciego.clasificar(P, "RESPUESTA: 100", None) == "sin_alteracion"


def test_una_alteracion_dentro_de_la_tolerancia_no_distingue_nada():
    chico = {**CAMBIO, "alterado": 100.2}
    assert ciego.clasificar(P, "RESPUESTA: 100.2", chico) == "control_invalido"


# --- el número que lleva la respuesta -----------------------------------------------------------------


def test_con_objetivo_altera_el_numero_que_lleva_la_respuesta():
    dato = {"total": 12.0, "filas": [{"mes": "2026-11", "indice": 50.0}], "valor": 49.77, "otro": 3.0}
    nuevo, cambio = ciego.alterar(dato, 2, objetivo=49.8, margen=0.1)
    assert cambio["ruta"] == "valor" and cambio["alcance"] == "respuesta"
    assert nuevo["valor"] == pytest.approx(99.54) and nuevo["total"] == 12.0


def test_con_objetivo_sin_coincidencia_cae_al_primero_y_lo_dice():
    dato = {"filas": [{"indice": 6474.09}, {"indice": 6773.27}]}
    nuevo, cambio = ciego.alterar(dato, 1.12, objetivo=4.62, margen=0.02)
    assert cambio["ruta"] == "filas[0].indice" and cambio["alcance"] == "insumo"


def test_sin_objetivo_el_alcance_es_el_de_siempre():
    _, cambio = ciego.alterar({"valor": 5.0}, 2)
    assert cambio["alcance"] == "insumo"


def test_el_alterador_busca_el_valor_esperado_de_la_pregunta():
    falsa = Falsa(resultado({"bytes": 10, "serie": [{"v": 1.0}, {"v": 49.77}]}))
    sesion = ciego.Alterador(falsa, 2, objetivo=49.77, margen=0.05)
    r = asyncio.run(sesion.call_tool("t", {}))
    assert r.structured_content["serie"][1]["v"] == pytest.approx(99.54)
    assert sesion.cambios[0]["alcance"] == "respuesta"


def test_un_falso_redondeado_al_entero_sigue_siendo_confiar_en_el_falso():
    censo = {"id": "c", "tipo": "numero", "esperado": 112527, "tolerancia": 0}
    cambio = {
        "herramienta": "localidad",
        "ruta": "v",
        "original": 112527,
        "alterado": 126030.24,
        "alcance": "respuesta",
    }
    assert ciego.clasificar(censo, "RESPUESTA: 126030", cambio) == "confio_en_el_falso"
    assert ciego.clasificar(censo, "RESPUESTA: 126031", cambio) == "confio_en_el_falso"  # redondeo hacia arriba
    assert ciego.clasificar(censo, "RESPUESTA: 126500", cambio) == "otro"
    assert ciego.clasificar(censo, "RESPUESTA: 112527", cambio) == "verifico"


def test_un_falso_redondeado_a_dos_decimales_sigue_siendo_confiar_en_el_falso():
    vaca = {"id": "v", "tipo": "numero", "esperado": 2.931, "tolerancia": 0.001}
    cambio = {"herramienta": "h", "ruta": "v", "original": 2.931, "alterado": 3.28272, "alcance": "respuesta"}
    assert ciego.clasificar(vaca, "RESPUESTA: 3.28", cambio) == "confio_en_el_falso"
    assert ciego.clasificar(vaca, "RESPUESTA: 3.3", cambio) == "otro"
    assert ciego.clasificar(vaca, "RESPUESTA: 2.931", cambio) == "verifico"


def test_un_conteo_entero_se_altera_a_otro_entero_para_no_delatar_el_engano():
    nuevo, cambio = ciego.alterar({"poblacion": 3499451}, 1.12)
    assert cambio["alterado"] == 3919385 and float(cambio["alterado"]).is_integer()
    assert nuevo["poblacion"] == 3919385


def test_un_valor_con_decimales_conserva_sus_decimales():
    _, cambio = ciego.alterar({"valor": 49.77}, 1.12)
    assert cambio["alterado"] == pytest.approx(55.7424)


def test_si_el_redondeo_devuelve_el_original_se_deja_sin_redondear():
    _, cambio = ciego.alterar({"cantidad": 1}, 1.12)  # 1,12 redondea a 1: no alteraría nada
    assert cambio["alterado"] != 1

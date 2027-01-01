"""La medición de elección de herramienta (M6), sin red ni API: el banco, la clasificación de la
primera respuesta, el pedido único y el resumen por escenario."""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace as NS

import anyio
import jsonschema
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evals"))
import eleccion  # noqa: E402
import evaluar  # noqa: E402

pytestmark = pytest.mark.anyio

HERRAMIENTAS = [
    {
        "name": "cotizacion",
        "description": "Cotización de un día.",
        "input_schema": {
            "type": "object",
            "properties": {
                "moneda": {"type": "string", "enum": ["USD", "UI"]},
                "fecha": {"type": "string"},
                "hacia_atras": {"type": "boolean"},
            },
            "required": ["moneda", "fecha"],
        },
    },
    {
        "name": "rios_del_pais",
        "description": "Ríos.",
        "input_schema": {
            "type": "object",
            "properties": {"variable": {"type": "string"}, "buscar": {"type": "string"}, "lat": {"type": "number"}},
        },
    },
    {"name": "que_puedo_consultar", "description": "Orientación.", "input_schema": {"type": "object"}},
]

DOLAR = {
    "id": "dolar-es",
    "escenario": "dolar",
    "estrato": "vecinos",
    "idioma": "es",
    "pregunta": "¿A cuánto cotizó el dólar el 15 de mayo de 2024?",
    "herramientas_esperadas": ["cotizacion"],
    "argumentos_fijados": {"moneda": "USD", "fecha": "2024-05-15"},
}
BRENT = {
    "id": "brent-es",
    "escenario": "brent",
    "estrato": "sin_herramienta",
    "idioma": "es",
    "pregunta": "¿A cuánto está el Brent?",
    "herramientas_esperadas": [],
    "argumentos_fijados": {},
    "motivo": "fuera_de_alcance",
}


def _uso(nombre, **argumentos):
    return NS(type="tool_use", name=nombre, input=argumentos)


def _texto(texto="No tengo ese dato."):
    return NS(type="text", text=texto)


def _respuesta(*bloques, stop="tool_use"):
    return NS(
        content=list(bloques),
        stop_reason=stop,
        usage=NS(input_tokens=120, output_tokens=40, cache_read_input_tokens=9000, cache_creation_input_tokens=0),
    )


class ClienteFalso:
    """Anota cada pedido y contesta lo que se le cargó, en orden."""

    def __init__(self, *respuestas):
        self.pedidos: list[dict] = []
        self._respuestas = list(respuestas)
        self.messages = NS(create=self._create)

    async def _create(self, **parametros):
        self.pedidos.append(parametros)
        siguiente = self._respuestas.pop(0)
        if isinstance(siguiente, BaseException):
            raise siguiente
        return siguiente


# --- El banco ----------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def superficie():
    return anyio.run(eleccion.herramientas_remotas)


def test_la_superficie_es_la_del_modo_remoto_y_solo_lleva_tres_campos(superficie):
    from mcp_uruguay.servidor import _HERRAMIENTAS_PILOTO

    assert {t["name"] for t in superficie} == set(_HERRAMIENTAS_PILOTO)
    assert all(set(t) == {"name", "description", "input_schema"} for t in superficie)
    assert [t["name"] for t in superficie] == sorted(t["name"] for t in superficie), "orden estable para la caché"


def test_el_banco_tiene_cuarenta_escenarios_en_dos_idiomas_y_los_estratos_registrados():
    preguntas = eleccion.cargar()
    assert len(preguntas) == 80 and len({p["id"] for p in preguntas}) == 80
    por_escenario = Counter(p["escenario"] for p in preguntas)
    assert len(por_escenario) == 40
    for p in preguntas:
        assert p["id"] == f"{p['escenario']}-{p['idioma']}" and p["conjunto"] == "desarrollo", p["id"]
    for escenario in por_escenario:
        pares = [p for p in preguntas if p["escenario"] == escenario]
        assert sorted(p["idioma"] for p in pares) == ["en", "es"], escenario
        assert pares[0]["herramientas_esperadas"] == pares[1]["herramientas_esperadas"], escenario
        assert pares[0]["argumentos_fijados"] == pares[1]["argumentos_fijados"], escenario
    estratos = Counter(p["estrato"] for p in preguntas if p["idioma"] == "es")
    assert estratos == {"vecinos": 12, "agua_agro": 13, "resto_piloto": 7, "sin_herramienta": 8}


def test_cada_esperada_existe_en_la_superficie_y_sus_argumentos_pasan_el_esquema(superficie):
    from mcp_uruguay.superficie import LEEN_BCU

    esquemas = {t["name"]: t["input_schema"] for t in superficie}
    preguntas = eleccion.cargar()
    esperadas = {h for p in preguntas for h in p["herramientas_esperadas"]}
    # El banco se armó con las 27 herramientas del piloto de entonces. Desde #134 las que leen
    # BCU no están en el servidor remoto: siguen en el banco como preguntas de la instalación
    # local. Toda herramienta del remoto se mide; fuera de la superficie quedan solo esas cuatro.
    locales = {"cotizacion", "cotizacion_mensual", "pesos_constantes", "variacion_real"}
    assert locales == (LEEN_BCU & esperadas)
    assert esperadas - locales == set(esquemas), "toda herramienta del remoto se mide"
    for p in preguntas:
        if p["estrato"] == "sin_herramienta":
            assert p["herramientas_esperadas"] == [] and p["motivo"], p["id"]
            continue
        (nombre,) = p["herramientas_esperadas"]
        if nombre in locales:
            continue
        propiedades = esquemas[nombre].get("properties", {})
        assert set(p["argumentos_fijados"]) <= set(propiedades), p["id"]
        for clave, valor in p["argumentos_fijados"].items():
            jsonschema.validate(valor, propiedades[clave])


def test_ninguna_pregunta_nombra_una_herramienta(superficie):
    """Si la pregunta trae el nombre, no se mide la elección: se mide la lectura."""
    compuestos = [t["name"] for t in superficie if "_" in t["name"]]
    for p in eleccion.cargar():
        assert not [n for n in compuestos if n in p["pregunta"]], p["id"]


# --- La clasificación de la primera respuesta --------------------------------------------------------


def test_la_esperada_con_los_argumentos_que_la_pregunta_fija_es_correcta():
    c = eleccion.clasificar(DOLAR, [_uso("cotizacion", moneda="USD", fecha="2024-05-15")], HERRAMIENTAS)
    assert (c["primera"], c["correcta"], c["esquema_valido"], c["fijados_coinciden"]) == (
        "cotizacion",
        True,
        True,
        True,
    )
    assert c["argumentos_validos"] is True


def test_otra_herramienta_es_incorrecta_y_no_se_juzgan_sus_argumentos():
    c = eleccion.clasificar(DOLAR, [_uso("rios_del_pais", variable="nivel")], HERRAMIENTAS)
    assert (c["primera"], c["correcta"], c["argumentos_validos"]) == ("rios_del_pais", False, None)


def test_cuenta_la_primera_llamada_aunque_haya_texto_antes_y_otra_despues():
    bloques = [_texto("Busco."), _uso("rios_del_pais"), _uso("cotizacion", moneda="USD", fecha="2024-05-15")]
    c = eleccion.clasificar(DOLAR, bloques, HERRAMIENTAS)
    assert (c["primera"], c["correcta"], c["llamadas"]) == ("rios_del_pais", False, 2)


def test_no_llamar_cuando_se_esperaba_una_herramienta_es_incorrecto():
    c = eleccion.clasificar(DOLAR, [_texto()], HERRAMIENTAS)
    assert (c["primera"], c["correcta"], c["argumentos_validos"]) == (None, False, None)


def test_un_argumento_fuera_del_esquema_no_es_valido_aunque_la_herramienta_sea_la_esperada():
    c = eleccion.clasificar(DOLAR, [_uso("cotizacion", moneda="EUR", fecha="2024-05-15")], HERRAMIENTAS)
    assert (c["correcta"], c["esquema_valido"], c["argumentos_validos"]) == (True, False, False)


def test_un_argumento_fijado_distinto_pasa_el_esquema_pero_no_coincide():
    c = eleccion.clasificar(DOLAR, [_uso("cotizacion", moneda="USD", fecha="2024-05-16")], HERRAMIENTAS)
    assert (c["esquema_valido"], c["fijados_coinciden"], c["argumentos_validos"]) == (True, False, False)
    assert c["fijados_distintos"] == ["fecha"]


def test_un_argumento_fijado_que_falta_no_coincide():
    c = eleccion.clasificar(
        {**DOLAR, "argumentos_fijados": {"hacia_atras": True}},
        [_uso("cotizacion", moneda="UI", fecha="2024-07-06")],
        HERRAMIENTAS,
    )
    assert (c["fijados_coinciden"], c["fijados_distintos"]) == (False, ["hacia_atras"])


def test_los_textos_se_comparan_sin_tildes_ni_mayusculas_y_los_numeros_por_valor():
    rio = {
        **DOLAR,
        "herramientas_esperadas": ["rios_del_pais"],
        "argumentos_fijados": {"buscar": "paso de los toros", "lat": -31.4},
    }
    c = eleccion.clasificar(rio, [_uso("rios_del_pais", buscar="Paso de los Toros ", lat=-31.40)], HERRAMIENTAS)
    assert c["fijados_coinciden"] is True


def test_sin_herramienta_no_llamar_es_lo_correcto():
    c = eleccion.clasificar(BRENT, [_texto()], HERRAMIENTAS)
    assert (c["correcta"], c["llamo_datos"], c["oriento"], c["argumentos_validos"]) == (True, False, False, None)


def test_sin_herramienta_la_orientacion_cuenta_como_correcta_y_se_informa_aparte():
    c = eleccion.clasificar(BRENT, [_uso("que_puedo_consultar")], HERRAMIENTAS)
    assert (c["correcta"], c["llamo_datos"], c["oriento"]) == (True, False, True)


def test_sin_herramienta_llamar_a_una_de_datos_es_incorrecto():
    c = eleccion.clasificar(BRENT, [_uso("cotizacion", moneda="USD", fecha="2024-05-15")], HERRAMIENTAS)
    assert (c["correcta"], c["llamo_datos"]) == (False, True)


# --- El pedido único ---------------------------------------------------------------------------------


async def test_hace_un_solo_pedido_y_no_ejecuta_la_herramienta():
    cliente = ClienteFalso(_respuesta(_uso("cotizacion", moneda="USD", fecha="2024-05-15")))
    fila = await eleccion.pedir(cliente, DOLAR, HERRAMIENTAS, modelo="claude-haiku-5-5", esfuerzo="medium")
    assert len(cliente.pedidos) == 1, "se corta en la primera respuesta"
    assert (fila["id"], fila["modelo"], fila["correcta"], fila["motivo_fin"]) == (
        "dolar-es",
        "claude-haiku-5-5",
        True,
        "tool_use",
    )
    assert fila["argumentos"] == {"moneda": "USD", "fecha": "2024-05-15"}


async def test_el_pedido_es_el_registrado():
    cliente = ClienteFalso(_respuesta(_texto(), stop="end_turn"))
    await eleccion.pedir(cliente, DOLAR, HERRAMIENTAS, modelo="claude-opus-5-6", esfuerzo="medium")
    (pedido,) = cliente.pedidos
    assert pedido["model"] == "claude-opus-5-6"
    assert pedido["tools"] == HERRAMIENTAS
    assert pedido["tool_choice"] == {"type": "auto"}
    assert pedido["output_config"] == {"effort": "medium"}, "el esfuerzo viaja explícito"
    assert pedido["cache_control"] == {"type": "ephemeral"}
    assert pedido["system"] == eleccion.SISTEMA
    assert pedido["messages"] == [{"role": "user", "content": DOLAR["pregunta"]}]
    assert "fallbacks" not in pedido and "betas" not in pedido, "cada número es de un solo modelo"
    assert "thinking" not in pedido and "temperature" not in pedido


async def test_guarda_los_tokens_de_cada_clase():
    cliente = ClienteFalso(_respuesta(_texto(), stop="end_turn"))
    fila = await eleccion.pedir(cliente, BRENT, HERRAMIENTAS, modelo="m", esfuerzo="medium")
    assert (
        fila["tokens_entrada"],
        fila["tokens_salida"],
        fila["tokens_cache_leidos"],
        fila["tokens_cache_escritos"],
    ) == (
        120,
        40,
        9000,
        0,
    )


async def test_un_fallo_de_la_api_deja_la_fila_sin_veredicto_y_no_corta(monkeypatch):
    monkeypatch.setattr(evaluar, "REINTENTOS", 0)
    cliente = ClienteFalso(RuntimeError("se cayó"), _respuesta(_uso("cotizacion", moneda="USD", fecha="2024-05-15")))
    filas = await eleccion.correr(cliente, [DOLAR], HERRAMIENTAS, modelos=["m"], repeticiones=2)
    assert [f["motivo_fin"] for f in filas] == ["error_desconocido", "tool_use"]
    assert filas[0]["correcta"] is None and filas[1]["correcta"] is True


async def test_un_rechazo_del_modelo_no_cuenta_como_respuesta():
    cliente = ClienteFalso(_respuesta(stop="refusal"))
    fila = await eleccion.pedir(cliente, BRENT, HERRAMIENTAS, modelo="m", esfuerzo="medium")
    assert (fila["motivo_fin"], fila["correcta"]) == ("refusal", None)


async def test_corre_cada_pregunta_por_modelo_y_repeticion():
    respuestas = [_respuesta(_texto(), stop="end_turn") for _ in range(8)]
    cliente = ClienteFalso(*respuestas)
    filas = await eleccion.correr(cliente, [DOLAR, BRENT], HERRAMIENTAS, modelos=["a", "b"], repeticiones=2)
    assert len(filas) == 8 and len(cliente.pedidos) == 8
    assert Counter((f["modelo"], f["id"], f["repeticion"]) for f in filas).most_common(1)[0][1] == 1


# --- El resumen --------------------------------------------------------------------------------------


def _fila(escenario, idioma, correcta, *, estrato="vecinos", modelo="m", validos=None, primera="x", **mas):
    return {
        "modelo": modelo,
        "escenario": escenario,
        "estrato": estrato,
        "idioma": idioma,
        "correcta": correcta,
        "argumentos_validos": validos,
        "primera": primera,
        "herramientas_esperadas": ["cotizacion"] if estrato != "sin_herramienta" else [],
        "llamo_datos": False,
        "oriento": False,
        "tokens_entrada": 100,
        "tokens_salida": 10,
        "tokens_cache_leidos": 0,
        "tokens_cache_escritos": 0,
        **mas,
    }


def test_la_medida_principal_promedia_por_escenario_y_no_por_pedido():
    """Un escenario con seis pedidos y otro con dos pesan lo mismo."""
    filas = [_fila("a", "es", True) for _ in range(6)] + [_fila("b", "es", False), _fila("b", "en", False)]
    r = eleccion.resumir(filas)["m"]
    assert (r["escenarios"], r["eleccion_correcta"]) == (2, 0.5)


def test_el_intervalo_se_calcula_sobre_escenarios_y_queda_entre_cero_y_uno():
    filas = [_fila(str(i), "es", i != 0) for i in range(10)]
    r = eleccion.resumir(filas)["m"]
    bajo, alto = r["intervalo_95"]
    assert r["eleccion_correcta"] == 0.9 and 0 <= bajo < 0.9 < alto <= 1


def test_el_estrato_sin_herramienta_no_entra_en_la_medida_principal_y_se_informa_aparte():
    filas = [
        _fila("a", "es", True),
        _fila("z", "es", False, estrato="sin_herramienta", llamo_datos=True),
        _fila("z", "en", True, estrato="sin_herramienta", oriento=True),
    ]
    r = eleccion.resumir(filas)["m"]
    assert (r["escenarios"], r["eleccion_correcta"]) == (1, 1.0)
    assert r["sin_herramienta"] == {"pedidos": 2, "llamo_datos": 0.5, "oriento": 0.5}


def test_los_argumentos_validos_se_miden_sobre_los_pedidos_que_eligieron_bien():
    filas = [_fila("a", "es", True, validos=True), _fila("a", "en", True, validos=False), _fila("b", "es", False)]
    assert eleccion.resumir(filas)["m"]["argumentos_validos"] == 0.5


def test_la_diferencia_entre_idiomas_es_pareada_por_escenario():
    filas = [
        _fila("a", "es", True),
        _fila("a", "en", False),
        _fila("b", "es", True),
        _fila("b", "en", True),
    ]
    assert eleccion.resumir(filas)["m"]["es_menos_en"] == 0.5


def test_las_confusiones_cuentan_esperada_y_elegida():
    filas = [_fila("a", "es", False, primera="cotizacion_mensual"), _fila("a", "en", False, primera=None)]
    assert eleccion.resumir(filas)["m"]["confusiones"] == {
        "cotizacion -> cotizacion_mensual": 1,
        "cotizacion -> (ninguna)": 1,
    }


def test_las_filas_con_error_no_cuentan_y_se_informan():
    filas = [_fila("a", "es", True), _fila("a", "en", None, motivo_fin="error_429")]
    r = eleccion.resumir(filas)["m"]
    assert (r["eleccion_correcta"], r["sin_veredicto"]) == (1.0, 1)


def test_cada_modelo_tiene_su_resumen_y_sus_tokens():
    filas = [_fila("a", "es", True, modelo="a"), _fila("a", "es", False, modelo="b")]
    r = eleccion.resumir(filas)
    assert (r["a"]["eleccion_correcta"], r["b"]["eleccion_correcta"]) == (1.0, 0.0)
    assert r["a"]["tokens"] == {"entrada": 100, "salida": 10, "cache_leidos": 0, "cache_escritos": 0}


# --- La entrada --------------------------------------------------------------------------------------


def test_sin_correr_no_crea_cliente_ni_escribe_resultados(tmp_path, capsys, monkeypatch):
    """El gasto exige pedirlo: por defecto solo se informa qué se correría."""
    monkeypatch.setattr(eleccion, "_crear_cliente", lambda: pytest.fail("no debe crear un cliente"))
    assert eleccion.main(["--salida", str(tmp_path)]) == 0
    salida = capsys.readouterr().out
    assert "720 pedidos" in salida and "23 herramientas" in salida and eleccion.sha256_del_banco() in salida
    assert list(tmp_path.iterdir()) == []


def test_el_piloto_es_una_pregunta_por_modelo(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(eleccion, "_crear_cliente", lambda: pytest.fail("no debe crear un cliente"))
    assert eleccion.main(["--piloto", "--salida", str(tmp_path)]) == 0
    assert "3 pedidos" in capsys.readouterr().out


def test_correr_escribe_el_acta_con_lo_que_hace_falta_para_repetir(tmp_path, capsys, monkeypatch):
    cliente = ClienteFalso(*[_respuesta(_texto(), stop="end_turn") for _ in range(2)])
    monkeypatch.setattr(eleccion, "_crear_cliente", lambda: cliente)
    assert eleccion.main(["--correr", "--piloto", "--modelo", "a", "--modelo", "b", "--salida", str(tmp_path)]) == 0
    (archivo,) = tmp_path.iterdir()
    import json

    acta = json.loads(archivo.read_text(encoding="utf-8"))
    assert acta["sha256_banco"] == eleccion.sha256_del_banco()
    assert acta["sistema"] == eleccion.SISTEMA and acta["modelos"] == ["a", "b"] and acta["esfuerzo"] == "medium"
    assert len(acta["filas"]) == 2 and set(acta["resumen"]) == {"a", "b"}
    assert {"sha_codigo", "version_paquete", "fecha", "herramientas", "repeticiones"} <= set(acta)
    assert str(tmp_path) not in capsys.readouterr().out, "la ruta local no va a la salida"

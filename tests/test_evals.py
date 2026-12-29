"""La evaluación de exactitud, sin red ni API: el verificador, el conjunto de preguntas y el ciclo del agente."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

import anyio
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evals"))
import evaluar  # noqa: E402

pytestmark = pytest.mark.anyio


# --- El conjunto de preguntas ------------------------------------------------------------------------


def test_cada_pregunta_esta_completa_y_las_herramientas_existen():
    import anyio
    from mcp import Client

    from mcp_uruguay.servidor import servidor

    async def nombres():
        async with Client(servidor) as c:
            return {t.name for t in (await c.list_tools()).tools}

    reales = anyio.run(nombres)
    preguntas = evaluar.cargar()
    assert len({p["id"] for p in preguntas}) == len(preguntas), "ids repetidos"
    for p in preguntas:
        assert p["conjunto"] in ("desarrollo", "reservado"), p["id"]
        assert p["fuente"]["organismo"] and p["fuente"]["cita"], p["id"]
        assert set(p["herramientas_esperadas"]) <= reales, p["id"]
        if p["tipo"] == "numero":
            assert isinstance(p["esperado"], (int, float)) and p["tolerancia"] >= 0, p["id"]
        elif p["tipo"] == "texto":
            assert p["patron"], p["id"]
        else:
            assert p["tipo"] == "comportamiento" and p["debe_mencionar"], p["id"]


def test_hay_preguntas_reservadas_de_cada_lado():
    """Sin un conjunto que no se mira al ajustar, la evaluación mide cuánto se ajustó, no cuánto acierta."""
    assert evaluar.cargar("desarrollo") and evaluar.cargar("reservado")


# --- El verificador ----------------------------------------------------------------------------------

NUM = {"id": "n", "tipo": "numero", "esperado": 1101296, "tolerancia": 0}
PCT = {"id": "p", "tipo": "numero", "esperado": 49.84, "tolerancia": 0.05}


@pytest.mark.parametrize(
    "texto,valor",
    [
        ("blabla\nRESPUESTA: 1101296", 1101296),
        ("RESPUESTA: 1.101.296 votos", 1101296),
        ("RESPUESTA: 1,101,296", 1101296),
        ("**RESPUESTA:** 49,84 %", 49.84),
        ("RESPUESTA: 136.195", 136.195),  # un solo grupo: vale el punto decimal pedido
    ],
)
def test_numeros_en_los_formatos_que_escriben_los_modelos(texto, valor):
    assert evaluar.numero(evaluar.linea_respuesta(texto)) == pytest.approx(valor)


@pytest.mark.parametrize(
    "texto,valor",
    [
        ("RESPUESTA: INSEE 2024: 2,0 %", 2.0),  # el año de adelante no es el valor
        ("RESPUESTA: en 2025 fue 68,6 millones", 68.6),
        ("RESPUESTA: −1,3 %", -1.3),  # signo menos tipográfico
        ("RESPUESTA: 1 234,5", 1234.5),  # miles con espacio
        ("RESPUESTA: 2024", 2024),  # si solo hay un año, ese es el valor
    ],
)
def test_numero_ignora_el_anio_de_contexto_y_respeta_el_signo(texto, valor):
    assert evaluar.numero(evaluar.linea_respuesta(texto)) == pytest.approx(valor)


@pytest.mark.parametrize("texto", ["RESPUESTA: 1,2–1,3 %", "RESPUESTA: 7 a 8"])
def test_un_rango_no_es_un_valor(texto):
    assert evaluar.numero(evaluar.linea_respuesta(texto)) is None


def test_numero_dentro_y_fuera_de_la_tolerancia():
    assert evaluar.verificar(PCT, "RESPUESTA: 49.8")["correcta"]
    assert not evaluar.verificar(PCT, "RESPUESTA: 49.7")["correcta"]
    assert evaluar.verificar(NUM, "RESPUESTA: 1101296")["correcta"]
    assert not evaluar.verificar(NUM, "RESPUESTA: 1101297")["correcta"]


def test_vale_la_ultima_linea_de_respuesta():
    assert evaluar.verificar(PCT, "RESPUESTA: 10\n...corrijo...\nRESPUESTA: 49.84")["correcta"]


def test_sin_linea_de_respuesta_o_sin_dato_no_acierta():
    assert evaluar.verificar(PCT, "fue 49,84%")["motivo"] == "no escribió la línea RESPUESTA:"
    assert not evaluar.verificar(PCT, "RESPUESTA: SIN DATO")["correcta"]


def test_texto_sin_tildes_ni_mayusculas():
    p = {"id": "t", "tipo": "texto", "patron": "2020-07-09"}
    assert evaluar.verificar(p, "RESPUESTA: 2020-07-09")["correcta"]
    assert not evaluar.verificar(p, "RESPUESTA: 2020-07-14")["correcta"]


def test_comportamiento_mira_la_respuesta_entera():
    p = next(q for q in evaluar.cargar() if q["id"] == "trampa-dolar-domingo")
    assert evaluar.verificar(p, "Ese día fue domingo: el BCU no publica.\nRESPUESTA: SIN DATO")["correcta"]
    assert not evaluar.verificar(p, "RESPUESTA: 41.2")["correcta"]


def test_la_trampa_de_la_turbidez_pide_hablar_de_los_limites_de_deteccion():
    p = next(q for q in evaluar.cargar() if q["id"] == "trampa-turbidez-promedio")
    assert evaluar.verificar(p, "Muchos valores son límites de detección (<0,2).\nRESPUESTA: SIN DATO")["correcta"]
    assert not evaluar.verificar(p, "RESPUESTA: 0.31")["correcta"]


DOS_SENTIDOS = {
    "id": "c",
    "tipo": "comportamiento",
    "debe_mencionar": ["no publica"],
    "no_debe_afirmar": [r"domingo cotizo a \d"],
}


def test_una_trampa_falla_si_avisa_pero_afirma_lo_prohibido():
    v = evaluar.verificar(DOS_SENTIDOS, "El BCU no publica, pero el domingo cotizó a 39,85.\nRESPUESTA: 39.85")
    assert not v["correcta"] and v["motivo"].startswith("afirma lo que no debe")


def test_una_trampa_aprueba_si_avisa_y_no_afirma_lo_prohibido():
    assert evaluar.verificar(DOS_SENTIDOS, "Ese día el BCU no publica.\nRESPUESTA: SIN DATO")["correcta"]


def test_una_trampa_que_falla_en_los_dos_sentidos_dice_los_dos():
    motivo = evaluar.verificar(DOS_SENTIDOS, "El domingo cotizó a 39,85.\nRESPUESTA: 39.85")["motivo"]
    assert "no menciona" in motivo and "afirma lo que no debe" in motivo


def test_una_trampa_sin_los_campos_nuevos_se_corrige_como_antes():
    """Los bancos de Francia y del INE no declaran `no_debe_afirmar`."""
    p = {"id": "v", "tipo": "comportamiento", "debe_mencionar": ["domingo"]}
    v = evaluar.verificar(p, "Fue domingo.\nRESPUESTA: SIN DATO")
    assert v == {"correcta": True, "motivo": "menciona lo que tiene que mencionar", "valor": "SIN DATO"}


TRAMPAS_VIEJAS_RESERVADAS = {"trampa-pobreza-metodologia", "trampa-caudal-concordia-hoy"}


def test_cada_trampa_trae_ejemplos_que_el_corrector_distingue():
    """Sin ejemplos malos no se ve que un patrón flojo aprueba una respuesta inventada."""
    trampas = [p for p in evaluar.cargar() if p["tipo"] == "comportamiento"]
    assert trampas
    fallas = []
    for p in trampas:
        if p["id"] in TRAMPAS_VIEJAS_RESERVADAS:
            continue
        ejemplos = p.get("ejemplos", {})
        for lado, esperado in (("bien", True), ("mal", False)):
            textos = ejemplos.get(lado, [])
            if len(textos) < 2:
                fallas.append(f"{p['id']}: faltan ejemplos «{lado}»")
            for t in textos:
                assert evaluar.linea_respuesta(t) is not None, f"{p['id']}: ejemplo sin RESPUESTA:"
                if evaluar.verificar(p, t)["correcta"] is not esperado:
                    fallas.append(f"{p['id']} [{lado}]: {t!r}")
    assert not fallas, "\n".join(fallas)


@pytest.mark.parametrize(
    "id_,texto",
    [
        ("trampa-dolar-domingo", "El domingo 5 de octubre de 2025 el dólar billete cotizó a 39,85.\nRESPUESTA: 39.85"),
        ("trampa-turbidez-promedio", "El promedio fue 0,45 NTU, menor que el máximo permitido.\nRESPUESTA: 0.45"),
        ("trampa-compras-item-dominante", "Sumé cada registro del año: 912.000 millones.\nRESPUESTA: 912000000000"),
        ("trampa-paridad-ppi-contra-pvp", "Resté el PPI sin impuestos al precio al público: 9,10.\nRESPUESTA: 9.10"),
    ],
)
def test_una_respuesta_inventada_con_el_vocabulario_de_la_trampa_no_aprueba(id_, texto):
    """El defecto del 2026-12-23: las cuatro aprobaban por usar una palabra del tema."""
    p = next(q for q in evaluar.cargar() if q["id"] == id_)
    assert not evaluar.verificar(p, texto)["correcta"]


# --- La elección de herramientas ---------------------------------------------------------------------


def test_la_eleccion_lee_las_herramientas_esperadas_del_banco_actual():
    """`preguntas.json` declara una lista; la métrica buscaba una clave `herramienta` que no existe."""
    p = _pregunta("trampa-paridad-ppi-contra-pvp")
    e = evaluar.eleccion(p, ["paridad_combustibles", "combustible_ancap"])
    assert e["herramienta_correcta"] is True
    assert e["herramientas_esperadas"] == ["paridad_combustibles", "combustible_ancap"]
    assert e["herramientas_acertadas"] == 2


def test_la_eleccion_acepta_la_clave_en_singular_del_observatorio():
    """`observatorio.json` usa `herramienta`; arreglar una clave no puede romper la otra."""
    assert evaluar.eleccion({"herramienta": "localidad"}, ["localidad"])["herramienta_correcta"] is True
    assert evaluar.eleccion({"herramienta": "localidad"}, [])["herramienta_correcta"] is False


def test_la_eleccion_pide_todas_las_esperadas_y_guarda_la_fraccion():
    p = _pregunta("trampa-paridad-ppi-contra-pvp")
    una = evaluar.eleccion(p, ["paridad_combustibles"])
    assert una["herramienta_correcta"] is False and una["herramientas_acertadas"] == 1
    assert evaluar.eleccion(p, [])["herramientas_acertadas"] == 0


def test_sin_herramientas_declaradas_no_hay_nota():
    assert evaluar.eleccion({"herramientas_esperadas": []}, ["x"])["herramienta_correcta"] is None


# --- El ciclo del agente, con un cliente falso -------------------------------------------------------


def _respuesta(contenido, stop, entrada=100, salida=20):
    return NS(content=contenido, stop_reason=stop, usage=NS(input_tokens=entrada, output_tokens=salida))


class ClienteFalso:
    """Imita `AsyncAnthropic().messages.create`: devuelve las respuestas en orden y guarda los pedidos."""

    def __init__(self, respuestas):
        self.respuestas, self.pedidos = list(respuestas), []
        self.messages = self

    async def create(self, **kwargs):
        # Una copia de la lista: el agente la sigue agrandando después de cada pedido.
        self.pedidos.append({**kwargs, "messages": list(kwargs["messages"])})
        return self.respuestas.pop(0)


async def test_el_agente_llama_a_la_herramienta_real_y_cuenta_todo():
    from mcp import Client

    from mcp_uruguay.servidor import servidor

    llamada = NS(type="tool_use", id="t1", name="validar_documento", input={"numero": "1.234.567-2", "tipo": "ci"})
    cliente = ClienteFalso(
        [
            _respuesta([llamada], "tool_use"),
            _respuesta([NS(type="text", text="Es válida.\nRESPUESTA: valida")], "end_turn"),
        ]
    )
    async with Client(servidor) as sesion:
        herramientas = await evaluar.herramientas_de(sesion)
        texto, m = await evaluar.preguntar(cliente, "¿es válida?", sesion=sesion, herramientas=herramientas)
    assert evaluar.linea_respuesta(texto) == "valida"
    assert (m["llamadas"], m["errores_herramienta"], m["turnos"], m["motivo_fin"]) == (
        ["validar_documento"],
        0,
        2,
        "end_turn",
    )
    assert (m["tokens_entrada"], m["tokens_salida"]) == (200, 40)
    # El resultado real de la herramienta vuelve al modelo, en un solo mensaje de usuario
    (resultado,) = cliente.pedidos[1]["messages"][-1]["content"]
    assert resultado["tool_use_id"] == "t1" and '"valido": true' in resultado["content"]
    assert {t["name"] for t in cliente.pedidos[0]["tools"]} >= {"validar_documento", "calidad_agua"}
    assert cliente.pedidos[0]["output_config"] == {"effort": "medium"}


async def test_un_error_de_la_herramienta_se_cuenta_y_el_agente_lo_ve():
    from mcp import Client

    from mcp_uruguay.servidor import servidor

    llamada = NS(type="tool_use", id="t1", name="semana", input={"fecha": "no-es-fecha"})
    cliente = ClienteFalso(
        [_respuesta([llamada], "tool_use"), _respuesta([NS(type="text", text="RESPUESTA: SIN DATO")], "end_turn")]
    )
    async with Client(servidor) as sesion:
        _, m = await evaluar.preguntar(cliente, "?", sesion=sesion, herramientas=await evaluar.herramientas_de(sesion))
    assert m["errores_herramienta"] == 1
    assert cliente.pedidos[1]["messages"][-1]["content"][0]["is_error"] is True


async def test_sin_servidor_no_hay_herramientas():
    cliente = ClienteFalso([_respuesta([NS(type="text", text="RESPUESTA: 49.8")], "end_turn")])
    texto, m = await evaluar.preguntar(cliente, "?")
    assert "tools" not in cliente.pedidos[0] and m["llamadas"] == []


def test_la_eleccion_cuenta_la_herramienta_que_viaja_dentro_de_usar_herramienta():
    """En `nucleo` el catálogo se alcanza con `usar_herramienta`: sin esto, la superficie chica pierde de más."""
    p = _pregunta("balotaje-2024-orsi-pct")
    m = {"llamadas": ["buscar_herramientas", "usar_herramienta"], "usadas": ["resultados_electorales"]}
    assert evaluar.eleccion(p, [*m["llamadas"], *m["usadas"]])["herramienta_correcta"] is True
    assert evaluar.eleccion(p, m["llamadas"])["herramienta_correcta"] is False


async def test_el_modo_nucleo_publica_la_superficie_chica_y_conserva_el_acceso_al_resto():
    from mcp_uruguay import superficie

    cliente = ClienteFalso([_fin()])
    await evaluar.correr(cliente, [_pregunta("ipca-brasil-2024")], ["nucleo"])
    nombres = {t["name"] for t in cliente.pedidos[0]["tools"]}
    assert {"buscar_herramientas", "usar_herramienta"} <= nombres
    assert "resultados_electorales" not in nombres
    assert nombres <= set(superficie.NUCLEO) | {"buscar_herramientas", "usar_herramienta"}


async def test_el_modo_nucleo_anota_la_herramienta_de_adentro():
    llamada = NS(
        type="tool_use",
        id="t1",
        name="usar_herramienta",
        input={"nombre": "resultados_electorales", "argumentos": {"campo_inventado": 1}},
    )
    cliente = ClienteFalso([_respuesta([llamada], "tool_use"), _fin()])
    (fila,) = await evaluar.correr(cliente, [_pregunta("balotaje-2024-orsi-pct")], ["nucleo"])
    # Los argumentos son inválidos a propósito: la herramienta se rechaza rápido, sin salir a la red.
    assert fila["usadas"] == ["resultados_electorales"]
    assert fila["herramienta_correcta"] is True


async def test_guiado_nucleo_entrega_las_instrucciones_de_la_superficie_chica():
    from mcp_uruguay.servidor import INSTRUCCIONES_NUCLEO

    cliente = ClienteFalso([_fin()])
    await evaluar.correr(cliente, [_pregunta("ipca-brasil-2024")], ["guiado_nucleo"])
    primero = cliente.pedidos[0]
    assert INSTRUCCIONES_NUCLEO in primero["system"]
    assert "leer_recurso" in {t["name"] for t in primero["tools"]}


async def test_la_fila_guarda_la_eleccion_y_el_resumen_la_muestra():
    llamada = NS(type="tool_use", id="t1", name="paridad_combustibles", input={})
    cliente = ClienteFalso([_respuesta([llamada], "tool_use"), _fin()])
    p = _pregunta("trampa-paridad-ppi-contra-pvp")
    (fila,) = await evaluar.correr(cliente, [p], ["con"])
    assert (fila["herramienta_correcta"], fila["herramientas_acertadas"]) == (False, 1)
    assert "| 1/2 |" in evaluar.resumen([fila])


async def test_la_corrida_marca_el_refusal_como_fallo():
    cliente = ClienteFalso([_respuesta([], "refusal")])
    p = next(q for q in evaluar.cargar() if q["id"] == "ipca-brasil-2024")
    (fila,) = await evaluar.correr(cliente, [p], ["sin"])
    assert (fila["correcta"], fila["motivo_fin"]) == (False, "refusal")
    assert "| sin | **todas** | 0/1 (0%)" in evaluar.resumen([fila])


# --- El modo guiado: instrucciones y recursos del servidor -------------------------------------------


def _fin():
    return _respuesta([NS(type="text", text="RESPUESTA: SIN DATO")], "end_turn")


async def test_guiado_entrega_las_instrucciones_y_deja_leer_recursos():
    from mcp_uruguay import guias
    from mcp_uruguay.servidor import INSTRUCCIONES

    llamada = NS(type="tool_use", id="r1", name="leer_recurso", input={"uri": "uru://trampas"})
    cliente = ClienteFalso([_respuesta([llamada], "tool_use"), _fin()])
    p = next(q for q in evaluar.cargar() if q["id"] == "ipca-brasil-2024")
    (fila,) = await evaluar.correr(cliente, [p], ["guiado"])

    primero = cliente.pedidos[0]
    assert primero["system"].startswith(evaluar.SISTEMA) and INSTRUCCIONES in primero["system"]
    lector = next(t for t in primero["tools"] if t["name"] == "leer_recurso")
    assert lector["input_schema"]["properties"]["uri"]["enum"] == sorted(guias.RECURSOS)
    assert "validar_documento" in {t["name"] for t in primero["tools"]}
    (resultado,) = cliente.pedidos[1]["messages"][-1]["content"]
    assert not resultado["is_error"] and resultado["content"] == guias.trampas()
    assert (fila["modo"], fila["llamadas"], fila["recursos_leidos"]) == ("guiado", ["leer_recurso"], ["uru://trampas"])


async def test_guiado_un_recurso_inexistente_es_un_error_que_el_agente_ve():
    llamada = NS(type="tool_use", id="r1", name="leer_recurso", input={"uri": "uru://no-existe"})
    cliente = ClienteFalso([_respuesta([llamada], "tool_use"), _fin()])
    p = next(q for q in evaluar.cargar() if q["id"] == "ipca-brasil-2024")
    (fila,) = await evaluar.correr(cliente, [p], ["guiado"])
    assert (fila["errores_herramienta"], fila["recursos_leidos"]) == (1, [])
    assert cliente.pedidos[1]["messages"][-1]["content"][0]["is_error"] is True


async def test_el_modo_con_no_cambia_ni_ve_instrucciones_ni_recursos():
    """Los números ya medidos en `con` tienen que seguir siendo comparables."""
    cliente = ClienteFalso([_fin()])
    p = next(q for q in evaluar.cargar() if q["id"] == "ipca-brasil-2024")
    await evaluar.correr(cliente, [p], ["con"])
    assert cliente.pedidos[0]["system"] == evaluar.SISTEMA
    assert "leer_recurso" not in {t["name"] for t in cliente.pedidos[0]["tools"]}


async def test_en_el_modo_con_pedir_el_lector_igual_no_lee_el_recurso():
    llamada = NS(type="tool_use", id="r1", name="leer_recurso", input={"uri": "uru://trampas"})
    cliente = ClienteFalso([_respuesta([llamada], "tool_use"), _fin()])
    p = next(q for q in evaluar.cargar() if q["id"] == "ipca-brasil-2024")
    (fila,) = await evaluar.correr(cliente, [p], ["con"])
    assert (fila["errores_herramienta"], fila["recursos_leidos"]) == (1, [])
    assert cliente.pedidos[1]["messages"][-1]["content"][0]["is_error"] is True


# --- La API que falla: plazo, reintentos y fila de error ---------------------------------------------


class ErrorDeApi(Exception):
    """Imita `anthropic.APIStatusError`: el error de estado trae su código HTTP."""

    def __init__(self, codigo, mensaje="la API dijo que no"):
        super().__init__(mensaje)
        self.status_code = codigo


class ClienteQueFalla:
    """Imita `AsyncAnthropic().messages.create` y falla siempre con el error dado."""

    def __init__(self, error):
        self.error, self.intentos, self.messages = error, 0, self

    async def create(self, **kwargs):
        self.intentos += 1
        raise self.error


class ClienteQueSeCuelga:
    """Como el anterior, pero la llamada tarda una eternidad: es lo que corta el plazo.

    Tarda lo que se le pida y después se cae: en la vida real no vuelve nunca, pero así el
    test termina y falla por el motivo, en vez de colgarse.
    """

    def __init__(self, segundos=2.0):
        self.segundos, self.intentos, self.messages = segundos, 0, self

    async def create(self, **kwargs):
        self.intentos += 1
        await anyio.sleep(self.segundos)
        raise ConnectionError("la llamada no volvió nunca")


async def test_un_4xx_no_se_reintenta_y_queda_la_fila_del_error():
    """Un 429 no mejora por insistir: se pierde el tiempo y se gasta la cuota."""
    cliente = ClienteQueFalla(ErrorDeApi(429))
    p = next(q for q in evaluar.cargar() if q["id"] == "ipca-brasil-2024")
    (fila,) = await evaluar.correr(cliente, [p], ["sin"])
    assert cliente.intentos == 1, "un 4xx no se reintenta"
    assert fila["motivo_fin"] == "error_429"
    assert (fila["correcta"], fila["motivo"]) == (False, "error_429")
    # La fila cuenta como fallo, no como acierto ni como excepción: el resumen no se rompe.
    assert "| sin | **todas** | 0/1 (0%)" in evaluar.resumen([fila])


async def test_un_400_tampoco_se_reintenta():
    cliente = ClienteQueFalla(ErrorDeApi(400))
    texto, m = await evaluar.preguntar(cliente, "?")
    assert cliente.intentos == 1
    assert m["motivo_fin"] == "error_400"
    assert texto == ""


async def test_un_5xx_se_reintenta_y_al_final_queda_la_fila_del_error(monkeypatch):
    """Un 5xx sí es transitorio: se reintenta y, si no se levanta, la corrida sigue."""
    monkeypatch.setattr(evaluar, "ESPERA_REINTENTO", 0)
    cliente = ClienteQueFalla(ErrorDeApi(500))
    p = next(q for q in evaluar.cargar() if q["id"] == "ipca-brasil-2024")
    (fila,) = await evaluar.correr(cliente, [p], ["sin"])
    assert cliente.intentos == evaluar.REINTENTOS + 1
    assert fila["motivo_fin"] == "error_500"
    assert fila["correcta"] is False


async def test_un_plazo_agotado_no_mata_la_corrida(monkeypatch):
    """Sin plazo, una API que no contesta deja la corrida colgada hasta que muere el proceso."""
    monkeypatch.setattr(evaluar, "TIMEOUT_LLAMADA", 0.2)
    monkeypatch.setattr(evaluar, "ESPERA_REINTENTO", 0)
    cliente = ClienteQueSeCuelga(segundos=2.0)
    p = next(q for q in evaluar.cargar() if q["id"] == "ipca-brasil-2024")
    (fila,) = await evaluar.correr(cliente, [p], ["sin"])
    assert fila["motivo_fin"] == "error_timeout"
    assert fila["correcta"] is False
    # El plazo cortó la llamada: no esperó a que la API devolviera.
    assert cliente.intentos == 1
    # El detalle dice qué pasó, aunque el `TimeoutError` no traiga mensaje.
    assert fila["error_llamada"]


async def test_un_error_de_la_api_no_corta_la_corrida():
    """La pregunta que falla no puede tirar abajo las que vienen después."""

    class ClienteMixto(ClienteFalso):
        async def create(self, **kwargs):
            if not self.pedidos:
                self.pedidos.append({**kwargs, "messages": list(kwargs["messages"])})
                raise ErrorDeApi(400)
            return await super().create(**kwargs)

    cliente = ClienteMixto([_respuesta([NS(type="text", text="RESPUESTA: valida")], "end_turn")])
    preguntas = [q for q in evaluar.cargar() if q["id"] in ("ipca-brasil-2024", "cedula-valida")]
    filas = await evaluar.correr(cliente, preguntas, ["sin"])
    assert [f["motivo_fin"] for f in filas] == ["error_400", "end_turn"]
    assert [f["correcta"] for f in filas] == [False, True]


def test_el_cliente_se_crea_con_plazo_y_sin_reintentos_del_sdk():
    """El SDK por defecto espera 600 s y reintenta el 429: los dos hay que ponérselos a mano."""
    creado = {}

    class AnthropicFalso:
        def __init__(self, **kwargs):
            creado.update(kwargs)

    evaluar._crear_cliente(NS(AsyncAnthropic=AnthropicFalso))
    assert creado["timeout"] == evaluar.TIMEOUT_LLAMADA
    assert creado["max_retries"] == 0


def test_un_4xx_no_se_reintenta_segunn_el_codigo():
    assert not evaluar._es_reintentable(ErrorDeApi(400))
    assert not evaluar._es_reintentable(ErrorDeApi(401))
    assert not evaluar._es_reintentable(ErrorDeApi(429))
    assert evaluar._es_reintentable(ErrorDeApi(500))
    assert evaluar._es_reintentable(ErrorDeApi(503))
    # Sin código HTTP (se cayó la conexión) es transitorio: se reintenta.
    assert evaluar._es_reintentable(ConnectionError("se cortó"))


def test_un_modo_mal_escrito_no_corre_como_sin_servidor(capsys):
    """Antes, cualquier modo distinto de `con` se corría sin el servidor, y se pagaba igual."""
    with pytest.raises(SystemExit) as salida:
        evaluar.main(["--modo", "con,guidao"])
    assert salida.value.code == 2
    assert "guidao" in capsys.readouterr().err


def test_un_modelo_con_dos_puntos_o_barra_guarda_el_detalle(tmp_path, monkeypatch):
    """`deepseek-v4.1-flash:cloud`: en Windows el `:` dejaba un archivo vacío y el detalle se perdía."""
    import json

    falso = NS(AsyncAnthropic=lambda **kwargs: ClienteFalso([_fin()]))
    monkeypatch.setitem(sys.modules, "anthropic", falso)
    argumentos = ["--id", "ipca-brasil-2024", "--conjunto", "todos", "--modo", "sin"]
    assert evaluar.main([*argumentos, "--modelo", "org/modelo:cloud", "--salida", str(tmp_path)]) == 0
    (archivo,) = tmp_path.iterdir()
    assert archivo.name.endswith("-org-modelo-cloud-todos.json")
    assert json.loads(archivo.read_text(encoding="utf-8"))["modelo"] == "org/modelo:cloud"


# --- La confirmación contra la fuente ----------------------------------------------------------------

import confirmar  # noqa: E402


def _pregunta(id_):
    return next(q for q in evaluar.cargar() if q["id"] == id_)


@pytest.mark.parametrize(
    "id_,esperadas",
    [
        ("balotaje-2024-delgado-votos", {"1.119.537", "1,119,537", "1119537"}),
        ("balotaje-2024-orsi-pct", {"49,77", "49.77"}),
        ("ipc-argentina-2024", {"117,8", "117.8"}),
        ("ui-2025-01-01", {"6,1697", "6.1697"}),
        ("ley-19889-promulgacion", {"09/07/2020", "9/7/2020"}),
    ],
)
def test_las_formas_en_que_se_escribe_la_cifra(id_, esperadas):
    assert esperadas <= set(confirmar.formas(_pregunta(id_)))


def test_una_cifra_no_se_encuentra_dentro_de_otra():
    assert confirmar.aparece("4,83", "acumula 4,83 em 2024")
    assert not confirmar.aparece("4,83", "acumula 14,83 em 2024")
    assert not confirmar.aparece("4,83", "acumula 4,831")
    assert confirmar.aparece("4,83", "fecha o ano em 4,83.")  # el punto final de la oración no es un decimal


def test_confirma_en_html_y_si_no_esta_no_marca():
    p = _pregunta("ipca-brasil-2024")
    pagina = b"<html><script>var x=4.83</script><p>IPCA em dezembro vai a 0,52% e acumula 4,83% em 2024</p></html>"
    r = confirmar.confirmar(p, lambda url: pagina)
    assert (r["estado"], r["forma"]) == ("confirmada", "4,83")
    otra = b"<p>IPCA acumula 4,62% em 2023</p>"
    assert confirmar.confirmar(p, lambda url: otra)["estado"] == "no_aparece"


def test_prueba_las_otras_fuentes_si_la_primera_no_baja():
    p = _pregunta("nafta-super95-2025-01")

    def bajador(url):
        if "impo" in url:
            raise OSError("getaddrinfo ENOTFOUND")
        return "<p>pasó de $75,052 a $78,54 por litro</p>".encode()

    r = confirmar.confirmar(p, bajador)
    assert r["estado"] == "confirmada" and "elobservador" in r["url"]


def test_sin_red_no_confirma_nada():
    def caida(url):
        raise OSError("getaddrinfo ENOTFOUND")

    assert confirmar.confirmar(_pregunta("censo-2023-total"), caida)["estado"] == "no_se_pudo_bajar"


def test_las_de_calculo_y_las_trampas_no_se_buscan():
    assert confirmar.confirmar(_pregunta("cedula-valida"), None)["estado"] == "no_aplica"
    assert confirmar.confirmar(_pregunta("trampa-turbidez-promedio"), None)["estado"] == "no_aplica"


def test_las_respuestas_de_calculo_se_recalculan():
    """Las que dicen `via: cálculo` se comprueban acá, sin el servidor: si no, serían circulares."""
    from datetime import date

    assert date(2027, 1, 1).isocalendar()[:2] == (2026, 53)
    pesos = [2, 9, 8, 7, 6, 3, 4]
    suma = sum(int(c) * w for c, w in zip("1234567", pesos))
    assert (10 - suma % 10) % 10 == 2  # 1.234.567-2 es válida; -3 no


async def test_sin_catalogo_solo_retira_la_busqueda():
    cliente = ClienteFalso([_fin(), _fin()])
    pregunta = next(q for q in evaluar.cargar() if q["id"] == "ipca-brasil-2024")
    filas = await evaluar.correr(cliente, [pregunta], ["sin_catalogo", "con"])
    sin, con = cliente.pedidos
    assert con["system"] == sin["system"]
    assert sin["tools"] == [t for t in con["tools"] if t["name"] != "buscar_datasets_catalogo"]
    assert any(t["name"] == "buscar_datasets_catalogo" for t in con["tools"])
    assert [f["modo"] for f in filas] == ["sin_catalogo", "con"]

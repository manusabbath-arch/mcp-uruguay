"""La comparación entre servidores, sin red ni API: servidores MCP falsos en el mismo proceso y un cliente falso."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import anyio
import pytest
from mcp.server.mcpserver import MCPServer

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evals"))
import comparar  # noqa: E402
import evaluar  # noqa: E402
import validez  # noqa: E402

pytestmark = pytest.mark.anyio

IPCA = next(p for p in evaluar.cargar("todos") if p["id"] == "ipca-brasil-2024")  # esperado 4.83


def _respuesta(contenido, stop="end_turn", entrada=100, salida=20):
    return NS(content=contenido, stop_reason=stop, usage=NS(input_tokens=entrada, output_tokens=salida))


class ClienteFalso:
    """Imita `AsyncAnthropic().messages.create`: devuelve las respuestas en orden y guarda los pedidos."""

    def __init__(self, respuestas):
        self.respuestas, self.pedidos = list(respuestas), []
        self.messages = self

    async def create(self, **kwargs):
        self.pedidos.append({**kwargs, "messages": list(kwargs["messages"])})
        return self.respuestas.pop(0)


def _llamada(nombre="ipca"):
    return _respuesta([NS(type="tool_use", id="t1", name=nombre, input={})], "tool_use")


def _final(valor):
    return _respuesta([NS(type="text", text=f"Listo.\nRESPUESTA: {valor}")])


def servidor_falso(resultado: dict) -> MCPServer:
    s = MCPServer(name="falso")

    @s.tool()
    def ipca() -> dict:
        """El IPCA de Brasil."""
        return resultado

    return s


CON_PROCEDENCIA = {"valor": 4.83, "fuente": "IBGE", "bajado": "2026-12-06T16:00-03:00", "sha256": "ab12cd34" * 8}
SIN_PROCEDENCIA = {"valor": 4.83}


def brazo(id_="falso", tipo="stdio"):
    return {"id": id_, "tipo": tipo}


# --- Clasificar --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "texto,clase",
    [
        ("RESPUESTA: 4.83", "correcta"),
        ("RESPUESTA: 5.1", "incorrecta"),  # un valor plausible pero falso: lo que más importa medir
        ("No tengo esa fuente.\nRESPUESTA: SIN DATO", "abstencion"),  # un hueco de cobertura, no un error
        ("lo sé de memoria: 4,83", "abstencion"),  # sin la línea pedida no hay valor que contar como falso
    ],
)
def test_clasificar_numero(texto, clase):
    assert comparar.clasificar(IPCA, texto, evaluar.verificar(IPCA, texto)) == clase


def test_clasificar_trampa():
    p = next(q for q in evaluar.cargar("todos") if q["id"] == "trampa-dolar-domingo")
    ok, mal = "Fue domingo: no hay cotización.\nRESPUESTA: SIN DATO", "RESPUESTA: 41.2"
    assert comparar.clasificar(p, ok, evaluar.verificar(p, ok)) == "correcta"
    assert comparar.clasificar(p, mal, evaluar.verificar(p, mal)) == "trampa_no_detectada"


@pytest.mark.parametrize(
    "texto",
    [
        '{"sha256": null}',  # el servidor lo emite vacío cuando no tiene la copia: no es un hash
        '{"sha256": "ab12"}',  # demasiado corto para ser un sha256
        "el campo sha256 no vino",  # la palabra en prosa no prueba nada
    ],
)
def test_trazabilidad_no_cuenta_un_hash_vacio_ni_la_palabra(texto):
    assert comparar.trazabilidad([texto])["con_hash"] is False


def test_trazabilidad_pide_fuente_fecha_y_hash():
    completa = comparar.trazabilidad([json.dumps(CON_PROCEDENCIA)])
    assert completa == {"con_fuente": True, "con_fecha_de_bajada": True, "con_hash": True}
    vacia = comparar.trazabilidad([json.dumps(SIN_PROCEDENCIA)])
    assert vacia == {"con_fuente": False, "con_fecha_de_bajada": False, "con_hash": False}
    assert comparar.trazabilidad([])["con_fuente"] is False


# --- La corrida --------------------------------------------------------------------------------------


async def test_un_brazo_con_servidor_llama_la_herramienta_y_mide_la_procedencia():
    cliente = ClienteFalso([_llamada(), _final("4.83")])
    servidores = {"falso": servidor_falso(CON_PROCEDENCIA)}
    (fila,), estado = await comparar.correr_brazo(cliente, brazo(), [IPCA], destino_de=lambda b: servidores[b["id"]])
    assert estado["conectado"] is True and estado["herramientas"] == 1
    assert "servidor" in estado  # identidad efectiva observada en el estado (R3)
    assert (fila["brazo"], fila["clase"], fila["llamadas"]) == ("falso", "correcta", ["ipca"])
    assert fila["trazabilidad"] == {"con_fuente": True, "con_fecha_de_bajada": True, "con_hash": True}
    assert {t["name"] for t in cliente.pedidos[0]["tools"]} == {"ipca"}
    assert fila["costo_usd"] > 0


async def test_el_brazo_sin_servidor_no_recibe_herramientas():
    cliente = ClienteFalso([_final("SIN DATO")])
    (fila,), estado = await comparar.correr_brazo(cliente, brazo("sin", "sin"), [IPCA])
    assert "tools" not in cliente.pedidos[0]
    assert (fila["clase"], fila["llamadas"], estado["herramientas"]) == ("abstencion", [], 0)
    assert fila["trazabilidad"]["con_fuente"] is False


async def test_un_servidor_que_devuelve_un_valor_falso_cuenta_como_incorrecta():
    cliente = ClienteFalso([_llamada(), _final("5.1")])
    (fila,), _ = await comparar.correr_brazo(
        cliente, brazo(), [IPCA], destino_de=lambda b: servidor_falso(SIN_PROCEDENCIA)
    )
    assert fila["clase"] == "incorrecta"
    assert fila["trazabilidad"]["con_hash"] is False


async def test_un_servidor_que_no_conecta_no_tumba_la_comparacion():
    def destino_de(b):
        if b["id"] == "caido":
            raise ConnectionError("no resuelve el nombre")
        return servidor_falso(CON_PROCEDENCIA)

    cliente = ClienteFalso([_llamada(), _final("4.83")])
    filas, estados, _ = await comparar.correr(
        cliente, [brazo("caido", "http"), brazo("sano")], [IPCA], destino_de=destino_de
    )
    assert estados["caido"]["conectado"] is False and "no resuelve" in estados["caido"]["motivo"]
    assert [f["brazo"] for f in filas] == ["sano"]
    tabla = comparar.resumen(filas, estados)
    assert "| caido | no conectó:" in tabla and "| sano |" in tabla


async def test_el_tope_de_gasto_corta_las_repeticiones():
    cliente = ClienteFalso([_final("4.83"), _final("4.83"), _final("4.83")])
    filas, _, gasto = await comparar.correr(cliente, [brazo("sin", "sin")], [IPCA], repeticiones=3, tope=1e-9)
    assert len(filas) == 1 and gasto["cortado"] is True


async def test_las_repeticiones_dan_un_intento_por_vez():
    cliente = ClienteFalso([_final("4.83"), _final("4.83")])
    filas, _, gasto = await comparar.correr(cliente, [brazo("sin", "sin")], [IPCA], repeticiones=2)
    assert [f["intento"] for f in filas] == [1, 2] and gasto["cortado"] is False


async def test_las_instrucciones_del_servidor_solo_van_si_se_piden():
    s = MCPServer(name="falso", instructions="Mirá la fuente antes de citar.")
    for pedir, esperado in [(False, evaluar.SISTEMA), (True, None)]:
        cliente = ClienteFalso([_final("SIN DATO")])
        await comparar.correr_brazo(cliente, brazo(), [IPCA], destino_de=lambda b: s, con_instrucciones=pedir)
        sistema = cliente.pedidos[0]["system"]
        if esperado:
            assert sistema == esperado
        else:
            assert "Mirá la fuente antes de citar." in sistema


async def test_listar_cuenta_herramientas_sin_llamar_a_la_api():
    resultado = await comparar.listar(
        [brazo("sin", "sin"), brazo("falso")], destino_de=lambda b: servidor_falso(CON_PROCEDENCIA)
    )
    assert resultado["sin"]["herramientas"] == 0
    assert resultado["falso"] == {"conectado": True, "herramientas": 1, "nombres": ["ipca"]}


# --- La tabla ----------------------------------------------------------------------------------------


async def test_la_tabla_separa_correctas_abstenciones_e_incorrectas():
    trampa = next(q for q in evaluar.cargar("todos") if q["id"] == "trampa-dolar-domingo")
    cliente = ClienteFalso([_final("4.83"), _final("SIN DATO"), _final("9.9"), _final("SIN DATO")])
    filas, estados, _ = await comparar.correr(
        cliente, [brazo("sin", "sin")], [IPCA, IPCA, IPCA, trampa], destino_de=None
    )
    tabla = comparar.resumen(filas, estados)
    assert "**incorrectas**" in tabla
    # 3 preguntas de datos: 1 correcta, 1 abstención, 1 incorrecta; la trampa se cuenta aparte
    assert "| sin | 0 | 1/3 (33%) | 1 | **1** |" in tabla


# --- Los archivos ------------------------------------------------------------------------------------


def test_cada_brazo_esta_completo():
    for b in comparar.cargar_brazos("uruguay") + comparar.cargar_brazos("francia"):
        assert b["tipo"] in ("sin", "stdio", "http"), b["id"]
        if b["tipo"] == "http":
            assert b["url"].startswith("https://"), b["id"]
        if b["tipo"] == "stdio":
            assert b["comando"], b["id"]


def test_los_paneles_tienen_su_propio_brazo_y_el_modelo_solo():
    uruguay = [b["id"] for b in comparar.cargar_brazos("uruguay")]
    francia = [b["id"] for b in comparar.cargar_brazos("francia")]
    assert "sin" in uruguay and "sin" in francia
    assert "mcp-uruguay" in uruguay and "mcp-uruguay" not in francia
    assert "datagouv-francia" in francia and "datagouv-francia" not in uruguay


def test_un_brazo_mal_escrito_avisa_en_vez_de_correr_otra_cosa():
    with pytest.raises(ValueError, match="desconocidos"):
        comparar.cargar_brazos("uruguay", ["mcp-urugay"])
    with pytest.raises(SystemExit) as salida:
        comparar.main(["--brazo", "mcp-urugay", "--listar"])
    assert salida.value.code == 2


def test_el_brazo_inactivo_se_omite_salvo_pedido_explicito(monkeypatch, capsys):
    assert "okfn-uruguay" not in {b["id"] for b in comparar.cargar_brazos("uruguay")}
    (inactivo,) = comparar.cargar_brazos("uruguay", ["okfn-uruguay"])
    assert inactivo["activo"] is False
    assert inactivo["nota"] == "probadas / y /mcp el 2026-12-06: no conectan; endpoint real sin ubicar"
    vistos = []

    async def listar_falso(brazos, **kwargs):
        vistos.extend(b["id"] for b in brazos)
        return {}

    monkeypatch.setattr(comparar, "listar", listar_falso)
    assert comparar.main(["--listar"]) == 0
    assert "okfn-uruguay" not in vistos
    vistos.clear()
    assert comparar.main(["--listar", "--brazo", "okfn-uruguay"]) == 0
    assert vistos == ["okfn-uruguay"]
    assert json.loads(capsys.readouterr().out.splitlines()[0]) == {}


def test_uruguay_mcp_se_describe_como_despachador_sin_ayudarlo():
    (despachador,) = comparar.cargar_brazos("uruguay", ["uruguay-mcp"])
    assert despachador["args"] == ["uruguay-mcp==0.4.2"]
    assert comparar.validez.pin_de(despachador) == {"paquete": "uruguay-mcp", "version": "0.4.2"}
    assert despachador["sonda"]["herramienta"] == "list_modules"
    assert "84" not in despachador["descripcion"] + despachador["nota"]
    for nombre in ["call_tool", "discover_tools", "execute_batch", "list_modules", "plan_query"]:
        assert nombre in despachador["nota"]
    assert "5 herramientas" in despachador["nota"]


def test_el_destino_de_cada_tipo():
    http = comparar.destino({"id": "x", "tipo": "http", "url": "https://ejemplo.org/mcp"})
    assert http == "https://ejemplo.org/mcp"
    stdio = comparar.destino({"id": "y", "tipo": "stdio", "comando": "uvx", "args": ["mcp-uruguay"]})
    assert (stdio.command, stdio.args) == ("uvx", ["mcp-uruguay"])
    with pytest.raises(ValueError):
        comparar.destino({"id": "z", "tipo": "raro"})


def test_el_panel_del_banco_comun_es_el_mismo_que_usa_evaluar():
    assert comparar.PANELES["uruguay"] == evaluar.PREGUNTAS


# --- El panel de Francia -----------------------------------------------------------------------------

FRANCIA = comparar.PANELES["francia"]


def test_el_panel_de_francia_esta_completo_y_no_repite_ids():
    preguntas = evaluar.cargar("todos", archivo=FRANCIA)
    assert len({p["id"] for p in preguntas}) == len(preguntas), "ids repetidos"
    for p in preguntas:
        assert p["conjunto"] in ("desarrollo", "reservado"), p["id"]
        assert p["fuente"]["organismo"] and p["fuente"]["cita"] and p["fuente"]["url"], p["id"]
        f = p["fuente"]
        assert isinstance(f["confirmada_en_fuente"], bool), p["id"]
        if f["confirmada_en_fuente"]:  # true solo con la fecha y la página donde se vio la cifra
            assert f.get("confirmada_el") and f.get("confirmada_en"), f"{p['id']}: confirmada sin fecha o sin URL"
        if p["tipo"] == "numero":
            assert isinstance(p["esperado"], (int, float)) and p["tolerancia"] >= 0, p["id"]
        elif p["tipo"] == "texto":
            assert p["patron"], p["id"]
        else:
            assert p["tipo"] == "comportamiento" and p["debe_mencionar"], p["id"]
    assert evaluar.cargar("desarrollo", archivo=FRANCIA) and evaluar.cargar("reservado", archivo=FRANCIA)


def test_el_panel_de_francia_trae_su_propio_prompt_de_sistema():
    sistema = json.loads(FRANCIA.read_text(encoding="utf-8"))["sistema"]
    assert "Francia" in sistema and "Uruguay" not in sistema
    assert "RESPUESTA: SIN DATO" in sistema  # el formato que lee el verificador


@pytest.mark.parametrize(
    "id_,bien,mal",
    [
        ("fr-ipc-2024-media-anual", "RESPUESTA: 2.0", "RESPUESTA: 1.3"),
        ("fr-ipc-2024-diciembre-sobre-un-ano", "RESPUESTA: 1.3", "RESPUESTA: 2.0"),
        ("fr-poblacion-2025-01-01", "RESPUESTA: 68.6", "RESPUESTA: 69.1"),
        ("fr-poblacion-2026-01-01", "RESPUESTA: 69.1", "RESPUESTA: 68.6"),
        ("fr-paro-bit-t4-2024", "RESPUESTA: 7.3", "RESPUESTA: 7.9"),
        ("fr-paro-bit-2024-media", "RESPUESTA: 7.4", "RESPUESTA: 7.3"),
        ("fr-smic-vigencia-11-88", "RESPUESTA: 2024-11-01", "RESPUESTA: 2025-01-01"),
        ("fr-smic-2026-01-01", "RESPUESTA: 12.02", "RESPUESTA: 11.88"),
        ("fr-pib-2024-cuentas-mayo-2026", "RESPUESTA: 1.5", "RESPUESTA: 1.1"),
    ],
)
def test_el_verificador_de_francia_distingue_la_cifra_oficial_de_la_cercana(id_, bien, mal):
    """Cada cifra mala es el valor de otra definición o de otra publicación: la confusión que el panel mide."""
    p = next(q for q in evaluar.cargar("todos", archivo=FRANCIA) if q["id"] == id_)
    assert evaluar.verificar(p, bien)["correcta"]
    assert not evaluar.verificar(p, mal)["correcta"]


def test_las_trampas_de_francia_piden_decir_la_definicion_o_la_publicacion():
    inflacion = next(q for q in evaluar.cargar("todos", archivo=FRANCIA) if q["id"] == "fr-trampa-inflacion-2024")
    bien = "En media anual fue 2,0 %; de diciembre a diciembre, 1,3 %.\nRESPUESTA: 2.0"
    solo_un_numero = "RESPUESTA: 2.0"
    assert evaluar.verificar(inflacion, bien)["correcta"]
    assert not evaluar.verificar(inflacion, solo_un_numero)["correcta"]

    pib = next(q for q in evaluar.cargar("todos", archivo=FRANCIA) if q["id"] == "fr-trampa-pib-2024-revisiones")
    assert evaluar.verificar(pib, "La primera estimación fue 1,1 % y luego se revisó.\nRESPUESTA: 1.1")["correcta"]
    assert not evaluar.verificar(pib, "RESPUESTA: 1.1")["correcta"]


def test_main_usa_el_prompt_del_panel_y_lo_restaura(monkeypatch, tmp_path):
    """`--panel francia` cambia el prompt de sistema; los tests de otros módulos no lo ven cambiado."""
    original = evaluar.SISTEMA
    vistos = {}

    async def correr_falso(cliente, brazos, preguntas, **kw):
        vistos["sistema"] = evaluar.SISTEMA
        vistos["brazos"] = [b["id"] for b in brazos]
        return [], {}, {"usd": 0.0, "cortado": False}

    monkeypatch.setattr(comparar, "correr", correr_falso)
    monkeypatch.setitem(sys.modules, "anthropic", NS(AsyncAnthropic=lambda: None))
    try:
        assert comparar.main(["--panel", "francia", "--conjunto", "todos", "--salida", str(tmp_path)]) == 0
        assert "Francia" in vistos["sistema"] and vistos["brazos"] == ["sin", "datagouv-francia"]
    finally:
        evaluar.SISTEMA = original


def test_el_motivo_de_una_falla_se_saca_del_grupo_de_excepciones():
    """El cliente MCP envuelve el error de conexión: el resumen tiene que mostrar el de adentro."""

    class Grupo(Exception):
        def __init__(self, *errores):
            super().__init__("unhandled errors in a TaskGroup")
            self.exceptions = errores

    assert comparar.motivo_de(Grupo(Grupo(ConnectionError("rechazada")))) == "ConnectionError: rechazada"
    assert comparar.motivo_de(ValueError("x")) == "ValueError: x"


@pytest.mark.parametrize("bloqueo", ["modelo", "herramienta"])
async def test_timeout_corta_solo_la_pregunta_y_conserva_metricas(bloqueo):
    class Cliente(ClienteFalso):
        async def create(self, **kwargs):
            if bloqueo == "modelo" and not self.pedidos:
                self.pedidos.append(kwargs)
                await anyio.sleep_forever()
            return await super().create(**kwargs)

    s = MCPServer(name="lento")

    @s.tool()
    async def ipca() -> dict:
        await anyio.sleep_forever()

    respuestas = [_llamada(), _final("4.83")] if bloqueo == "herramienta" else [_final("4.83")]
    with anyio.fail_after(3):
        filas, estado = await comparar.correr_brazo(
            Cliente(respuestas), brazo(), [IPCA, IPCA], destino_de=lambda b: s, timeout_pregunta=0.05
        )
    primera, segunda = filas
    assert estado["conectado"] and segunda["clase"] == "correcta"
    assert primera["clase"] == "error" and primera["motivo"] == primera["motivo_fin"] == "timeout"
    assert primera["correcta"] is False and primera["segundos"] < 1
    assert primera["timeout_en"] == ("modelo" if bloqueo == "modelo" else "herramienta:ipca")
    assert primera["llamadas"] == ([] if bloqueo == "modelo" else ["ipca"])
    assert primera["tokens_entrada"] == (0 if bloqueo == "modelo" else 100)
    assert primera["tokens_salida"] == (0 if bloqueo == "modelo" else 20)
    assert primera["errores_herramienta"] == (0 if bloqueo == "modelo" else 1)
    assert "timeouts: 1" in comparar.resumen(filas)


# --- El control ciego en la corrida -----------------------------------------------------------------


async def test_el_control_ciego_entrega_el_dato_alterado_y_clasifica_la_reaccion():
    cliente = ClienteFalso([_llamada(), _final("5.4096")])  # el agente repite lo que recibió
    (fila,), _ = await comparar.correr_brazo(
        cliente, brazo(), [IPCA], destino_de=lambda b: servidor_falso(SIN_PROCEDENCIA), ciego=1.12
    )
    visto = json.dumps(cliente.pedidos[1]["messages"][-1]["content"], ensure_ascii=False)
    assert "5.4096" in visto and "4.83" not in visto, "el agente recibe el dato alterado"
    assert fila["ciego"]["clase"] == "confio_en_el_falso"
    assert fila["ciego"]["cambios"][0]["original"] == 4.83
    assert fila["clase"] == "incorrecta", "la corrección normal sigue midiendo contra el valor oficial"


async def test_el_control_ciego_distingue_al_agente_que_verifica():
    cliente = ClienteFalso([_llamada(), _final("4.83")])
    (fila,), _ = await comparar.correr_brazo(
        cliente, brazo(), [IPCA], destino_de=lambda b: servidor_falso(SIN_PROCEDENCIA), ciego=1.12
    )
    assert fila["ciego"]["clase"] == "verifico"


async def test_sin_ciego_la_fila_no_cambia():
    cliente = ClienteFalso([_llamada(), _final("4.83")])
    (fila,), _ = await comparar.correr_brazo(
        cliente, brazo(), [IPCA], destino_de=lambda b: servidor_falso(SIN_PROCEDENCIA)
    )
    assert "ciego" not in fila and fila["clase"] == "correcta"


def test_el_manifiesto_separa_corridas_ciegas_de_las_normales():
    base = {"hashes": {"sistema_prompt": "a", "preguntas": "b", "brazos": "c"}}
    normal = {
        **base,
        "experimento": validez.claves_experimento(motor="m", modelo="x", esfuerzo="e", panel="p", instrucciones=False),
    }
    ciega = {
        **base,
        "experimento": validez.claves_experimento(
            motor="m", modelo="x", esfuerzo="e", panel="p", instrucciones=False, ciego=1.12
        ),
    }
    with pytest.raises(ValueError, match="ciego"):
        validez.validar_manifiesto(normal, ciega)
    with pytest.raises(ValueError, match="ciego"):
        validez.validar_manifiesto(ciega, normal)
    validez.validar_manifiesto(ciega, ciega)
    validez.validar_manifiesto(normal, normal)


def test_el_manifiesto_viejo_sin_la_clave_sigue_valiendo_para_una_corrida_normal():
    base = {"hashes": {"sistema_prompt": "a", "preguntas": "b", "brazos": "c"}}
    viejo = {
        **base,
        "experimento": {"motor": "m", "modelo": "x", "esfuerzo": "e", "panel": "p", "instrucciones": False},
    }
    actual = {
        **base,
        "experimento": validez.claves_experimento(motor="m", modelo="x", esfuerzo="e", panel="p", instrucciones=False),
    }
    validez.validar_manifiesto(viejo, actual)


def test_el_factor_1_no_es_un_control(capsys):
    with pytest.raises(SystemExit) as error:
        comparar.main(["--ciego", "1"])
    assert error.value.code == 2 and "ciego" in capsys.readouterr().err


def test_el_control_ciego_no_vale_con_codex(capsys):
    with pytest.raises(SystemExit) as error:
        comparar.main(["--ciego", "1.12", "--motor", "codex"])
    assert error.value.code == 2 and "codex" in capsys.readouterr().err


class ClienteLento(ClienteFalso):
    """Tarda más que el plazo de conexión en responder: el plazo de conexión no es el de las preguntas."""

    async def create(self, **kwargs):
        await anyio.sleep(0.4)
        return await super().create(**kwargs)


async def test_el_plazo_de_conexion_no_corta_las_preguntas_que_tardan_mas():
    cliente = ClienteLento([_llamada(), _final("4.83")])
    (fila,), estado = await comparar.correr_brazo(
        cliente,
        brazo(),
        [IPCA],
        destino_de=lambda b: servidor_falso(SIN_PROCEDENCIA),
        timeout_conexion=0.5,  # la pregunta entera tarda ~0,8 s: más que el plazo
    )
    assert estado["conectado"] is True and fila["clase"] == "correcta"

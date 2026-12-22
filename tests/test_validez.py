"""Validez de la comparación: aislamiento del entorno (R1/R2), identidad (R3), preflight (L1),
diagnóstico derivado (L2), manifiesto (L5) y plazos de conexión (S3). Todo offline.
"""

import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evals"))
import aislamiento  # noqa: E402
import comparar  # noqa: E402
import validez  # noqa: E402

pytestmark = pytest.mark.anyio

PREGUNTA = {"id": "q", "conjunto": "desarrollo", "tipo": "texto", "pregunta": "Q", "patron": "yes"}


class ClienteFalso:
    def __init__(self):
        self.messages = self

    async def create(self, **kwargs):
        return NS(
            content=[NS(type="text", text="RESPUESTA: SIN DATO")],
            stop_reason="end_turn",
            usage=NS(input_tokens=1, output_tokens=1),
        )


# --- R1/R2: frontera de entorno ----------------------------------------------------------------------


def test_el_entorno_minimo_excluye_todo_lo_del_padre(monkeypatch, tmp_path):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "clave-del-usuario")
    monkeypatch.setenv("UV_CACHE_DIR", str(tmp_path / "uv"))
    allowed = {"PATH", "HOME", "TMPDIR", "XDG_CACHE_HOME", "UV_CACHE_DIR", "CODEX_HOME"}
    with aislamiento.EntornoTemporal() as temp:
        env = aislamiento.entorno_codex({"env": {"UNA_VAR_DE_BRAZO": "x"}}, temp)
        assert env["HOME"] == str(temp.home) and env["HOME"] != str(Path.home())
        assert env["TMPDIR"] == str(temp.tmp) and env["XDG_CACHE_HOME"] == str(temp.cache)
        assert temp.home.is_dir() and temp.tmp.is_dir() and temp.cache.is_dir()
        assert env["UNA_VAR_DE_BRAZO"] == "x"
        assert "ANTHROPIC_API_KEY" not in env
        assert set(env) <= allowed | {"TEMP", "TMP", "UNA_VAR_DE_BRAZO"}
    assert temp.base is None
    assert not Path(temp.home).exists()  # la carpeta entera se borra al salir


def test_el_entorno_stdio_del_brazo_es_el_mismo_minimo_con_su_env(monkeypatch, tmp_path):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "clave-del-usuario")
    with aislamiento.EntornoTemporal() as temp:
        brazo = {"id": "x", "tipo": "stdio", "env": {"UNO": "1"}}
        env = aislamiento.entorno_stdio(brazo, temp)
        assert env["UNO"] == "1" and "ANTHROPIC_API_KEY" not in env
        assert env["HOME"] == str(temp.home)


def test_con_entorno_aislado_toca_solo_los_parametros_stdio(monkeypatch, tmp_path):
    with aislamiento.EntornoTemporal() as temp:
        from mcp import StdioServerParameters

        destino = comparar.destino({"id": "x", "tipo": "stdio", "comando": "uvx", "args": [], "env": {"E": "1"}})
        nuevo = aislamiento.con_entorno_aislado(destino, {"id": "x", "tipo": "stdio", "env": {"E": "1"}}, temp)
        assert isinstance(nuevo, StdioServerParameters)
        assert nuevo.command == "uvx" and nuevo.env["E"] == "1" and nuevo.env["HOME"] == str(temp.home)
        objeto_falso = object()
        assert aislamiento.con_entorno_aislado(objeto_falso, {"id": "x", "tipo": "stdio"}, temp) is objeto_falso


def test_codex_home_se_senala_sin_abrirlo(monkeypatch, tmp_path):
    codex_falso = tmp_path / "codex-falso"
    codex_falso.mkdir()
    monkeypatch.setenv("CODEX_HOME", str(codex_falso))
    with aislamiento.EntornoTemporal() as temp:
        assert aislamiento.entorno_codex({}, temp)["CODEX_HOME"] == str(codex_falso)
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "no-existe"))
    with aislamiento.EntornoTemporal() as temp:
        assert "CODEX_HOME" not in aislamiento.entorno_codex({}, temp)


# --- S3: plazos de conexión y listado ----------------------------------------------------------------


class ColganteArranque:
    def __init__(self, destino):
        self.destino = destino

    async def __aenter__(self):
        await asyncio.sleep(999)

    async def __aexit__(self, *exc):
        return False


class SesionColgante:
    instructions = None
    server_info = None

    async def list_tools(self):
        await asyncio.sleep(999)


class ColganteListado:
    def __init__(self, destino):
        self.destino = destino

    async def __aenter__(self):
        return SesionColgante()

    async def __aexit__(self, *exc):
        return False


async def test_un_arranque_bloqueado_no_cuelga_la_comparacion(monkeypatch):
    import mcp

    monkeypatch.setattr(mcp, "Client", ColganteArranque)
    brazo = {"id": "lento", "tipo": "stdio", "comando": "uvx", "args": []}
    filas, estado = await comparar.correr_brazo(
        ClienteFalso(), brazo, [PREGUNTA], timeout_conexion=0.05, timeout_pregunta=5
    )
    assert filas == []
    assert estado["conectado"] is False and estado["etapa"] == "conectar"
    assert "timeout de conectar" in estado["motivo"]


async def test_un_list_tools_bloqueado_tiene_su_propio_plazo(monkeypatch):
    import mcp

    monkeypatch.setattr(mcp, "Client", ColganteListado)
    brazo = {"id": "lento", "tipo": "stdio", "comando": "uvx", "args": []}
    filas, estado = await comparar.correr_brazo(
        ClienteFalso(), brazo, [PREGUNTA], timeout_conexion=0.05, timeout_pregunta=5
    )
    assert filas == []
    assert estado["etapa"] == "herramientas" and "timeout de herramientas" in estado["motivo"]


async def test_listar_tiene_plazo_propio(monkeypatch):
    import mcp

    monkeypatch.setattr(mcp, "Client", ColganteArranque)
    brazo = {"id": "lento", "tipo": "stdio", "comando": "uvx", "args": []}
    salida = await comparar.listar([brazo], destino_de=lambda b: None, timeout_conexion=0.05)
    assert salida["lento"]["conectado"] is False and "timeout de conectar" in salida["lento"]["motivo"]


def test_timeout_conexion_se_valida_como_positivo_y_finito(capsys):
    for malo in ("0", "-1", "inf"):
        with pytest.raises(SystemExit) as error:
            comparar.main(["--listar", "--timeout-conexion", malo])
        assert error.value.code == 2
        assert "timeout-conexion debe ser positivo y finito" in capsys.readouterr().err


# --- L1: preflight por brazo --------------------------------------------------------------------------


def servidor_falso():
    from mcp.server.mcpserver import MCPServer

    s = MCPServer(name="falso")

    @s.tool()
    def diagnostico() -> dict:
        """De cuándo es cada copia en caché."""

        return {"ok": True}

    return s


async def test_preflight_mcp_exige_la_llamada_sonda_exitosa():
    servidor = servidor_falso()
    brazo = {"id": "falso", "tipo": "stdio", "sonda": {"herramienta": "diagnostico", "argumentos": {}}}
    pf = await validez.preflight_mcp(brazo, destino_de=lambda b: servidor, timeout_conexion=5)
    assert pf["aceptado"] is True and pf["sonda"] == "diagnostico" and pf["herramientas"] >= 1
    assert pf["etapa"] == "llamada" and "sonda" in pf["detalle"]


async def test_preflight_mcp_rechaza_sin_sonda_o_con_llamada_fallida():
    servidor = servidor_falso()
    sin_sonda = {"id": "falso", "tipo": "stdio"}
    pf = await validez.preflight_mcp(sin_sonda, destino_de=lambda b: servidor, timeout_conexion=5)
    assert pf["aceptado"] is False and "sin sonda" in pf["detalle"]
    sonda_inexistente = {"id": "falso", "tipo": "stdio", "sonda": {"herramienta": "no_existe", "argumentos": {}}}
    pf = await validez.preflight_mcp(sonda_inexistente, destino_de=lambda b: servidor, timeout_conexion=5)
    assert pf["aceptado"] is False


async def test_correr_rechaza_el_brazo_que_no_pasa_el_preflight_y_corre_los_demas():
    brazos = [{"id": "malo", "tipo": "stdio"}, {"id": "sin", "tipo": "sin"}]

    async def preflightear(estoss):
        return {
            "malo": {
                "brazo": "malo",
                "aceptado": False,
                "etapa": "llamada",
                "detalle": "la llamada sonda devolvió error",
            },
            "sin": {"brazo": "sin", "aceptado": True, "etapa": "sin_servidor", "detalle": "sin servidor MCP"},
        }

    filas, estados, gasto = await comparar.correr(ClienteFalso(), brazos, [PREGUNTA], preflightear=preflightear)
    assert estados["malo"]["conectado"] is False
    assert estados["malo"]["motivo"].startswith("preflight:") and "sonda" in estados["malo"]["motivo"]
    assert estados["malo"]["preflight"]["detalle"] == "la llamada sonda devolvió error"
    assert [f["brazo"] for f in filas] == ["sin"]
    assert gasto.get("limite_uso") is not True


async def test_un_preflight_con_cuota_agotada_corta_la_corrida():
    brazos = [{"id": "x", "tipo": "stdio"}]

    async def preflightear(estoss):
        return {
            "x": {
                "brazo": "x",
                "aceptado": False,
                "quota": True,
                "reinicio": "22:16",
                "detalle": "Preflight: you've hit your usage limit. Try again at 22:16",
            }
        }

    filas, estados, gasto = await comparar.correr(ClienteFalso(), brazos, [PREGUNTA], preflightear=preflightear)
    assert gasto["limite_uso"] is True and gasto["limite_detalle"]["reinicio"] == "22:16"
    assert filas == [] and estados == {}


# --- L2: diagnóstico derivado de filas ---------------------------------------------------------------


def test_el_diagnostico_separa_permisos_de_cobertura():
    aprobacion = "MCP tool call requires approval, but approval policy is never"
    con_permisos = {
        "clase": "correcta",
        "errores_herramienta_detalle": [{"herramienta": "brazo.dato", "texto": aprobacion}],
        "identidad": {"tipo": "stdio"},
    }
    assert validez.diagnostico_herramientas(con_permisos) == "permisos_cliente"
    sin_llamada = {"clase": "abstencion", "llamadas": [], "identidad": {"tipo": "stdio"}}
    assert validez.diagnostico_herramientas(sin_llamada) == "sin_llamada"
    cobertura = {"clase": "abstencion", "llamadas": ["brazo.dato"], "identidad": {"tipo": "stdio"}}
    assert validez.diagnostico_herramientas(cobertura) == "cobertura_servidor"
    base_pura = {"clase": "abstencion", "llamadas": [], "identidad": {"tipo": "sin", "paquete": None}}
    assert validez.diagnostico_herramientas(base_pura) is None
    error_motor = {"clase": "error_motor", "errores_herramienta_detalle": [], "identidad": {"tipo": "stdio"}}
    assert validez.diagnostico_herramientas(error_motor) is None
    el_error_viene_del_motivo = {"clase": "incorrecta", "motivo": "permission denied por el cliente"}
    assert validez.diagnostico_herramientas(el_error_viene_del_motivo) == "permisos_cliente"


async def test_la_fila_del_mcp_abstencion_con_llamadas_cuenta_como_cobertura():
    from mcp.server.mcpserver import MCPServer

    s = MCPServer(name="falso")

    @s.tool()
    def ipca() -> dict:
        """El IPCA."""

        return {}

    class ClientConLlamada:
        def __init__(self):
            self.messages = self
            self.pedidos = 0

        async def create(self, **kwargs):
            self.pedidos += 1
            if self.pedidos == 1:
                return NS(
                    content=[NS(type="tool_use", id="t", name="ipca", input={})],
                    stop_reason="tool_use",
                    usage=NS(input_tokens=1, output_tokens=1),
                )
            return NS(
                content=[NS(type="text", text="RESPUESTA: SIN DATO")],
                stop_reason="end_turn",
                usage=NS(input_tokens=2, output_tokens=1),
            )

    brazo = {"id": "falso", "tipo": "stdio"}
    filas, estado = await comparar.correr_brazo(ClientConLlamada(), brazo, [PREGUNTA], destino_de=lambda b: s)
    (fila,) = filas
    assert fila["clase"] == "abstencion" and fila["llamadas"] == ["ipca"]
    assert fila["diagnostico_herramientas"] == "cobertura_servidor"
    assert fila["contaminado"] is False


# --- L5: manifiesto ----------------------------------------------------------------------------------


def manifiesto_base():
    return {
        "experimento": {
            "motor": "ollama",
            "modelo": "test",
            "esfuerzo": "medium",
            "panel": "uruguay",
            "instrucciones": False,
        },
        "hashes": {"sistema_prompt": "a", "preguntas": "b", "brazos": "c"},
        "versiones": {},
    }


def test_validar_manifiesto_declara_las_diferencias():
    guardado, actual = manifiesto_base(), manifiesto_base()
    validez.validar_manifiesto(guardado, actual)  # compatible: no levanta
    for campo, valor in (
        ("experimento", {"esfuerzo": "high"}),
        ("hashes", {"preguntas": "otro"}),
        ("hashes", {"brazos": "otro"}),
        ("hashes", {"sistema_prompt": "otro"}),
    ):
        actual = manifiesto_base()
        actual[campo].update(valor)
        with pytest.raises(ValueError) as error:
            validez.validar_manifiesto(guardado, actual)
        assert "experimento incompatible" in str(error.value)
    sin_hashes = {"experimento": {}}
    with pytest.raises(ValueError) as error:
        validez.validar_manifiesto(sin_hashes, manifiesto_base())
    assert "no tiene manifiesto" in str(error.value)


def test_el_hash_del_conjunto_de_preguntas_detecta_un_cambio_de_texto():
    preguntas = [{"id": "q", "pregunta": "¿cuánto?"}]
    h1 = validez._hash_canonico(preguntas)
    h2 = validez._hash_canonico([dict(preguntas[0])])
    assert h1 == h2  # igual contenido, otro orden de construcción: mismo hash
    h3 = validez._hash_canonico([{"id": "q", "pregunta": "¿cuánto costaba?"}])
    assert h1 != h3
    otro_orden = [{"id": "q", "pregunta": "¿cuánto?"}]
    otro_orden[0]["tolerancia"] = 0.1
    assert validez._hash_canonico(otro_orden) != h1


# --- R3: identidad -----------------------------------------------------------------------------------


def test_pin_e_identidad_de_brazos():
    brazos = [
        {"id": "sin", "tipo": "sin"},
        {"id": "x", "tipo": "stdio", "args": ["mcp-uruguay==0.18.1"]},
        {"id": "y", "tipo": "stdio", "args": ["otro"]},
        {"id": "z", "tipo": "http", "url": "https://ejemplo.org/mcp"},
    ]
    identidad = validez.identidad_brazos(brazos, "codex-cli 0.173.0")
    assert identidad["sin"] == {"tipo": "sin", "paquete": None, "codex_cli": "codex-cli 0.173.0"}
    assert identidad["x"]["paquete"] == "mcp-uruguay" and identidad["x"]["version"] == "0.18.1"
    assert identidad["x"]["codex_cli"] == "codex-cli 0.173.0"
    assert "paquete" not in identidad["y"]  # sin pin: la identidad deja el hueco visible
    assert identidad["z"]["url"] == "https://ejemplo.org/mcp"


@pytest.mark.skipif(
    sys.platform == "win32",
    reason="el ejecutable falso es un script con shebang /bin/sh: Windows no ejecuta shebangs",
)
def test_version_cli_con_un_ejecutable_falso(tmp_path):
    falso = tmp_path / "cli-falso"
    falso.write_text("#!/bin/sh\nprintf 'codex-cli 42.0\\n'\n")
    falso.chmod(0o755)
    assert validez.version_cli(str(falso)) == "codex-cli 42.0"
    falla = tmp_path / "cli-falla"
    falla.write_text("#!/bin/sh\nexit 3\n")
    falla.chmod(0o755)
    assert validez.version_cli(str(falla)) is None
    assert validez.version_cli(str(tmp_path / "no-existe")) is None


# --- Patrones de cuota y permisos ---------------------------------------------------------------------


def test_los_patrones_de_cuota_no_confunden_throttle_con_agotamiento():
    for texto in (
        "You've hit your usage limit. Try again at 22:16",
        "weekly limit reached, your quota resets on monday",
        "usage_limit_error",
        "monthly quota exhausted",
        "limit has been reached and resets at 00:00",
    ):
        assert validez.es_agotamiento(texto), texto
    for pasajero in ("provider busy", "rate limited, please wait 2 seconds", "server overloaded", ""):
        assert not validez.es_agotamiento(pasajero), pasajero
    assert validez.reinicio_de("usage limit. Try again at 22:16 UTC") == "22:16 UTC"
    assert validez.reinicio_de("cuota agotada; resets at 01:30") == "01:30"
    assert validez.reinicio_de("provider busy") is None


def test_los_patrones_de_permiso_reconocen_el_texto_real():
    assert validez.es_permiso("MCP tool call requires approval, but approval policy is never")
    assert validez.es_permiso("tool permission denied")
    assert not validez.es_permiso("Connection reset by peer")

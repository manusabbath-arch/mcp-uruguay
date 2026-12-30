"""Modo remoto (M8): piloto de Salto por HTTP, limitador de pedidos por IP, `Host` permitidos y
redacción de `diagnostico`.

Ver `docs/2026-11-18-plan-http.md` para las decisiones de diseño detrás de este archivo.
"""

from __future__ import annotations

import time
import urllib.error
from typing import Optional

import anyio
import pytest

pytest.importorskip("starlette")

from mcp import Client  # noqa: E402
from starlette.testclient import TestClient  # noqa: E402

from mcp_uruguay import herramientas as h  # noqa: E402
from mcp_uruguay.remoto import LimitadorPorIP, construir_app  # noqa: E402
from mcp_uruguay.servidor import servidor, servidor_piloto  # noqa: E402


def _rpc(cliente, metodo, params=None):
    return cliente.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": metodo, "params": params or {}},
        headers={"Accept": "application/json, text/event-stream"},
    )


def test_http_publica_solo_el_piloto_y_oculta_errores_locales(tmp_path, monkeypatch):
    def error(consulta, limite, pagina):
        raise OSError(str(tmp_path))

    monkeypatch.setattr(h, "buscar_datasets_catalogo", error)
    with TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420") as cliente:
        from mcp_uruguay import REVISION, SCHEMA_VERSION, __version__

        assert cliente.get("/health").json() == {
            "estado": "ok",
            "version": __version__,
            "schema_version": SCHEMA_VERSION,
            "revision": REVISION,
        }
        herramientas = _rpc(cliente, "tools/list").json()["result"]["tools"]
        assert {t["name"] for t in herramientas} == {
            "buscar_datasets_catalogo",
            "recursos_catalogo",
            "clima",
            "nivel_rio",
            "calidad_agua",
            "feriados",
            "semana",
            "cotizacion",
            "cotizacion_mensual",
            "pesos_constantes",
            "ajuste_alquiler",
            "rios_del_pais",
            "nivel_rio_comparado",
            "nivel_rio_ina",
            "estaciones_cercanas",
            "observaciones_inumet",
            "avisos_inumet",
            "balance_hidrico",
            "precio_tierra",
            "stock_ganadero",
            "poder_compra_leche",
            "precio_industria_lactea",
            "remision_leche",
            "que_puedo_consultar",
            "vencimientos_dgi",
            "tasas_dgi",
            "variacion_real",
        }
        r = _rpc(cliente, "tools/call", {"name": "buscar_datasets_catalogo", "arguments": {"consulta": "Salto"}})
        assert r.json()["result"]["isError"]
        assert tmp_path.name not in r.text
        assert "No se pudo consultar la fuente" in r.text
        assert "Probar de nuevo más tarde" in r.text
        assert "La consulta no pudo completarse" not in r.text
        monkeypatch.setattr(
            h, "buscar_datasets_catalogo", lambda *args: {"datasets": [], "total": 0, "pagina": 1, "fuente": "prueba"}
        )
        bien = _rpc(cliente, "tools/call", {"name": "buscar_datasets_catalogo", "arguments": {"consulta": "Salto"}})
        assert bien.json()["result"]["structuredContent"]["total"] == 0
        r = _rpc(cliente, "tools/call", {"name": "diagnostico", "arguments": {}})
        assert r.json()["result"]["isError"]


def test_http_no_ejecuta_validacion_de_documentos():
    with TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420") as cliente:
        r = _rpc(cliente, "tools/call", {"name": "validar_documento", "arguments": {"numero": "1", "tipo": "ci"}})
        assert r.json()["result"]["isError"]


@pytest.mark.anyio
async def test_el_piloto_no_recomienda_validar_documentos():
    async with Client(servidor_piloto) as c:
        assert "validar_documento" not in c.instructions
        assert "validar_documento" not in str(await c.list_tools())
        assert "escribania" not in {p.name for p in (await c.list_prompts()).prompts}
        for recurso in (await c.list_resources()).resources:
            assert "validar_documento" not in (await c.read_resource(str(recurso.uri))).contents[0].text
        for perfil in ("escribano", "contador"):
            r = await c.call_tool("que_puedo_consultar", {"perfil": perfil})
            assert not r.is_error and "validar_documento" not in str(r.structured_content)
            assert len(r.structured_content["preguntas"]) == 3


def _caida(codigo: int) -> OSError:
    """Un error de red como los arma `uydatos.red`: un `OSError` con el `HTTPError` de causa."""
    causa = urllib.error.HTTPError("https://fuente.example/x.csv", codigo, "Service Unavailable", None, None)
    error = OSError(f"https://fuente.example/x.csv: el servidor respondió {codigo} Service Unavailable")
    error.__cause__ = causa
    return error


def _texto_de_error_http(respuesta) -> str:
    """El texto con que el piloto HTTP contestó un `tools/call` que falló."""
    resultado = respuesta.json()["result"]
    assert resultado["isError"]
    return "".join(item.get("text", "") for item in resultado["content"])


@pytest.mark.anyio
async def test_el_piloto_conserva_la_clase_del_error(monkeypatch):
    """Hallazgo 2 de la auditoría: el piloto no aplana todo error a un mensaje genérico.

    La misma herramienta, rota de la misma forma, se llama por stdio (el servidor local) y por el
    piloto HTTP. El motivo del `ValueError` —un argumento o pedido inválido— y el consejo de
    reintentar más tarde del `OSError` 503 —la fuente caída— tienen que llegar por los dos caminos.
    El texto crudo del error de red no: por HTTP puede traer una ruta local del disco del servidor.
    """
    with TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420") as cliente:

        async def por_stdio() -> str:
            async with Client(servidor) as c:
                r = await c.call_tool("buscar_datasets_catalogo", {"consulta": "Salto"})
            assert r.is_error
            return r.content[0].text

        def por_http() -> str:
            r = _rpc(cliente, "tools/call", {"name": "buscar_datasets_catalogo", "arguments": {"consulta": "Salto"}})
            return _texto_de_error_http(r)

        def romper_con(excepcion: Exception) -> None:
            def rota(*args, **kwargs):
                raise excepcion

            monkeypatch.setattr(h, "buscar_datasets_catalogo", rota)

        # Un `ValueError` es un argumento o pedido inválido: el motivo viaja igual por los dos caminos.
        romper_con(ValueError("no hay datasets con esa consulta"))
        argumento_stdio = await por_stdio()
        argumento_http = por_http()
        assert "no hay datasets con esa consulta" in argumento_stdio
        assert "no hay datasets con esa consulta" in argumento_http
        assert "más tarde" not in argumento_stdio and "más tarde" not in argumento_http
        assert "La consulta no pudo completarse" not in argumento_http

        # Un 503 es la fuente caída: el consejo de reintentar más tarde sobrevive por HTTP...
        romper_con(_caida(503))
        caida_stdio = await por_stdio()
        caida_http = por_http()
        assert "Probar de nuevo más tarde" in caida_stdio
        assert "Probar de nuevo más tarde" in caida_http
        # ... pero el texto crudo del error no, que por HTTP puede traer una ruta local del disco.
        assert "el servidor respondió 503" in caida_stdio
        assert "el servidor respondió 503" not in caida_http
        assert "La consulta no pudo completarse" not in caida_http


def test_http_limita_rafaga_y_mantiene_salud(monkeypatch):
    monkeypatch.setenv("MCP_URUGUAY_RATE_LIMIT_RAFAGA", "1")
    with TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420") as cliente:
        assert _rpc(cliente, "tools/list").status_code == 200
        r = _rpc(cliente, "tools/list")
        assert r.status_code == 429
        assert int(r.headers["Retry-After"]) >= 1
        assert cliente.get("/health").status_code == 200


class TestDiagnosticoRemoto:
    def test_local_sigue_devolviendo_la_ruta_real(self, tmp_path, monkeypatch):
        """Comportamiento previo a M8: sin remoto=True, nada cambia."""
        monkeypatch.setenv("MCP_URUGUAY_CACHE", str(tmp_path))
        r = h.diagnostico()
        assert r["directorio"] == str(tmp_path)
        assert "remoto" not in r["nota"]

    def test_remoto_oculta_la_ruta(self, tmp_path, monkeypatch):
        monkeypatch.setenv("MCP_URUGUAY_CACHE", str(tmp_path))
        r = h.diagnostico(remoto=True)
        assert str(tmp_path) not in r["directorio"]
        assert r["directorio"] == "(oculto en modo remoto: ver nota)"
        assert "remoto" in r["nota"]

    def test_remoto_no_toca_los_archivos_relativos(self, tmp_path, monkeypatch):
        """Los nombres de archivo ya eran relativos antes de M8: no deberían cambiar."""
        monkeypatch.setenv("MCP_URUGUAY_CACHE", str(tmp_path))
        (tmp_path / "bcu").mkdir()
        (tmp_path / "bcu" / "USD_2026-11.json").write_text("{}")
        remoto = h.diagnostico(remoto=True, archivos=True)
        local = h.diagnostico(remoto=False, archivos=True)
        assert remoto["archivos"] == local["archivos"]
        assert remoto["archivos"][0]["archivo"] == "bcu/USD_2026-11.json"


class TestLimitadorPorIP:
    """El token bucket, probado directo (sin levantar un servidor HTTP real: determinista y rápido)."""

    def _limitador(self, por_minuto: int = 3, rafaga: int = 3, **kwargs) -> LimitadorPorIP:
        # BaseHTTPMiddleware exige una app de ASGI real en el constructor; no se llama en estos tests.
        return LimitadorPorIP(app=None, por_minuto=por_minuto, rafaga=rafaga, **kwargs)

    def test_dentro_de_la_rafaga_permite(self):
        lim = self._limitador(por_minuto=60, rafaga=3)
        for _ in range(3):
            permitido, _ = lim._permitido("1.2.3.4")
            assert permitido

    def test_pasada_la_rafaga_bloquea_con_espera_positiva(self):
        lim = self._limitador(por_minuto=60, rafaga=2)
        assert lim._permitido("1.2.3.4") == (True, 0.0)
        assert lim._permitido("1.2.3.4") == (True, 0.0)
        bloqueado, espera = lim._permitido("1.2.3.4")
        assert not bloqueado
        assert espera > 0

    def test_ips_distintas_no_comparten_cubeta(self):
        lim = self._limitador(por_minuto=60, rafaga=1)
        permitido_a, _ = lim._permitido("1.1.1.1")
        permitido_b, _ = lim._permitido("2.2.2.2")
        assert permitido_a and permitido_b

    def _ip_de(self, peer: str, xff: Optional[str] = None) -> str:
        class FalsoCliente:
            host = peer

        class FalsoRequest:
            headers = {"x-forwarded-for": xff} if xff is not None else {}
            client = FalsoCliente()

        return self._limitador()._ip(FalsoRequest())

    def test_x_forwarded_for_de_un_cliente_no_local_se_ignora(self):
        # Sin proxy delante, cualquiera puede mandar el encabezado: creerle deja inventar una IP por pedido.
        assert self._ip_de("203.0.113.7", "9.9.9.9") == "203.0.113.7"

    def test_detras_del_proxy_local_usa_el_ultimo_ip_no_local(self):
        # El proxy agrega la IP real al final; lo que el cliente mandó queda a la izquierda.
        assert self._ip_de("127.0.0.1", "1.2.3.4, 9.9.9.9") == "9.9.9.9"

    def test_salta_los_saltos_locales_de_la_cadena(self):
        # cloudflared -> nginx -> servidor: nginx agrega la IP de cloudflared (127.0.0.1) al final.
        assert self._ip_de("127.0.0.1", "9.9.9.9, 127.0.0.1") == "9.9.9.9"
        assert self._ip_de("::1", "9.9.9.9, ::1") == "9.9.9.9"

    def test_proxy_local_sin_x_forwarded_for_usa_la_ip_del_proxy(self):
        assert self._ip_de("127.0.0.1") == "127.0.0.1"
        assert self._ip_de("127.0.0.1", "127.0.0.1") == "127.0.0.1"

    def test_sin_x_forwarded_for_usa_la_ip_del_cliente(self):
        lim = self._limitador()

        class FalsoCliente:
            host = "8.8.8.8"

        class FalsoRequest:
            headers: dict = {}
            client = FalsoCliente()

        assert lim._ip(FalsoRequest()) == "8.8.8.8"

    def test_el_tope_de_cubetas_evicta_la_menos_reciente(self):
        # Sin tope, cada IP distinta deja una entrada para siempre: la memoria crece por pedido ajeno.
        lim = self._limitador(por_minuto=60, rafaga=1, max_cubetas=3)
        for ip in ("1.1.1.1", "2.2.2.2", "3.3.3.3"):
            lim._permitido(ip)
        lim._permitido("4.4.4.4")  # supera el tope
        assert set(lim._cubetas) == {"2.2.2.2", "3.3.3.3", "4.4.4.4"}

    def test_evictar_no_reinicia_las_cubetas_en_uso(self):
        # El tope sacrifica a la menos recientemente usada; ninguna otra IP recibe una cubeta nueva.
        lim = self._limitador(por_minuto=60, rafaga=1, max_cubetas=2)
        assert lim._permitido("1.1.1.1")[0]
        assert lim._permitido("2.2.2.2")[0]
        lim._permitido("3.3.3.3")  # tope: evicta a 1.1.1.1
        assert not lim._permitido("2.2.2.2")[0]

    def test_al_tope_se_podan_primero_las_vencidas(self):
        # Una cubeta sin uso más allá de la ventana de reposición ya es indistinguible de una nueva.
        lim = self._limitador(por_minuto=600, rafaga=1, max_cubetas=3)  # ventana: 0,1 segundos
        lim._permitido("1.1.1.1")
        lim._permitido("2.2.2.2")
        lim._permitido("3.3.3.3")
        time.sleep(0.15)
        lim._permitido("4.4.4.4")  # tope: las tres están vencidas y se podan antes de evictar por antigüedad
        assert set(lim._cubetas) == {"4.4.4.4"}


def test_rotar_x_forwarded_for_no_esquiva_el_limite(monkeypatch):
    """Por HTTP real: un cliente que no es el proxy local manda una IP inventada distinta en cada pedido.

    Con POST y no con GET: `GET /mcp` llega al SDK y abre una cola SSE que no termina; el limitador
    se prueba con lo que sí termina (`json_response=True` responde el cuerpo y vuelve).
    """
    monkeypatch.setenv("MCP_URUGUAY_RATE_LIMIT_RAFAGA", "3")
    monkeypatch.setenv("MCP_URUGUAY_RATE_LIMIT_POR_MIN", "1")
    cuerpo = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    with TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420") as cliente:
        codigos = [
            cliente.post(
                "/mcp",
                json=cuerpo,
                headers={"Accept": "application/json, text/event-stream", "x-forwarded-for": f"9.9.9.{i}"},
            ).status_code
            for i in range(5)
        ]
    assert codigos[3:] == [429, 429]
    assert 429 not in codigos[:3]


def test_el_429_mantiene_retry_after(monkeypatch):
    """Invariante de M8: el 429 trae `Retry-After` en segundos para que el cliente reintente con criterio."""
    monkeypatch.setenv("MCP_URUGUAY_RATE_LIMIT_RAFAGA", "1")
    with TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420") as cliente:
        _rpc(cliente, "tools/list")
        respuesta = _rpc(cliente, "tools/list")
    assert respuesta.status_code == 429
    assert int(respuesta.headers["Retry-After"]) >= 1


class TestVerificadorHost:
    """La lista de `Host` permitidos (DNS rebinding), probada por HTTP como el caso del proxy.

    Los hosts permitidos se prueban con un POST y no con GET: llegar al SDK por `GET /mcp` abre una
    cola SSE que no termina, y acá el probe es "el Host pasa", no el protocolo.
    """

    def _cliente(self, monkeypatch, **env):
        for nombre, valor in env.items():
            monkeypatch.setenv(nombre, valor)
        return TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420")

    def _pide(self, cliente, host):
        cuerpo = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
        return cliente.post(
            "/mcp", json=cuerpo, headers={"Accept": "application/json, text/event-stream", "host": host}
        )

    def test_host_ajeno_responde_421(self, monkeypatch):
        # DNS rebinding: una página maliciosa resuelve su dominio a esta IP y manda ese `Host`.
        with self._cliente(monkeypatch) as cliente:
            respuesta = cliente.get("/mcp", headers={"host": "rebind-malicioso.example"})
        assert respuesta.status_code == 421
        assert respuesta.json()["error"] == "host_no_permitido"

    def test_localhost_con_cualquier_puerto_pasa(self, monkeypatch):
        # Las variantes de localhost siempre se aceptan; el puerto no participa en la comparación.
        with self._cliente(monkeypatch) as cliente:
            codigos = [
                self._pide(cliente, encabezado).status_code
                for encabezado in ("127.0.0.1:8420", "localhost:8420", "[::1]:8420")
            ]
        assert 421 not in codigos

    def test_el_host_extra_del_entorno_llega_hasta_el_mcp(self, monkeypatch):
        # Detrás de un reverse proxy con dominio propio: se declara y pasa las dos capas de validación.
        with self._cliente(monkeypatch, MCP_URUGUAY_HTTP_HOSTS_EXTRA="datos.example.com") as cliente:
            permitido = self._pide(cliente, "datos.example.com:8420")
            ajeno = cliente.get("/mcp", headers={"host": "rebind-malicioso.example"})
        assert permitido.status_code == 200
        assert ajeno.status_code == 421

    def test_el_host_configurado_para_escuchar_pasa(self, monkeypatch):
        # MCP_URUGUAY_HTTP_HOST distinto del default: esta instancia también atiende ese host.
        with self._cliente(monkeypatch, MCP_URUGUAY_HTTP_HOST="192.168.1.50") as cliente:
            respuesta = self._pide(cliente, "192.168.1.50:8420")
        assert respuesta.status_code == 200

    def test_un_host_rechazado_no_gasta_el_limite(self, monkeypatch):
        # El chequeo va antes del limitador: el ruido de hosts ajenos no vacía la cubeta de la IP real.
        with self._cliente(monkeypatch, MCP_URUGUAY_RATE_LIMIT_RAFAGA="1") as cliente:
            for _ in range(3):
                assert cliente.get("/mcp", headers={"host": "rebind-malicioso.example"}).status_code == 421
            respuesta = self._pide(cliente, "127.0.0.1:8420")
        assert respuesta.status_code == 200


class TestVerificadorOrigin:
    """El `Origin` que manda un navegador (https, sin puerto) pasa cuando el dominio está permitido.

    La vitrina (`docs/vitrina.html`) llama a `/mcp` con `fetch` desde el mismo origen
    `https://mcp.cuantocuestauruguay.com`: el navegador manda `Origin: https://…` y el SDK lo
    rechaza con 403 si la lista no incluye el esquema `https` (sin puerto, que es como lo manda).
    """

    def _cliente(self, monkeypatch, **env):
        for nombre, valor in env.items():
            monkeypatch.setenv(nombre, valor)
        return TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420")

    def _pide(self, cliente, origin):
        cuerpo = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
        return cliente.post(
            "/mcp", json=cuerpo, headers={"Accept": "application/json, text/event-stream", "origin": origin}
        )

    def test_el_origen_https_del_dominio_permitido_pasa(self, monkeypatch):
        with self._cliente(monkeypatch, MCP_URUGUAY_HTTP_HOSTS_EXTRA="datos.example.com") as cliente:
            respuesta = self._pide(cliente, "https://datos.example.com")
        assert respuesta.status_code == 200

    def test_el_origen_http_del_dominio_permitido_pasa(self, monkeypatch):
        with self._cliente(monkeypatch, MCP_URUGUAY_HTTP_HOSTS_EXTRA="datos.example.com") as cliente:
            respuesta = self._pide(cliente, "http://datos.example.com")
        assert respuesta.status_code == 200

    def test_el_origen_https_de_un_dominio_ajeno_se_rechaza(self, monkeypatch):
        with self._cliente(monkeypatch, MCP_URUGUAY_HTTP_HOSTS_EXTRA="datos.example.com") as cliente:
            respuesta = self._pide(cliente, "https://rebind-malicioso.example")
        assert respuesta.status_code == 403


class TestSoloPost:
    """El servidor no mantiene un flujo de eventos: GET y DELETE se contestan con 405."""

    def _cliente(self, monkeypatch):
        return TestClient(construir_app(servidor_piloto), base_url="http://127.0.0.1:8420")

    @pytest.mark.parametrize("metodo", ["get", "delete", "put"])
    def test_un_metodo_que_no_es_post_responde_405(self, monkeypatch, metodo):
        with self._cliente(monkeypatch) as cliente:
            respuesta = getattr(cliente, metodo)("/mcp", headers={"host": "127.0.0.1:8420"})
        assert respuesta.status_code == 405
        assert respuesta.headers["allow"] == "POST"
        assert respuesta.json()["error"] == "metodo_no_permitido"

    def test_la_ruta_de_salud_sigue_contestando_get(self, monkeypatch):
        with self._cliente(monkeypatch) as cliente:
            assert cliente.get("/health").status_code == 200

    def test_un_post_sigue_llegando_al_servidor(self, monkeypatch):
        cuerpo = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
        with self._cliente(monkeypatch) as cliente:
            respuesta = cliente.post("/mcp", json=cuerpo, headers={"host": "127.0.0.1:8420"})
        assert respuesta.status_code == 200


class TestEnvEnteros:
    """El arranque no muere con un traceback crudo: la variable malformada se nombra en el error."""

    def test_valor_valido(self, monkeypatch):
        from mcp_uruguay.remoto import _env_entero

        monkeypatch.setenv("MCP_URUGUAY_HTTP_PORT", "8430")
        assert _env_entero("MCP_URUGUAY_HTTP_PORT", 8420) == 8430

    def test_sin_la_variable_usa_el_defecto(self, monkeypatch):
        from mcp_uruguay.remoto import _env_entero

        monkeypatch.delenv("MCP_URUGUAY_HTTP_PORT", raising=False)
        assert _env_entero("MCP_URUGUAY_HTTP_PORT", 8420) == 8420

    def test_por_min_malformada_corta_el_arranque(self, monkeypatch):
        monkeypatch.setenv("MCP_URUGUAY_RATE_LIMIT_POR_MIN", "muchos")
        with pytest.raises(SystemExit, match="MCP_URUGUAY_RATE_LIMIT_POR_MIN"):
            construir_app(servidor_piloto)

    def test_rafaga_malformada_corta_el_arranque(self, monkeypatch):
        monkeypatch.setenv("MCP_URUGUAY_RATE_LIMIT_RAFAGA", "cinco")
        with pytest.raises(SystemExit, match="MCP_URUGUAY_RATE_LIMIT_RAFAGA"):
            construir_app(servidor_piloto)

    def test_puerto_malformado_corta_el_arranque(self, monkeypatch):
        from mcp_uruguay.remoto import ejecutar_remoto

        monkeypatch.setenv("MCP_URUGUAY_HTTP_PORT", "ocho-mil")
        with pytest.raises(SystemExit, match="MCP_URUGUAY_HTTP_PORT"):
            ejecutar_remoto(servidor_piloto)  # corta antes de construir la app y de arrancar uvicorn


@pytest.mark.anyio
async def test_el_servidor_publico_se_presenta_como_mcp_uruguay():
    """Claude mostraba el conector como «mcp-uruguay-salto», con el logo del sitio principal del dominio."""
    from pathlib import Path

    from mcp_uruguay.servidor import ICONOS, TITULO

    for instancia in (servidor_piloto, servidor):
        async with Client(instancia) as cliente:
            info = cliente.server_info
        assert (info.name, info.title) == ("mcp-uruguay", TITULO)
        assert info.website_url == "https://github.com/manusabbath-arch/mcp-uruguay"
        assert [icono.src for icono in info.icons] == [icono.src for icono in ICONOS]

    raiz = Path(__file__).resolve().parents[1]
    prefijo = "https://raw.githubusercontent.com/manusabbath-arch/mcp-uruguay/main/"
    assert ICONOS[0].src.startswith(prefijo)
    assert (raiz / ICONOS[0].src.removeprefix(prefijo)).is_file()


def test_el_remoto_no_anuncia_ni_recomienda_la_hacienda_que_no_publica():
    """`precio_hacienda` salió del modo remoto por los términos de INAC: nada de lo que se anuncia ahí la nombra."""

    async def pedir():
        async with Client(servidor_piloto) as c:
            return c.instructions, (await c.list_tools()).tools

    instrucciones, herramientas = anyio.run(pedir)
    assert "hacienda" not in instrucciones
    assert [t.name for t in herramientas if "precio_hacienda" in (t.description or "")] == []

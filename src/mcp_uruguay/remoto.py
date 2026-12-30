"""Transporte HTTP remoto (M8). Ver `docs/2026-11-18-plan-http.md` para las decisiones de diseño.

Los datos son públicos y de solo lectura: no hay autenticación. Sobre lo que ya trae el SDK
(`MCPServer.streamable_http_app`) este módulo agrega dos cosas: un límite de pedidos por IP, para que
un cliente mal configurado no genere tráfico concurrente contra las fuentes reales, y una lista de
`Host` permitidos, para que el proceso no responda a pedidos que llegan con otro nombre (DNS rebinding).
"""

from __future__ import annotations

import ipaddress
import logging
import os
import time
from typing import TYPE_CHECKING

from mcp.server.transport_security import TransportSecuritySettings
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from mcp_uruguay import REVISION, SCHEMA_VERSION, __version__

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer
    from starlette.applications import Starlette


def _es_local(ip: str) -> bool:
    """Loopback (127.0.0.0/8, ::1): el único proxy en el que se confía. Un valor que no es IP no es local."""
    try:
        return ipaddress.ip_address(ip).is_loopback
    except ValueError:
        return False


class LimitadorPorIP(BaseHTTPMiddleware):
    """Token bucket en memoria de proceso, una cubeta por IP de cliente.

    En memoria de un solo proceso a propósito (ver el plan): con un worker uvicorn alcanza para el
    tráfico esperado de este nicho. Si algún día se corre con más de un worker o réplica, esto hay
    que moverlo a un almacén compartido (Redis) — no antes, sería resolver un problema que no existe.

    La memoria queda acotada: una IP distinta no puede dejar una entrada para siempre. Al llegar al
    tope (`max_cubetas`, `CUBETAS_MAX` por defecto) se podan las cubetas vencidas — sin uso más allá
    de la ventana de reposición, donde una cubeta ya es indistinguible de una nueva — y si el tope
    sigue, se evicta la menos recientemente usada; esa IP, si vuelve, arranca con la cubeta llena.
    """

    def __init__(self, app, por_minuto: int, rafaga: int, max_cubetas: int | None = None) -> None:
        super().__init__(app)
        self.por_minuto = max(1, por_minuto)
        self.rafaga = max(1, rafaga)
        self.tasa = self.por_minuto / 60.0  # tokens que se reponen por segundo
        self.ventana = self.rafaga / self.tasa  # segundos hasta reponer una cubeta vacía
        self.max_cubetas = CUBETAS_MAX if max_cubetas is None else max(1, max_cubetas)
        self._cubetas: dict[str, tuple[float, float]] = {}  # ip -> (tokens, ultimo_chequeo)

    def _ip(self, request: Request) -> str:
        """La IP a limitar. `X-Forwarded-For` solo vale si el pedido llega de un proxy local.

        Sin esa condición, cualquiera manda el encabezado e inventa una IP distinta por pedido. Detrás
        del proxy, la lista se lee de derecha a izquierda salteando los saltos locales (cloudflared ->
        nginx agrega 127.0.0.1 al final): lo que el cliente haya escrito queda a la izquierda y no se usa.
        """
        cliente = request.client
        directa = cliente.host if cliente else "desconocida"
        if not _es_local(directa):
            return directa
        delante = request.headers.get("x-forwarded-for")
        if delante:
            for salto in reversed([s.strip() for s in delante.split(",") if s.strip()]):
                if not _es_local(salto):
                    return salto
        return directa

    def _poda(self, ahora: float) -> None:
        """Recorta `_cubetas` al llegar a su tope (ver el docstring de la clase)."""
        if len(self._cubetas) < self.max_cubetas:
            return
        vencidas = [ip for ip, (_, ultimo) in self._cubetas.items() if ahora - ultimo > self.ventana]
        for ip in vencidas:
            del self._cubetas[ip]
        if len(self._cubetas) >= self.max_cubetas:
            menos_reciente = min(self._cubetas.items(), key=lambda par: par[1][1])[0]
            del self._cubetas[menos_reciente]

    def _permitido(self, ip: str) -> tuple[bool, float]:
        ahora = time.monotonic()
        if ip not in self._cubetas:
            # Solo entra memoria nueva con una IP nueva: podar ahí acota sin tocar cubetas en uso.
            self._poda(ahora)
        tokens, ultimo = self._cubetas.get(ip, (float(self.rafaga), ahora))
        tokens = min(self.rafaga, tokens + (ahora - ultimo) * self.tasa)
        if tokens < 1.0:
            faltan = (1.0 - tokens) / self.tasa
            self._cubetas[ip] = (tokens, ahora)
            return False, faltan
        self._cubetas[ip] = (tokens - 1.0, ahora)
        return True, 0.0

    async def dispatch(self, request: Request, call_next):
        if request.url.path == "/health":
            return await call_next(request)
        ip = self._ip(request)
        permitido, espera_s = self._permitido(ip)
        if not permitido:
            return JSONResponse(
                {
                    "error": "limite_de_pedidos",
                    "mensaje": (
                        f"Más de {self.por_minuto} pedidos por minuto desde esta IP. "
                        "No se arregla reintentando de inmediato."
                    ),
                },
                status_code=429,
                headers={"Retry-After": str(max(1, int(espera_s) + 1))},
            )
        inicio = time.monotonic()
        respuesta = await call_next(request)
        logging.getLogger("uvicorn.error").info(
            "MCP HTTP estado=%s duracion=%.3fs", respuesta.status_code, time.monotonic() - inicio
        )
        return respuesta


#: Defaults conservadores (ver el plan, sección 2); se pueden ajustar sin tocar código.
HOST_DEFAULT = "127.0.0.1"
PUERTO_DEFAULT = 8420
POR_MINUTO_DEFAULT = 30
RAFAGA_DEFAULT = 5

#: Variantes de localhost que siempre pueden hablar con el servidor: uso directo y proxy local.
HOSTS_LOCALES_DEFAULT = ("localhost", "127.0.0.1", "::1")

#: Tope de cubetas del limitador por IP: acota la memoria de proceso (una entrada por IP vista).
CUBETAS_MAX = 10_000


def _host_sin_puerto(host: str) -> str:
    """La parte de host del encabezado `Host`, en minúsculas y sin puerto.

    "127.0.0.1:8420" -> "127.0.0.1"; "[::1]:8420" -> "::1". El puerto no participa en la comparación:
    el mismo host puede llegar por el que sea (lo elige el proxy delante); lo que importa es el nombre.
    """
    host = host.strip().lower()
    if host.startswith("["):  # IPv6 va entre corchetes en el encabezado
        fin = host.find("]")
        return host[1:fin] if fin != -1 else host
    return host.split(":", 1)[0]


class VerificadorHost(BaseHTTPMiddleware):
    """Rechaza con 421 los pedidos cuyo `Host` no está en la lista de permitidos.

    Es la protección estándar contra DNS rebinding: una página maliciosa puede hacer que su dominio
    resuelva a la IP de este proceso y el navegador manda el `Host` de ese dominio; si se acepta sin
    más, esa página habla con el servidor como si fuera suyo. La lista la arma `_hosts_permitidos()`.

    Se agrega después del limitador para quedar por fuera: un pedido rechazado acá no gasta el cupo.
    """

    def __init__(self, app, permitidos: set[str]) -> None:
        super().__init__(app)
        self.permitidos = {host.lower() for host in permitidos}

    async def dispatch(self, request: Request, call_next):
        host = request.headers.get("host")
        if not host or _host_sin_puerto(host) not in self.permitidos:
            return JSONResponse(
                {
                    "error": "host_no_permitido",
                    "mensaje": (
                        "El encabezado Host de este pedido no corresponde a este servidor. Si va detrás "
                        "de un reverse proxy, su dominio se declara en MCP_URUGUAY_HTTP_HOSTS_EXTRA."
                    ),
                },
                status_code=421,
            )
        return await call_next(request)


class SoloPost(BaseHTTPMiddleware):
    """Rechaza con 405 cualquier método que no sea POST en la ruta del servidor.

    Con `stateless_http=True` y `json_response=True` el canal es un POST por pedido: no hay un flujo
    de eventos que abrir con GET ni una sesión que cerrar con DELETE. Un `GET /mcp` dejaba la conexión
    abierta sin fin; con 40 abiertas el servidor seguía respondiendo, pero cada una ocupaba un socket
    hasta que el cliente cortaba (informe de fallas, 08/12/2026). El 405 dice qué hacer en vez de
    dejar al cliente esperando un evento que nunca llega.
    """

    def __init__(self, app, ruta: str = "/mcp") -> None:
        super().__init__(app)
        self.ruta = ruta

    async def dispatch(self, request: Request, call_next):
        if request.url.path == self.ruta and request.method != "POST":
            return JSONResponse(
                {
                    "error": "metodo_no_permitido",
                    "mensaje": (
                        "Este servidor MCP atiende solo POST: no mantiene un flujo de eventos abierto, "
                        "así que un GET no devuelve nada y deja la conexión colgada."
                    ),
                },
                status_code=405,
                headers={"Allow": "POST"},
            )
        return await call_next(request)


def _env_entero(nombre: str, defecto: int) -> int:
    """Lee una variable de entorno que tiene que ser un número entero.

    Un valor que no es entero corta el arranque con un mensaje que nombra la variable y lo que llegó:
    el traceback de un `int()` crudo no dice cuál variable quedó mal configurada.
    """
    crudo = os.environ.get(nombre)
    if crudo is None:
        return defecto
    try:
        return int(crudo)
    except ValueError:
        raise SystemExit(f"{nombre} tiene que ser un número entero (por defecto {defecto}); llegó: {crudo!r}") from None


def _hosts_permitidos() -> set[str]:
    """Los `Host` que esta instancia atiende: variantes de localhost, el host configurado y los extra.

    `MCP_URUGUAY_HTTP_HOSTS_EXTRA` (separados por coma) declara los dominios públicos cuando el proceso
    va detrás de un reverse proxy que reenvía el `Host` original; sin esa declaración, el proxy no pasa.
    """
    permitidos = {host.lower() for host in HOSTS_LOCALES_DEFAULT}
    permitidos.add(_host_sin_puerto(os.environ.get("MCP_URUGUAY_HTTP_HOST", HOST_DEFAULT)))
    extra = os.environ.get("MCP_URUGUAY_HTTP_HOSTS_EXTRA", "")
    permitidos.update(_host_sin_puerto(host) for host in extra.split(",") if host.strip())
    return permitidos


def _seguridad_para_transport(permitidos: set[str]) -> TransportSecuritySettings:
    """Le pasa al SDK la misma lista de hosts, en su formato: con y sin puerto.

    El SDK valida `Host` y `Origin` en su ruta `/mcp` con una lista propia que solo atiende localhost;
    sin esto, un host declarado pasaría nuestra capa y el SDK lo seguiría rechazando (y a la inversa:
    una IP de escucha distinta de localhost se rechazaría sin haberlo pedido).

    `Origin` cubre los dos esquemas y las dos formas de puerto: un navegador manda `https://host`
    sin puerto (el puerto por defecto no aparece) o `https://host:PUERTO` si no es el estándar; el
    SDK matchea exacto o por patrón `:*`, que exige un puerto explícito. Sin el esquema `https` la
    vitrina (`docs/vitrina.html`), que consulta `/mcp` con `fetch` desde el mismo origen, recibiría
    «Invalid Origin header».
    """
    patrones: list[str] = []
    origenes: list[str] = []
    for host in sorted(permitidos):
        nombre = f"[{host}]" if ":" in host else host  # IPv6 va entre corchetes en los encabezados
        patrones.extend((nombre, f"{nombre}:*"))
        origenes.extend((f"http://{nombre}", f"https://{nombre}", f"http://{nombre}:*", f"https://{nombre}:*"))
    return TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=patrones,
        allowed_origins=origenes,
    )


async def salud(request: Request) -> JSONResponse:
    """Liveness para monitoreo: sin datos, sin red, sin límite (el limitador la salta).

    `revision` identifica el commit exacto desplegado (o `null` en dev sin hornear); `version` sola
    no alcanza porque dos artefactos pueden compartir versión y diferir en código.
    """
    return JSONResponse(
        {"estado": "ok", "version": __version__, "schema_version": SCHEMA_VERSION, "revision": REVISION}
    )


def construir_app(servidor: "MCPServer") -> "Starlette":
    """La app de Starlette del servidor MCP, con limitador y lista de `Host` ya puestos."""
    paquete = os.environ.get("MCP_URUGUAY_HTTP_PAQUETE", "general")
    if paquete not in {"general", "comercial"}:
        raise SystemExit("MCP_URUGUAY_HTTP_PAQUETE: se espera general o comercial")
    notas = None
    if paquete == "comercial":
        from mcp_uruguay.comercial import NOTAS
        from mcp_uruguay.servidor import servidor_comercial

        servidor = servidor_comercial
        notas = NOTAS
    por_minuto = _env_entero("MCP_URUGUAY_RATE_LIMIT_POR_MIN", POR_MINUTO_DEFAULT)
    rafaga = _env_entero("MCP_URUGUAY_RATE_LIMIT_RAFAGA", RAFAGA_DEFAULT)
    permitidos = _hosts_permitidos()
    app = servidor.streamable_http_app(
        stateless_http=True,
        json_response=True,
        transport_security=_seguridad_para_transport(permitidos),
    )
    from mcp_uruguay.api import APIAguaAgro

    app.routes[0:0] = [Route("/health", salud), *APIAguaAgro(servidor, notas=notas).rutas()]
    app.add_middleware(SoloPost, ruta="/mcp")  # el más interno: un GET gastado gasta cupo del limitador
    app.add_middleware(LimitadorPorIP, por_minuto=por_minuto, rafaga=rafaga)
    app.add_middleware(VerificadorHost, permitidos=permitidos)
    return app


def ejecutar_remoto(servidor: "MCPServer") -> None:
    """Arranca el servidor por streamable-http. Host/puerto por variables de entorno.

    Escucha en 127.0.0.1 por defecto a propósito: se asume un reverse proxy (nginx/Caddy) delante
    que termina TLS — este proceso nunca queda expuesto directo a internet (ver el plan).
    `proxy_headers=False` también lo es: uvicorn no reescribe la IP de cliente desde
    `X-Forwarded-For` (de ese encabezado decide el limitador, y solo si el proxy es local);
    dejarlo activo haría que cualquiera invente su IP por encabezado.
    """
    import uvicorn

    host = os.environ.get("MCP_URUGUAY_HTTP_HOST", HOST_DEFAULT)
    puerto = _env_entero("MCP_URUGUAY_HTTP_PORT", PUERTO_DEFAULT)
    app = construir_app(servidor)
    uvicorn.run(app, host=host, port=puerto, log_level="info", proxy_headers=False, access_log=False)

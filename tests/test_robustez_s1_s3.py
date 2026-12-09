"""Regresión de la verificación independiente de S1 (R1, caché) y S3 (remoto).

S1: cada bajada va a su propia carpeta `.nuevo-*` dentro de `ruta.parent` y se publica con
`os.replace`; la copia publicada nunca queda rasgada aunque dos clientes bajen a la vez.
S3: la allowlist de `Host` (formas sin puerto, IPv6 entre corchetes, sufijos engañosos), la misma
lista llega al SDK por `transport_security`, los envs inválidos cortan el arranque nombrando la
variable, y el limitador acota su memoria sin desalojar la cubeta del pedido que llega.
"""

from __future__ import annotations

import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path

import pytest
from starlette.testclient import TestClient
from uydatos import salto_grande

from mcp_uruguay import cache, remoto
from mcp_uruguay.herramientas import agua
from mcp_uruguay.servidor import servidor_piloto

# --- S1: concurrencia de la caché ---------------------------------------------------------------


def test_archivo_en_paralelo_no_publica_una_copia_rasgada(tmp_path):
    """Dos clientes bajan el mismo archivo con contenidos distintos: gana uno entero, nunca una mezcla."""
    ruta = tmp_path / "fuente" / "dato.bin"
    dentro = threading.Barrier(2, timeout=5)

    def bajar_de(etiqueta):
        def bajar(destino):
            destino = Path(destino)
            dentro.wait()
            with destino.open("wb") as fh:
                for _ in range(20):
                    fh.write(etiqueta.encode() * 5_000)
                    fh.flush()

        return bajar

    def correr(etiqueta):
        return cache.archivo(ruta, bajar_de(etiqueta), lambda p: Path(p).read_bytes(), ttl=0)

    with ThreadPoolExecutor(max_workers=2) as pool:
        resultados = list(pool.map(correr, "AB"))
    assert all(datos in (b"A" * 100_000, b"B" * 100_000) for datos, _ in resultados)
    final = ruta.read_bytes()
    assert set(final) in ({ord("A")}, {ord("B")})
    assert len(final) == 100_000
    assert not [p for p in ruta.parent.iterdir() if p.name.startswith(".nuevo-")]


def test_archivo_publica_solo_con_replace_atomico(tmp_path, monkeypatch):
    """El destino final no existe mientras se baja y aparece por `os.replace`."""
    ruta = tmp_path / "fuente" / "dato.bin"
    existia = []
    reemplazos = []
    real = os.replace

    def bajar(destino):
        existia.append(ruta.exists())
        Path(destino).write_bytes(b"nuevo")

    def espia(origen, destino):
        reemplazos.append(Path(destino))
        return real(origen, destino)

    monkeypatch.setattr(os, "replace", espia)
    datos, _ = cache.archivo(ruta, bajar, lambda p: Path(p).read_bytes(), ttl=0)
    assert datos == b"nuevo"
    assert existia == [False]
    assert reemplazos == [ruta]


def test_sg_en_paralelo_publica_un_archivo_completo(monkeypatch, cache_temporal):
    """Dos `sg_lecturas` del mismo mes a la vez: el XML publicado es de un solo hilo, completo."""
    dentro = threading.Barrier(2, timeout=5)
    etiquetas = {}

    def descargar(estacion, desde, hasta, destino):
        etiqueta = etiquetas[threading.current_thread().name]
        destino = Path(destino)
        dentro.wait()
        with destino.open("w", encoding="utf-8") as fh:
            for _ in range(20):
                fh.write(etiqueta * 5_000)
                fh.flush()
        return destino

    def leer(ruta):
        return [{"fecha": datetime(2026, 8, 1, 12, 0), "valor": Path(ruta).read_text(encoding="utf-8")}]

    monkeypatch.setattr(salto_grande, "descargar_datos", descargar)
    monkeypatch.setattr(salto_grande, "leer_datos", leer)

    def correr(i):
        etiquetas[threading.current_thread().name] = "AB"[i]
        return cache.sg_lecturas("SG", date(2026, 8, 1), date(2026, 8, 31), hoy=date(2026, 10, 9))

    with ThreadPoolExecutor(max_workers=2) as pool:
        lecturas = list(pool.map(correr, range(2)))
    assert all(len(r[0]) == 1 for r in lecturas)
    (publicado,) = (cache_temporal / "salto_grande").glob("*.xml")
    texto = publicado.read_text(encoding="utf-8")
    assert set(texto) in ({"A"}, {"B"})
    assert len(texto) == 100_000
    assert not [p for p in publicado.parent.iterdir() if p.name.startswith(".nuevo-")]


def test_el_indice_de_localidades_se_reemplaza_atomico(cache_temporal, monkeypatch):
    """Dos lectores del índice a la vez: el JSON final es válido y completo, y se publicó con replace."""
    carpeta = cache_temporal / "ose"
    carpeta.mkdir(parents=True)
    filas = ["LOCALIDAD;DEPARTAMENTO"] + [f"Localidad {i};Departamento {i % 19}" for i in range(5_000)]
    rutas = []
    for nombre in ("bacteriologico", "fisicoquimico"):
        p = carpeta / f"{nombre}.csv"
        p.write_text("\n".join(filas), encoding="utf-8")
        rutas.append(p)

    destinos = []
    real = os.replace

    def espia(origen, destino):
        destinos.append(Path(destino))
        return real(origen, destino)

    monkeypatch.setattr(os, "replace", espia)
    with ThreadPoolExecutor(max_workers=2) as pool:
        resultados = list(pool.map(lambda _: agua._localidades_ose(rutas), range(2)))
    assert all(r["Localidad 1"] == "Departamento 1" for r in resultados)
    guardado = json.loads((carpeta / "localidades.json").read_text(encoding="utf-8"))
    assert len(guardado["localidades"]) == 5_000
    assert guardado["sellos"] == [r.stat().st_mtime for r in rutas]
    assert (carpeta / "localidades.json") in destinos
    assert not [p for p in carpeta.iterdir() if p.name.startswith(".nuevo-")]


def _windows_niega_el_primer_reemplazo(monkeypatch):
    """`os.replace` falla una vez por destino con `PermissionError`, como Windows cuando otro hilo o
    proceso está reemplazando el mismo archivo justo ahora (visto en el CI de windows-latest)."""
    real = os.replace
    negados: set[str] = set()

    def reemplazar(origen, destino):
        if str(destino) not in negados:
            negados.add(str(destino))
            raise PermissionError(5, "Access is denied")
        return real(origen, destino)

    monkeypatch.setattr(os, "replace", reemplazar)
    return negados


def test_el_indice_de_localidades_reintenta_si_windows_niega_el_reemplazo(cache_temporal, monkeypatch):
    carpeta = cache_temporal / "ose"
    carpeta.mkdir(parents=True)
    ruta = carpeta / "bacteriologico.csv"
    ruta.write_text("LOCALIDAD;DEPARTAMENTO\nSalto;Salto\n", encoding="utf-8")
    negados = _windows_niega_el_primer_reemplazo(monkeypatch)

    assert agua._localidades_ose([ruta]) == {"Salto": "Salto"}

    guardado = json.loads((carpeta / "localidades.json").read_text(encoding="utf-8"))
    assert guardado["localidades"] == {"Salto": "Salto"}
    assert str(carpeta / "localidades.json") in negados
    assert not [p for p in carpeta.iterdir() if p.name.startswith(".")]


def test_la_copia_de_ose_y_su_ficha_reintentan_si_windows_niega_el_reemplazo(cache_temporal, monkeypatch):
    url = "https://datos.example/descarga.csv"
    monkeypatch.setattr(agua.ose, "recursos_vigentes", lambda: {"area": {"url": url}})
    monkeypatch.setattr(agua.ose, "hace_falta_bajar", lambda *args: (True, ""))
    monkeypatch.setattr(agua.ose, "leer", lambda ruta: None)
    monkeypatch.setattr(agua.red, "bajar", lambda url, ruta: ruta.write_bytes(b"datos"))
    negados = _windows_niega_el_primer_reemplazo(monkeypatch)

    ruta = agua._archivo_ose("area")

    carpeta = cache_temporal / "ose"
    assert ruta.read_bytes() == b"datos"
    assert json.loads((carpeta / "area.origen.json").read_text(encoding="utf-8"))["url"] == url
    assert {str(carpeta / "area.csv"), str(carpeta / "area.origen.json")} <= negados
    assert not [p for p in carpeta.iterdir() if p.name.startswith(".")]


# --- S3: allowlist de Host ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("encabezado", "esperado"),
    [
        ("127.0.0.1:8420", "127.0.0.1"),
        ("localhost:8420", "localhost"),
        ("[::1]:8420", "::1"),
        ("[::1]", "::1"),
        ("LOCALHOST", "localhost"),
        ("  Mi.Dominio.COM  ", "mi.dominio.com"),
        ("[2001:db8::1]:9000", "2001:db8::1"),
    ],
)
def test_host_sin_puerto(encabezado, esperado):
    assert remoto._host_sin_puerto(encabezado) == esperado


@pytest.mark.parametrize(
    "encabezado",
    ["localhost.evil.com", "127.0.0.1.evil.com", "evil.example"],
)
def test_un_host_con_sufijo_enganoso_responde_421(monkeypatch, encabezado):
    monkeypatch.setenv("MCP_URUGUAY_RATE_LIMIT_RAFAGA", "100")
    with TestClient(remoto.construir_app(servidor_piloto), base_url="http://127.0.0.1:8420") as cliente:
        respuesta = cliente.get("/mcp", headers={"host": encabezado})
    assert respuesta.status_code == 421
    assert respuesta.json()["error"] == "host_no_permitido"


def test_las_formas_sin_puerto_de_localhost_pasan(monkeypatch):
    # Con POST y no con GET: llegar al SDK por `GET /mcp` abre una cola SSE que no termina.
    monkeypatch.setenv("MCP_URUGUAY_RATE_LIMIT_RAFAGA", "100")
    cuerpo = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    with TestClient(remoto.construir_app(servidor_piloto), base_url="http://127.0.0.1:8420") as cliente:
        codigos = [
            cliente.post(
                "/mcp", json=cuerpo, headers={"Accept": "application/json, text/event-stream", "host": h}
            ).status_code
            for h in ("localhost", "127.0.0.1", "[::1]")
        ]
    assert 421 not in codigos


def test_la_allowlist_llega_al_sdk_por_transport_security(monkeypatch):
    monkeypatch.delenv("MCP_URUGUAY_HTTP_HOST", raising=False)
    monkeypatch.delenv("MCP_URUGUAY_HTTP_HOSTS_EXTRA", raising=False)
    monkeypatch.setenv("MCP_URUGUAY_HTTP_HOSTS_EXTRA", "datos.example.com, [2001:db8::1]:8443")
    capturado = {}

    class ServidorEspia:
        def streamable_http_app(self, **kw):
            capturado.update(kw)
            from starlette.applications import Starlette

            return Starlette()

    remoto.construir_app(ServidorEspia())
    seguridad = capturado["transport_security"]
    assert seguridad.enable_dns_rebinding_protection is True
    assert {"datos.example.com", "datos.example.com:*", "[2001:db8::1]", "[2001:db8::1]:*"} <= set(
        seguridad.allowed_hosts
    )
    assert "http://datos.example.com:*" in seguridad.allowed_origins


# --- S3: limitador y envs -----------------------------------------------------------------------


def test_la_memoria_del_limitador_no_pasa_el_tope_y_conserva_la_ip_que_llega():
    limite = remoto.LimitadorPorIP(None, por_minuto=60, rafaga=1, max_cubetas=10)
    for i in range(200):
        ip = f"10.0.{i // 256}.{i % 256}"
        limite._permitido(ip)
        assert ip in limite._cubetas
        assert len(limite._cubetas) <= 10


def test_un_pedido_nunca_desaloja_su_propia_cubeta():
    limite = remoto.LimitadorPorIP(None, por_minuto=60, rafaga=2, max_cubetas=1)
    assert limite._permitido("A")[0]
    assert limite._permitido("A")[0]  # la cubeta en uso no se toca
    assert set(limite._cubetas) == {"A"}
    assert limite._permitido("B")[0]  # la IP nueva entra y reemplaza a la anterior
    assert set(limite._cubetas) == {"B"}


@pytest.mark.parametrize(
    ("nombre", "defecto"),
    [
        ("MCP_URUGUAY_HTTP_PORT", 8420),
        ("MCP_URUGUAY_RATE_LIMIT_POR_MIN", 30),
        ("MCP_URUGUAY_RATE_LIMIT_RAFAGA", 5),
    ],
)
def test_una_env_malformada_nombra_variable_valor_y_defecto(monkeypatch, nombre, defecto):
    monkeypatch.setenv(nombre, "no-es-numero")
    with pytest.raises(SystemExit) as excinfo:
        remoto._env_entero(nombre, defecto)
    mensaje = str(excinfo.value)
    assert nombre in mensaje
    assert "no-es-numero" in mensaje
    assert str(defecto) in mensaje

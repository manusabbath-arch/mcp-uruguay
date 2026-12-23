"""El CLI de aceptación conserva evidencia y falla con salida no exitosa; servidor controlado, sin fuentes."""

import json
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

import pytest

from mcp_uruguay.comercial import HERRAMIENTAS, NOTAS
from mcp_uruguay.estado_comercial import RegistroEstado

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "aceptar_comercial.py"
CASOS = [{"funcion": n, "argumentos": {}} for n in sorted(HERRAMIENTAS)]


@pytest.fixture
def endpoint():
    llamadas = []
    fallas = set()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def responder(self, contenido):
            cuerpo = json.dumps(contenido).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def datos(self, nombre):
            return {
                "fuente": "fixture de transporte",
                "bajado": "2026-12-14T00:00-03:00",
                "procedencia": [{"licencia": "fixture, no una licencia real"}],
                "nombre": nombre,
            }

        def do_POST(self):
            mensaje = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            llamadas.append(mensaje["method"])
            if mensaje["method"] == "tools/list":
                result = {"tools": [{"name": n} for n in HERRAMIENTAS]}
                if "catalogo_paginado" in fallas:
                    if mensaje.get("params", {}).get("cursor") == "segunda":
                        result = {"tools": [{"name": "vencimientos_dgi"}]}
                    else:
                        result["nextCursor"] = "segunda"
                elif "catalogo_duplicado" in fallas:
                    result["tools"].append({"name": "clima"})
            else:
                nombre = mensaje["params"]["name"]
                result = {"isError": nombre in fallas, "structuredContent": self.datos(nombre)}
            self.responder({"jsonrpc": "2.0", "id": 1, "result": result})

        def do_GET(self):
            ruta = urlsplit(self.path).path
            llamadas.append(ruta)
            if ruta == "/v1/origen.json" and "redireccion" in fallas:
                self.send_response(302)
                self.send_header("Location", f"http://localhost:{self.server.server_port}/redireccion")
                self.end_headers()
            elif ruta in {"/v1/origen.json", "/redireccion"}:
                notas = {n: dict(NOTAS[n]) for n in HERRAMIENTAS}
                if "origen_vacio" in fallas:
                    notas = {n: {} for n in HERRAMIENTAS}
                elif "origen_sin_licencia" in fallas:
                    notas["clima"]["licencia"] = {}
                self.responder(notas)
            elif ruta == "/v1/estado-datos.json":
                registro = RegistroEstado()
                for n in HERRAMIENTAS - fallas:
                    if not ("estado_sin_observacion" in fallas and n == "clima"):
                        registro.anotar(n, self.datos(n))
                estado = registro.leer()
                if "estado_vacio" in fallas:
                    estado = {"funciones": [{"funcion": n} for n in HERRAMIENTAS]}
                elif "estado_sin_resumen" in fallas:
                    estado["funciones"][0]["ultima_respuesta"] = {}
                elif "estado_periodo_incompleto" in fallas:
                    estado["funciones"][0]["ultima_respuesta"]["periodo_respuesta"] = {}
                elif "estado_cobertura_incompleta" in fallas:
                    estado["funciones"][0]["ultima_respuesta"]["cobertura"] = {}
                self.responder(estado)
            else:
                self.responder(self.datos(ruta.rsplit("/", 1)[-1]))

    servidor = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    hilo = Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    try:
        yield f"http://127.0.0.1:{servidor.server_port}", llamadas, fallas
    finally:
        servidor.shutdown()
        hilo.join(timeout=5)
        servidor.server_close()


def correr(tmp_path, url, casos=CASOS, extra=()):
    entrada, salida = tmp_path / "casos.json", tmp_path / "evidencia.json"
    entrada.write_text(json.dumps(casos), encoding="utf-8")
    resultado = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--url",
            url,
            "--casos",
            str(entrada),
            "--salida",
            str(salida),
            "--intervalo",
            "0",
            "--timeout",
            "5",
            *extra,
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    return resultado, salida


@pytest.mark.parametrize("falla", [False, True])
def test_cli_ejercido_conserva_respuestas_y_no_declara_exito_si_una_falla(tmp_path, endpoint, falla):
    url, llamadas, fallas = endpoint
    if falla:
        fallas.add("calidad_agua")
    r, salida = correr(tmp_path, url)
    assert r.returncode == (1 if falla else 0), r.stderr
    documento = json.loads(salida.read_text(encoding="utf-8"))
    assert documento["completo"] is (not falla)
    assert len(documento["casos"]) == 5
    assert sum(c["ok"] for c in documento["casos"]) == (4 if falla else 5)
    assert llamadas.count("tools/call") == 5
    assert documento["origen"] and documento["estado"]
    if falla:
        registro = next(c for c in documento["casos"] if c["funcion"] == "calidad_agua")
        assert registro["mcp"]["isError"] and registro["error"]


def test_el_cli_rechaza_manifiesto_incompleto_antes_de_contactar(tmp_path, endpoint):
    url, llamadas, _ = endpoint
    r, salida = correr(tmp_path, url, CASOS[:-1])
    assert r.returncode == 2 and "exactamente" in r.stderr
    assert not salida.exists() and not llamadas


def test_el_cli_no_pisa_evidencia_anterior(tmp_path, endpoint):
    url, llamadas, _ = endpoint
    salida = tmp_path / "evidencia.json"
    salida.write_text("conservar", encoding="utf-8")
    r, _ = correr(tmp_path, url)
    assert r.returncode == 2 and "no se sobrescribe" in r.stderr
    assert salida.read_text(encoding="utf-8") == "conservar" and not llamadas


@pytest.mark.parametrize(
    "falla",
    [
        "origen_vacio",
        "origen_sin_licencia",
        "estado_vacio",
        "estado_sin_observacion",
        "estado_sin_resumen",
        "estado_periodo_incompleto",
        "estado_cobertura_incompleta",
    ],
)
def test_cli_rechaza_metadatos_incompletos(tmp_path, endpoint, falla):
    url, _, fallas = endpoint
    fallas.add(falla)
    r, salida = correr(tmp_path, url)
    documento = json.loads(salida.read_text(encoding="utf-8"))
    assert r.returncode == 1
    assert documento["completo"] is False and documento["error"]
    assert all(c["ok"] for c in documento["casos"])


def test_cli_no_sigue_redireccion_a_otro_origen(tmp_path, endpoint):
    url, llamadas, fallas = endpoint
    fallas.add("redireccion")
    r, salida = correr(tmp_path, url)
    documento = json.loads(salida.read_text(encoding="utf-8"))
    assert r.returncode == 1
    assert documento["completo"] is False and "redirecci" in documento["error"].lower()
    assert "/redireccion" not in llamadas


@pytest.mark.parametrize("falla", ["catalogo_paginado", "catalogo_duplicado"])
def test_cli_rechaza_catalogo_incompleto_o_duplicado_antes_de_consultar(tmp_path, endpoint, falla):
    url, llamadas, fallas = endpoint
    fallas.add(falla)
    r, salida = correr(tmp_path, url)
    documento = json.loads(salida.read_text(encoding="utf-8"))
    assert r.returncode == 1
    assert documento["completo"] is False and documento["error"]
    assert documento["casos"] == [] and llamadas == ["tools/list"]

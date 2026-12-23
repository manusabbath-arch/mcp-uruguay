"""Aceptación explícita de un endpoint comercial; guarda evidencia, no publica ni despliega.

    uv run --extra remoto python scripts/aceptar_comercial.py --url http://127.0.0.1:8420 \
        --casos casos.json --salida evidencia.json

Los cinco casos deben contener funcion y argumentos. Se llama a cada uno por MCP y JSON.
La procedencia puede ser de caché: un resultado exitoso no prueba disponibilidad del proveedor.
"""

from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from mcp_uruguay.comercial import HERRAMIENTAS


class SinRedirecciones(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("Redirección rechazada: el endpoint debe responder directamente.")


def _texto(valor):
    return isinstance(valor, str) and bool(valor.strip())


def _enlace(valor):
    return _texto(valor) and urlsplit(valor).scheme == "https" and bool(urlsplit(valor).hostname)


def _periodo_valido(periodo):
    return periodo is None or (
        isinstance(periodo, dict) and all(_texto(periodo.get(k)) for k in ("desde", "hasta", "precision"))
    )


def _conteo(valor):
    return type(valor) is int and valor >= 0


def _cobertura_valida(cobertura):
    return cobertura is None or (
        isinstance(cobertura, dict)
        and _texto(cobertura.get("coleccion"))
        and _conteo(cobertura.get("registros"))
        and "valores_nulos" in cobertura
        and (cobertura["valores_nulos"] is None or _conteo(cobertura["valores_nulos"]))
    )


def _validar_metadatos(origen, estado, exitosas):
    if not isinstance(origen, dict) or set(origen) != HERRAMIENTAS:
        raise ValueError("Las notas de origen no cubren exactamente las cinco funciones.")
    for nota in origen.values():
        if not isinstance(nota, dict):
            raise ValueError("Nota de origen incompleta.")
        conjuntos, licencia = nota.get("conjuntos"), nota.get("licencia")
        if not (
            _texto(nota.get("proveedor"))
            and _texto(nota.get("cambios"))
            and isinstance(conjuntos, list)
            and conjuntos
            and all(isinstance(c, dict) and _texto(c.get("nombre")) and _enlace(c.get("url")) for c in conjuntos)
            and isinstance(licencia, dict)
            and _texto(licencia.get("nombre"))
            and _enlace(licencia.get("url"))
        ):
            raise ValueError("Nota de origen incompleta: proveedor, conjuntos, licencia y cambios son obligatorios.")

    if (
        not isinstance(estado, dict)
        or estado.get("alcance") != "ultima_respuesta_del_proceso"
        or not _texto(estado.get("nota"))
    ):
        raise ValueError("Documento de estado incompleto.")
    funciones = estado.get("funciones")
    if not (
        isinstance(funciones, list)
        and len(funciones) == len(HERRAMIENTAS)
        and all(isinstance(f, dict) and _texto(f.get("funcion")) for f in funciones)
        and {f["funcion"] for f in funciones} == HERRAMIENTAS
    ):
        raise ValueError("El estado no cubre exactamente las cinco funciones.")
    for ficha in funciones:
        resumen = ficha.get("ultima_respuesta")
        marca = ficha.get("estado")
        if not _texto(ficha.get("proveedor")) or "ultima_respuesta" not in ficha:
            raise ValueError("Ficha de estado incompleta.")
        if marca == "sin_observaciones" and resumen is None and ficha["funcion"] not in exitosas:
            continue
        if not (
            marca == "respuesta_observada"
            and isinstance(resumen, dict)
            and {"periodo_respuesta", "ultimo_dato_fuente", "cobertura"} <= resumen.keys()
            and resumen["ultimo_dato_fuente"] is None
            and _periodo_valido(resumen["periodo_respuesta"])
            and _cobertura_valida(resumen["cobertura"])
            and isinstance(resumen.get("descargas_declaradas"), list)
            and all(_texto(d) for d in resumen["descargas_declaradas"])
            and isinstance(resumen.get("copia_vencida"), bool)
            and isinstance(resumen.get("advertencias"), list)
            and any(_texto(a) for a in resumen["advertencias"])
            and isinstance(resumen.get("faltantes"), dict)
        ):
            raise ValueError("Ficha de estado incompleta o sin respuesta observada para una función exitosa.")


def ejecutar(url: str, casos: list[dict], *, intervalo: float = 2.0, timeout: float = 180.0) -> dict:
    partes = urlsplit(url)
    if partes.scheme not in {"http", "https"} or not partes.hostname or partes.username or partes.password:
        raise ValueError("Se requiere una URL HTTP(S) explícita, sin credenciales.")
    if partes.query or partes.fragment or partes.path not in {"", "/"}:
        raise ValueError("La URL debe ser la raíz del servicio, sin query ni fragmento.")
    if partes.scheme == "http" and partes.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Fuera de loopback se requiere HTTPS.")
    if not isinstance(casos, list) or not all(isinstance(c, dict) for c in casos):
        raise ValueError("Los casos deben ser una lista de objetos JSON.")
    if len(casos) != len(HERRAMIENTAS) or {c.get("funcion") for c in casos} != HERRAMIENTAS:
        raise ValueError("Los casos deben incluir exactamente una vez cada una de las cinco funciones comerciales.")
    if any(not isinstance(c.get("argumentos"), dict) for c in casos):
        raise ValueError("Cada caso debe declarar argumentos como objeto JSON.")
    if not (math.isfinite(intervalo) and intervalo >= 0 and math.isfinite(timeout) and timeout > 0):
        raise ValueError("Intervalo no negativo y timeout positivo finito.")
    base = url.rstrip("/")
    ultima = None
    abridor = build_opener(SinRedirecciones())

    def pedir(ruta, payload=None):
        nonlocal ultima
        if ultima is not None:
            time.sleep(max(0.0, intervalo - (time.monotonic() - ultima)))
        ultima = time.monotonic()
        request = Request(base + ruta, headers={"Accept": "application/json, text/event-stream"})
        if payload is not None:
            request.data = json.dumps(payload).encode("utf-8")
            request.add_header("Content-Type", "application/json")
        with abridor.open(request, timeout=timeout) as respuesta:
            return json.load(respuesta)

    def rpc(metodo, params=None):
        respuesta = pedir("/mcp", {"jsonrpc": "2.0", "id": 1, "method": metodo, "params": params or {}})
        if "error" in respuesta:
            raise ValueError("El servidor devolvió un error MCP; no se presume su causa.")
        return respuesta["result"]

    informe = {
        "url": base,
        "alcance": "endpoint suministrado, no disponibilidad directa del proveedor",
        "casos": [],
        "completo": False,
    }
    try:
        catalogo = rpc("tools/list")
        if catalogo.get("nextCursor") is not None:
            raise ValueError("El catálogo MCP está paginado; no se puede certificar el paquete comercial completo.")
        nombres = [t["name"] for t in catalogo["tools"]]
        if len(nombres) != len(HERRAMIENTAS) or set(nombres) != HERRAMIENTAS:
            raise ValueError("El endpoint MCP no expone exactamente las cinco herramientas comerciales únicas.")
        for caso in casos:
            nombre, argumentos = caso["funcion"], caso["argumentos"]
            registro = {"funcion": nombre, "argumentos": argumentos, "ok": False}
            informe["casos"].append(registro)
            try:
                mcp = rpc("tools/call", {"name": nombre, "arguments": argumentos})
                registro["mcp"] = mcp
                if mcp.get("isError") or mcp.get("structuredContent") is None:
                    raise ValueError(
                        "La herramienta rechazó la consulta; revisar evidencia, no asumir un defecto local."
                    )
                datos = pedir(f"/v1/{nombre}?" + urlencode(argumentos))
                registro["json"] = datos
                if datos != mcp["structuredContent"]:
                    raise ValueError(
                        "Los transportes devolvieron resultados diferentes; puede haber cambiado la fuente."
                    )
                if not datos.get("procedencia") or not datos.get("fuente") or not datos.get("bajado"):
                    raise ValueError("Falta procedencia, fuente o descarga en la respuesta.")
                registro["copia_vencida"] = bool(datos.get("copia_vencida"))
                registro["ok"] = True
            except Exception as error:
                registro["error"] = str(error)
        informe["origen"] = pedir("/v1/origen.json")
        informe["estado"] = pedir("/v1/estado-datos.json")
        _validar_metadatos(informe["origen"], informe["estado"], {c["funcion"] for c in informe["casos"] if c["ok"]})
        informe["completo"] = len(informe["casos"]) == 5 and all(c["ok"] for c in informe["casos"])
    except Exception as error:
        informe["error"] = str(error)
    return informe


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument(
        "--url", required=True, help="raíz del endpoint autorizado; anónimo, sin credenciales ni redirecciones"
    )
    ap.add_argument(
        "--casos", required=True, type=Path, help="JSON con exactamente cinco casos y argumentos explícitos"
    )
    ap.add_argument("--salida", required=True, type=Path, help="archivo nuevo para respuestas completas y procedencia")
    ap.add_argument("--intervalo", type=float, default=2.0, help="segundos mínimos entre pedidos (default: 2)")
    ap.add_argument("--timeout", type=float, default=180.0, help="plazo por pedido en segundos (default: 180)")
    args = ap.parse_args()
    if args.salida.exists():
        ap.error("La salida ya existe; no se sobrescribe evidencia previa.")
    if not args.salida.parent.is_dir():
        ap.error("La carpeta de salida no existe; elegir una carpeta explícita antes de consultar.")
    try:
        casos = json.loads(args.casos.read_text(encoding="utf-8"))
        informe = ejecutar(args.url, casos, intervalo=args.intervalo, timeout=args.timeout)
    except (OSError, ValueError, TypeError) as error:
        ap.error(str(error))
    with args.salida.open("x", encoding="utf-8") as archivo:
        json.dump(informe, archivo, ensure_ascii=False, indent=2)
    print("ACEPTACION", "OK" if informe["completo"] else "INCOMPLETA", args.salida)
    return 0 if informe["completo"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

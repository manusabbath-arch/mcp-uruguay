"""Diagnóstico local de registros remotos; no ejecuta herramientas ni decide permisos."""

import asyncio
import json

from mcp_uruguay import comercial, contrato, servidor
from mcp_uruguay.api import APIAguaAgro


def variantes(propiedades):
    for campo in ("indice", "variable", "tipo", "moneda"):
        esquema = propiedades.get(campo, {})
        if "enum" in esquema:
            if "default" in esquema:
                valor = esquema["default"]
                yield f"{campo} omitido ({valor})", {campo: valor}
            for valor in esquema["enum"]:
                yield f"{campo}={valor}", {campo: valor}
            return
    yield "general", {}


def conjunto_de(nota, nombre, args, url):
    # No atribuir la licencia de otro conjunto del mismo organismo.
    for conjunto in nota.get("conjuntos", []):
        if conjunto["url"] == url:
            return conjunto
        if nombre == "balance_hidrico" and conjunto["nombre"] == f"inia-{args.get('variable')}-por-grilla":
            return conjunto
        if nombre == "precio_tierra" and conjunto["nombre"] == f"mgap-serie-precio-de-la-tierra-{args.get('tipo')}":
            return conjunto
    return None


def estado(info):
    if not info:
        return "pendiente"
    if info.local:
        return "calculo_local"
    if info.restringida:
        return "terminos_restrictivos"
    if info.licencia in contrato.LICENCIAS_VERIFICADAS:
        return "licencia_registrada"
    return "pendiente"


def diagnostico(nombre: str, args: dict) -> list[dict]:
    # Alquiler y tierra leen el selector devuelto; los deflactores, el argumento.
    especificar = contrato.ESPECIFICACIONES.get(nombre)
    citas = especificar(args, args) if especificar else []
    nota = comercial.NOTAS.get(nombre, {})
    filas = []
    for cita in citas or [None]:
        clave = cita.clave if cita else None
        info = contrato.FUENTES.get(clave)
        url = cita.url if cita else None
        conjunto = conjunto_de(nota, nombre, args, url)
        filas.append(
            {
                "fuente": clave,
                "proveedor": info.fuente if info else None,
                "url": url,
                "conjunto": conjunto,
                "estado": estado(info),
                "licencia": info.licencia if info else None,
                "licencia_url": nota["licencia"]["url"] if conjunto else None,
                "motivo": info.motivo_licencia if info and not info.licencia else None,
                "permiso_redistribucion": "pendiente",
                "privacidad": (
                    "El servidor remoto recibe la CI/RUT aunque el cálculo sea local. Revisar registros y retención."
                    if nombre == "validar_documento"
                    else "pendiente"
                ),
            }
        )
    return filas


async def matriz() -> list[dict]:
    filas = []
    for sufijo, instancia, notas in (
        ("", servidor.servidor_piloto, None),
        ("_comercial", servidor.servidor_comercial, comercial.NOTAS),
    ):
        mcp = {t.name: t for t in await instancia.list_tools()}
        api = await APIAguaAgro(instancia, notas=notas)._catalogo()
        for canal, fichas in (("mcp", mcp), ("json", api)):
            for nombre, ficha in sorted(fichas.items()):
                for variante, args in variantes(ficha.input_schema["properties"]):
                    for detalle in diagnostico(nombre, args):
                        filas.append({"canal": canal + sufijo, "operacion": nombre, "variante": variante, **detalle})
    return filas


if __name__ == "__main__":
    print(json.dumps(asyncio.run(matriz()), ensure_ascii=False, indent=2))

"""`bajado` cuando la respuesta se arma con más de una copia del disco.

El caso medido: `nivel_rio(estacion="Salto")` devolvió una lectura del 13/12 14:15 con un `bajado` de
primer nivel del 11/12 01:29 —la copia de noviembre— porque el rango por defecto (14 días) cruza el fin
de mes y la respuesta se quedaba con el sello más viejo. Quien cita esa cifra lee una fecha que no es
la de la copia que aportó el dato.

La regla: `bajado` es el de la copia que aportó el dato más nuevo. El rango completo, copia por copia,
sigue en `procedencia`.
"""

from __future__ import annotations

import os
from datetime import date, datetime, timedelta

import pytest
from conftest import BcuFalso, SgFalso
from uydatos import bcu, salto_grande

from mcp_uruguay import cache

ESTACION = "A501258E"


def _sellar(ruta, cuando: datetime) -> None:
    """Fija el mtime de una copia, que es lo que `cache.sello` lee como `bajado`."""
    epoch = cuando.timestamp()
    os.utime(ruta, (epoch, epoch))


def _carpeta_sg() -> "os.PathLike[str]":
    return cache.directorio() / "salto_grande"


def _dos_meses(monkeypatch) -> tuple:
    """Noviembre y diciembre en disco, con noviembre bajado antes que diciembre.

    El rango pedido (30/11 a 13/12) cruza el fin de mes: es el caso que reportó el roadmap.
    """
    falso = SgFalso(altura=lambda f: 5.0 + (f.day % 3), hasta=date(2026, 12, 13))
    monkeypatch.setattr(salto_grande, "descargar_datos", falso)
    cache.sg_lecturas(ESTACION, date(2026, 11, 30), date(2026, 12, 13), hoy=date(2026, 12, 13))
    carpeta = _carpeta_sg()
    noviembre = carpeta / f"{ESTACION}_2026-11.xml"
    diciembre = carpeta / f"{ESTACION}_2026-12.xml"
    ahora = cache.ahora()
    # Noviembre posterior al cierre de su mes (así no se vuelve a pedir) y diciembre fresco, dentro de
    # la media hora: la segunda llamada no lo re-descarga y conserva el sello fijado.
    _sellar(noviembre, ahora - timedelta(days=2))
    _sellar(diciembre, ahora - timedelta(minutes=5))
    return noviembre, diciembre


def test_nivel_rio_cita_la_copia_del_dato_mas_nuevo(monkeypatch, cache_temporal):
    """Dos meses en disco: la copia que aporta la última lectura es la que se cita."""
    noviembre, diciembre = _dos_meses(monkeypatch)

    lecturas, bajado = cache.sg_lecturas(ESTACION, date(2026, 11, 30), date(2026, 12, 13), hoy=date(2026, 12, 13))

    ultima = max(f["fecha"] for f in lecturas)
    assert ultima.date() == date(2026, 12, 13), "la última lectura tiene que ser del mismo día que se cita"
    assert bajado == cache.sello(diciembre)
    assert bajado != cache.sello(noviembre)


def test_cotizacion_cita_la_copia_del_dato_mas_nuevo(monkeypatch, cache_temporal):
    """Un rango que cruza el fin de mes en el BCU: se cita la copia del mes que aporta el último día."""
    falso = BcuFalso(hasta=date(2026, 12, 13))
    monkeypatch.setattr(bcu, "descargar", falso)
    moneda = 2225  # dólar
    cache.bcu_serie(moneda, date(2026, 11, 30), date(2026, 12, 13), hoy=date(2026, 12, 13))
    carpeta = cache.directorio() / "bcu"
    noviembre = carpeta / f"{moneda}_2026-11.xml"
    diciembre = carpeta / f"{moneda}_2026-12.xml"
    ahora = cache.ahora()
    _sellar(noviembre, ahora - timedelta(days=2))
    _sellar(diciembre, ahora - timedelta(minutes=5))
    monkeypatch.setattr(bcu, "descargar", lambda *a, **k: pytest.fail("no debe bajarse: las copias ya existen"))

    serie, bajado = cache.bcu_serie(moneda, date(2026, 11, 30), date(2026, 12, 13), hoy=date(2026, 12, 13))

    assert max(serie).month == 12, "el BCU no publica los fines de semana: el último día es el viernes"
    assert bajado == cache.sello(diciembre)
    assert bajado != cache.sello(noviembre)


def test_una_copia_sin_datos_no_tapa_la_que_aporto(monkeypatch, cache_temporal):
    """El mes en curso vacío no puede citarse por encima del mes que sí trajo valores."""
    moneda = 2225
    carpeta = cache.directorio() / "bcu"
    carpeta.mkdir(parents=True, exist_ok=True)
    noviembre = carpeta / f"{moneda}_2026-11.xml"
    noviembre.write_text(
        '<?xml version="1.0" encoding="utf-8"?>'
        '<SOAP-ENV:Envelope xmlns:SOAP-ENV="http://schemas.xmlsoap.org/soap/envelope/"><SOAP-ENV:Body>'
        '<wsbcucotizaciones.ExecuteResponse xmlns="Cotiza"><Salida xmlns="Cotiza">'
        "<respuestastatus><status>1</status><codigoerror>0</codigoerror><mensaje/></respuestastatus>"
        "<datoscotizaciones>"
        '<datoscotizaciones.dato xmlns="Cotiza"><Fecha>2026-11-30</Fecha><Moneda>2225</Moneda>'
        "<Nombre>X</Nombre><CodigoISO>X</CodigoISO><Emisor>X</Emisor>"
        "<TCC>40.0</TCC><TCV>40.0</TCV><ArbAct>1</ArbAct><FormaArbitrar>0</FormaArbitrar>"
        "</datoscotizaciones.dato></datoscotizaciones></Salida></wsbcucotizaciones.ExecuteResponse>"
        "</SOAP-ENV:Body></SOAP-ENV:Envelope>",
        encoding="utf-8",
    )
    diciembre = carpeta / f"{moneda}_2026-12.xml"
    diciembre.write_text(
        '<?xml version="1.0" encoding="utf-8"?>'
        '<SOAP-ENV:Envelope xmlns:SOAP-ENV="http://schemas.xmlsoap.org/soap/envelope/"><SOAP-ENV:Body>'
        '<wsbcucotizaciones.ExecuteResponse xmlns="Cotiza"><Salida xmlns="Cotiza">'
        "<respuestastatus><status>0</status><codigoerror>104</codigoerror><mensaje>sin datos</mensaje>"
        "</respuestastatus><datoscotizaciones/></Salida></wsbcucotizaciones.ExecuteResponse>"
        "</SOAP-ENV:Body></SOAP-ENV:Envelope>",
        encoding="utf-8",
    )
    ahora = cache.ahora()
    _sellar(noviembre, ahora - timedelta(days=2))
    _sellar(diciembre, ahora - timedelta(minutes=5))

    serie, bajado = cache.bcu_serie(moneda, date(2026, 11, 30), date(2026, 12, 13), hoy=date(2026, 12, 13))

    assert set(serie) == {date(2026, 11, 30)}
    assert bajado == cache.sello(noviembre), "la copia vacía de diciembre no aportó ningún valor"

"""Dos escritores BCU, intercalados sin azar ni acceso a la fuente."""

from __future__ import annotations

import multiprocessing
import os
import tempfile
import time
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from uydatos import bcu

from mcp_uruguay import cache

MES = date(2026, 10, 1)
HOY = date(2026, 10, 9)
MONEDA = 2225
SERIE = {date(2026, 10, d): 40.0 for d in (1, 2, 5, 6, 7, 8, 9)}


def _descargar(sin_datos, moneda, desde, hasta, destino):
    filas = "".join(
        f"<datoscotizaciones.dato><Fecha>{dia}</Fecha><Moneda>{moneda}</Moneda>"
        f"<TCC>{valor}</TCC><TCV>{valor}</TCV></datoscotizaciones.dato>"
        for dia, valor in ({} if sin_datos else SERIE).items()
    )
    ruta = destino / f"{moneda}_{desde}.xml"
    ruta.write_text(
        '<Salida xmlns="Cotiza"><respuestastatus><status>1</status><codigoerror>0</codigoerror>'
        f"</respuestastatus><datoscotizaciones>{filas}</datoscotizaciones></Salida>",
        encoding="utf-8",
    )
    return [ruta]


def _publicar_valida(ruta):
    # El hijo spawn no hereda el monkeypatch del padre.
    with patch.object(bcu, "descargar", lambda *args: _descargar(False, *args)):
        cache._refrescar_mes_bcu(MONEDA, MES, ruta, tolera_sin_datos=True)


class TestEscritoresBcu(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        entorno = patch.dict(os.environ, {"MCP_URUGUAY_CACHE": scratch.name})
        entorno.start()
        self.addCleanup(entorno.stop)
        self.ruta = Path(scratch.name) / "bcu" / "2225_2026-10.xml"

    def _intercalar(self, otro_proceso):
        ruta = self.ruta
        publicar = cache._poner_en_su_lugar
        evidencia_b = []

        def intercalar(nueva, destino):
            if not evidencia_b:
                self.assertFalse(ruta.exists())
                with self.assertRaisesRegex(bcu.BcuInvalido, "sin datos"):
                    bcu.leer_crudo(nueva, MONEDA)
                if otro_proceso:
                    hijo = multiprocessing.get_context("spawn").Process(target=_publicar_valida, args=(ruta,))
                    hijo.start()
                    try:
                        hijo.join(timeout=10)
                        self.assertFalse(hijo.is_alive(), "B no pudo publicar mientras A esperaba")
                        self.assertEqual(hijo.exitcode, 0)
                    finally:
                        if hijo.is_alive():
                            hijo.terminate()
                            hijo.join(timeout=5)
                        hijo.close()
                else:
                    with patch.object(cache, "_poner_en_su_lugar", publicar):
                        _publicar_valida(ruta)
                self.assertEqual(bcu.leer_crudo(ruta, MONEDA), SERIE)
                evidencia_b.append((ruta.read_bytes(), ruta.stat().st_mtime_ns, cache.sello(ruta)))
            publicar(nueva, destino)

        with (
            patch.object(bcu, "descargar", side_effect=lambda *args: _descargar(True, *args)) as descarga,
            patch.object(cache, "_poner_en_su_lugar", intercalar),
            cache.vigilar_copias() as avisos,
        ):
            serie, bajado = cache.bcu_serie(MONEDA, MES, HOY, hoy=HOY)
        self.assertEqual(serie, SERIE)
        self.assertEqual(evidencia_b, [(ruta.read_bytes(), ruta.stat().st_mtime_ns, bajado)])
        self.assertEqual(avisos, [])
        self.assertEqual(descarga.call_count, 1)
        self.assertEqual(list(ruta.parent.glob(".nuevo-*")), [])

    def test_intercalacion_en_el_mismo_proceso(self):
        self._intercalar(otro_proceso=False)

    def test_intercalacion_entre_procesos_spawn(self):
        self._intercalar(otro_proceso=True)

    def test_vacio_inicial_mantiene_ttl_y_no_se_usa_en_mes_cerrado(self):
        with patch.object(bcu, "descargar", side_effect=lambda *args: _descargar(True, *args)) as descarga:
            with cache.vigilar_copias() as avisos:
                serie, bajado = cache.bcu_serie(MONEDA, MES, HOY, hoy=HOY)
                self.assertEqual((serie, bajado), cache.bcu_serie(MONEDA, MES, HOY, hoy=HOY))
            self.assertEqual(serie, {})
            self.assertTrue(bajado)
            self.assertFalse(self.ruta.exists())
            self.assertEqual(descarga.call_count, 1)
            self.assertEqual(avisos, [])
            with self.assertRaisesRegex(bcu.BcuInvalido, "sin datos"):
                cache.bcu_serie(MONEDA, MES, HOY, hoy=date(2026, 11, 1))
            self.assertEqual(descarga.call_count, 2)
        self.assertEqual(list(self.ruta.parent.glob(".nuevo-*")), [])

    def test_vacio_no_renueva_copia_vencida_y_se_reintenta(self):
        self.ruta.parent.mkdir(parents=True)
        _publicar_valida(self.ruta)
        vieja = time.time() - 4 * cache.HORA
        os.utime(self.ruta, (vieja, vieja))
        antes = self.ruta.read_bytes(), self.ruta.stat().st_mtime_ns, cache.sello(self.ruta)
        with (
            patch.object(bcu, "descargar", side_effect=lambda *args: _descargar(True, *args)),
            cache.vigilar_copias() as avisos,
        ):
            serie, bajado = cache.bcu_serie(MONEDA, MES, HOY, hoy=HOY)
        self.assertEqual(serie, SERIE)
        self.assertEqual(antes, (self.ruta.read_bytes(), self.ruta.stat().st_mtime_ns, bajado))
        self.assertEqual(avisos, [bajado])
        with (
            patch.object(bcu, "descargar", side_effect=lambda *args: _descargar(False, *args)) as descarga,
            cache.vigilar_copias() as avisos,
        ):
            self.assertEqual(cache.bcu_serie(MONEDA, MES, HOY, hoy=HOY)[0], SERIE)
        self.assertEqual(descarga.call_count, 1)
        self.assertEqual(avisos, [])
        self.assertGreater(self.ruta.stat().st_mtime_ns, antes[1])

    def test_falla_publicando_vacio_se_limpia_y_proximo_pedido_se_recupera(self):
        with (
            patch.object(bcu, "descargar", side_effect=lambda *args: _descargar(True, *args)),
            patch.object(cache.os, "replace", side_effect=PermissionError("simulado")) as reemplazo,
            patch.object(cache.time, "sleep"),
        ):
            with self.assertRaisesRegex(PermissionError, "simulado"):
                cache.bcu_serie(MONEDA, MES, HOY, hoy=HOY)
        self.assertEqual(reemplazo.call_count, 6)
        self.assertEqual(list(self.ruta.parent.iterdir()), [])
        with patch.object(bcu, "descargar", side_effect=lambda *args: _descargar(False, *args)):
            self.assertEqual(cache.bcu_serie(MONEDA, MES, HOY, hoy=HOY)[0], SERIE)

    def test_vacio_vencido_se_recupera_de_error_de_red(self):
        with patch.object(bcu, "descargar", side_effect=lambda *args: _descargar(True, *args)):
            self.assertEqual(cache.bcu_serie(MONEDA, MES, HOY, hoy=HOY)[0], {})
        vacia = self.ruta.with_suffix(".sin-datos.xml")
        vieja = time.time() - 4 * cache.HORA
        os.utime(vacia, (vieja, vieja))
        with patch.object(bcu, "descargar", side_effect=OSError("sin red")), cache.vigilar_copias() as avisos:
            self.assertEqual(cache.bcu_serie(MONEDA, MES, HOY, hoy=HOY), ({}, cache.sello(vacia)))
        self.assertEqual(avisos, [cache.sello(vacia)])
        with patch.object(bcu, "descargar", side_effect=lambda *args: _descargar(False, *args)):
            self.assertEqual(cache.bcu_serie(MONEDA, MES, HOY, hoy=HOY)[0], SERIE)

    def test_vacio_temporal_no_prioriza_copia_corrupta_ni_impide_recuperacion(self):
        self.ruta.parent.mkdir(parents=True)
        self.ruta.write_text("no es XML", encoding="utf-8")
        vieja = time.time() - 4 * cache.HORA
        os.utime(self.ruta, (vieja, vieja))
        with patch.object(bcu, "descargar", side_effect=lambda *args: _descargar(True, *args)) as descarga:
            self.assertEqual(cache.bcu_serie(MONEDA, MES, HOY, hoy=HOY)[0], {})
            self.assertEqual(cache.bcu_serie(MONEDA, MES, HOY, hoy=HOY)[0], {})
            self.assertEqual(descarga.call_count, 1)
        os.utime(self.ruta.with_suffix(".sin-datos.xml"), (vieja, vieja))
        with patch.object(bcu, "descargar", side_effect=lambda *args: _descargar(False, *args)):
            self.assertEqual(cache.bcu_serie(MONEDA, MES, HOY, hoy=HOY)[0], SERIE)
        self.assertEqual(bcu.leer_crudo(self.ruta, MONEDA), SERIE)

    def test_falla_del_auxiliar_sirve_canonica_publicada_por_otro_escritor(self):
        reemplazar = cache.os.replace
        for vencida in (False, True):
            with self.subTest(vencida=vencida):
                self.ruta.unlink(missing_ok=True)
                publicada = []

                def reemplazar_intercalado(nueva, destino):
                    if not publicada:
                        with patch.object(cache.os, "replace", reemplazar):
                            _publicar_valida(self.ruta)
                        if vencida:
                            vieja = time.time() - 4 * cache.HORA
                            os.utime(self.ruta, (vieja, vieja))
                        publicada.append((self.ruta.read_bytes(), self.ruta.stat().st_mtime_ns, cache.sello(self.ruta)))
                    raise PermissionError("auxiliar no publicable")

                with (
                    patch.object(bcu, "descargar", side_effect=lambda *args: _descargar(True, *args)),
                    patch.object(cache.os, "replace", side_effect=reemplazar_intercalado) as reemplazo,
                    patch.object(cache.time, "sleep"),
                    cache.vigilar_copias() as avisos,
                ):
                    serie, bajado = cache.bcu_serie(MONEDA, MES, HOY, hoy=HOY)

                self.assertEqual(serie, SERIE)
                self.assertEqual(publicada, [(self.ruta.read_bytes(), self.ruta.stat().st_mtime_ns, bajado)])
                self.assertEqual(avisos, [bajado] if vencida else [])
                self.assertEqual(reemplazo.call_count, 6)
                self.assertEqual(list(self.ruta.parent.iterdir()), [self.ruta])

    def test_falla_del_auxiliar_no_se_oculta_con_canonica_ilegible(self):
        self.ruta.parent.mkdir(parents=True)
        self.ruta.write_bytes(b"no es XML")
        vieja = time.time() - 4 * cache.HORA
        os.utime(self.ruta, (vieja, vieja))
        with (
            patch.object(bcu, "descargar", side_effect=lambda *args: _descargar(True, *args)),
            patch.object(cache.os, "replace", side_effect=PermissionError("auxiliar no publicable")) as reemplazo,
            patch.object(cache.time, "sleep"),
            cache.vigilar_copias() as avisos,
        ):
            with self.assertRaisesRegex(PermissionError, "auxiliar no publicable"):
                cache.bcu_serie(MONEDA, MES, HOY, hoy=HOY)
        self.assertEqual(reemplazo.call_count, 6)
        self.assertEqual(avisos, [])
        self.assertEqual(list(self.ruta.parent.iterdir()), [self.ruta])
        self.assertEqual(self.ruta.read_bytes(), b"no es XML")

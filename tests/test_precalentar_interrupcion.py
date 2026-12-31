"""El precalentado interrumpido limpia lo propio, no la caché de otros clientes."""

from __future__ import annotations

import subprocess
import sys
from contextlib import ExitStack
from contextvars import Context

import pytest

from mcp_uruguay import cache


@pytest.mark.parametrize("fuente", ["electoral", "clima", "reserva", "carpeta"])
@pytest.mark.parametrize("modo", ["ctrl-c", "sigterm"])
@pytest.mark.parametrize("opcion", ["--precalentar", "--precalentar-piloto"])
def test_precalentado_interrumpido_no_deja_temporales(tmp_path, monkeypatch, modo, opcion, fuente):
    if modo == "sigterm" and sys.platform == "win32":
        pytest.skip("Windows no entrega SIGTERM a un handler de Python por os.kill")
    monkeypatch.setenv("MCP_URUGUAY_CACHE", str(tmp_path))
    monkeypatch.delenv("MCP_URUGUAY_SNAPSHOT_URL", raising=False)
    otra = tmp_path / ".urbano.csv.otro.nuevo"
    otra.write_bytes(b"bajada ajena")
    ruta = tmp_path / "urbano.csv"
    ruta.write_bytes(b"copia anterior")
    codigo = """
import os
import signal
import sys
from mcp_uruguay import cache, herramientas, precalentar, servidor
from uydatos import catalogo, red

modo = sys.argv.pop(1)
fuente = sys.argv.pop(1)
catalogo.recursos = lambda *_: [{'url': 'https://example.invalid/ppt_tmax_tmin_sg_2026.csv'}]

class Respuesta:
    headers = {'Content-Length': '1000'}
    leido = False

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def read(self, _):
        if not self.leido:
            self.leido = True
            return b'incompleto'
        if modo == 'sigterm':
            os.kill(os.getpid(), signal.SIGTERM)
            raise RuntimeError('SIGTERM no interrumpió')
        raise KeyboardInterrupt

red._abrir = lambda *a, **kw: Respuesta()

def tarea():
    cache.archivo(cache.directorio() / 'urbano.csv',
                  lambda p: red.bajar('https://example.invalid/urbano.csv', p),
                  lambda p: p.read_bytes(), -1)

if fuente == 'clima':
    tarea = herramientas.clima
elif fuente == 'reserva':
    def tarea():
        cerrar = os.close
        def cerrar_e_interrumpir(fd):
            os.close = cerrar
            cerrar(fd)
            respuesta = Respuesta()
            respuesta.leido = True
            respuesta.read(1)
        os.close = cerrar_e_interrumpir
        cache._temporal(cache.directorio() / 'urbano.csv')
elif fuente == 'carpeta':
    def tarea():
        destino = cache.directorio() / 'urbano.csv'
        mkdir = os.mkdir
        def crear_e_interrumpir(*args, **kwargs):
            os.mkdir = mkdir
            mkdir(*args, **kwargs)
            senal = signal.SIGTERM if modo == 'sigterm' else signal.SIGINT
            signal.getsignal(senal)(senal, None)
        os.mkdir = crear_e_interrumpir
        cache._temporal(destino)
precalentar._tareas = precalentar.tareas_piloto = lambda: [(fuente, tarea)]
servidor.main()
"""
    resultado = subprocess.run([sys.executable, "-c", codigo, modo, fuente, opcion], capture_output=True, timeout=30)
    assert sorted(p for p in tmp_path.rglob("*") if p.is_file() and p.name != ".precalentar.lock") == [otra, ruta]
    assert not list(tmp_path.rglob(".nuevo-precalentar-*"))
    assert ruta.read_bytes() == b"copia anterior"
    assert otra.read_bytes() == b"bajada ajena"
    assert resultado.returncode == (143 if modo == "sigterm" else 130)


def test_el_cierre_de_una_corrida_no_borra_la_reserva_activa_de_otra(tmp_path, monkeypatch):
    monkeypatch.setattr(cache.secrets, "token_hex", lambda _: "aabbccdd")
    destino = tmp_path / "urbano.csv"
    primera = Context()
    alcance = ExitStack()
    primera.run(alcance.enter_context, cache.limpiar_temporales_propios())
    try:
        copia = primera.run(cache._temporal, destino)
        copia.write_bytes(b"publicada")
        copia.replace(destino)
        with cache.limpiar_temporales_propios():
            otra = cache._temporal(destino)
            otra.write_bytes(b"todavia en curso")
            primera.run(alcance.close)
            assert otra.read_bytes() == b"todavia en curso"
    finally:
        primera.run(alcance.close)
    assert destino.read_bytes() == b"publicada"

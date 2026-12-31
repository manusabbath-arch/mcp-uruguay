"""Recuperación sin depender de que un cierre forzado ejecute un finally."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tarfile
import time

import pytest

from mcp_uruguay import precalentar_recuperacion as recuperacion
from mcp_uruguay import snapshot

_CLI = """
import sys
import time
from mcp_uruguay import cache, precalentar, servidor

modo = sys.argv.pop(1)
def tarea():
    if modo == 'limpio':
        return
    carpeta = cache.directorio() / 'inia'
    carpeta.mkdir(exist_ok=True)
    temporal = cache._temporal(carpeta / 'datos.csv')
    temporal.write_bytes(b'no publicado')
    temporal.with_suffix('.parcial').write_bytes(b'parcial')
    print('RESERVADO', flush=True)
    time.sleep(60)

precalentar._tareas = precalentar.tareas_piloto = lambda: [('prueba', tarea)]
servidor.main()
"""


@pytest.mark.parametrize("opcion", ["--precalentar", "--precalentar-piloto"])
def test_recupera_tras_cierre_forzado_sin_borrar_una_corrida_activa(tmp_path, monkeypatch, opcion):
    monkeypatch.setenv("MCP_URUGUAY_CACHE", str(tmp_path))
    monkeypatch.delenv("MCP_URUGUAY_SNAPSHOT_URL", raising=False)
    canonico = tmp_path / "vigente.csv"
    ajeno = tmp_path / ".vigente.csv.ajeno.parcial"
    legado = tmp_path / ".nuevo-precalentar-ajeno"
    canonico.write_bytes(b"copia valida")
    ajeno.write_bytes(b"otra herramienta")
    legado.mkdir()
    cmd = [sys.executable, "-c", _CLI]
    log = tmp_path / "actividad.log"
    with log.open("wb") as salida, subprocess.Popen([*cmd, "activo", opcion], stdout=salida) as proceso:
        try:
            hasta = time.monotonic() + 20
            while b"RESERVADO" not in log.read_bytes():
                if proceso.poll() is not None or time.monotonic() >= hasta:
                    pytest.fail("el precalentamiento de prueba no llegó a reservar")
                time.sleep(0.02)
            temporales = list((tmp_path / "inia").glob(".nuevo-precalentar-*"))
            assert len(temporales) == 1
            otro_modo = "--precalentar-piloto" if opcion == "--precalentar" else "--precalentar"
            ocupado = subprocess.run([*cmd, "limpio", otro_modo], capture_output=True, timeout=20)
            assert ocupado.returncode == 1 and b"en curso" in ocupado.stderr
            # Otro comando con una raíz que contiene esta caché tiene un bloqueo distinto.
            padre = subprocess.run(
                [*cmd, "limpio", otro_modo],
                env={**os.environ, "MCP_URUGUAY_CACHE": str(tmp_path.parent)},
                capture_output=True,
                timeout=20,
            )
            assert padre.returncode == 0, padre.stderr
            assert len(list(temporales[0].iterdir())) == 2
        finally:
            proceso.kill()
            proceso.wait(timeout=10)
    assert temporales[0].is_dir()
    recuperado = subprocess.run([*cmd, "limpio", opcion], capture_output=True, timeout=20)
    assert recuperado.returncode == 0, recuperado.stderr
    assert not temporales[0].exists()
    assert canonico.read_bytes() == b"copia valida"
    assert ajeno.read_bytes() == b"otra herramienta"
    assert legado.is_dir()


def test_el_candado_no_se_exporta_ni_se_importa_con_forzar(tmp_path):
    base = tmp_path / "cache"
    base.mkdir()
    candado = base / ".precalentar.lock"
    candado.write_bytes(b"original")
    (base / "datos.csv").write_bytes(b"dato")
    destino = tmp_path / "exportado.tar.gz"
    exportado = snapshot.construir(destino, origen=base, conjunto="todo")

    datos = b"reemplazo"
    archivado = tmp_path / "anterior.tar.gz"
    registro = {"archivo": candado.name, "bytes": len(datos), "sha256": hashlib.sha256(datos).hexdigest()}
    with tarfile.open(archivado, "w:gz") as tar:
        snapshot._agnadir(tar, "MANIFIESTO.json", json.dumps({"archivos": [registro]}).encode())
        snapshot._agnadir(tar, f"archivos/{candado.name}", datos)
    estado = candado.stat()
    importado = snapshot.instalar(archivado, destino=base, forzar=True)
    assert exportado["archivos"] == 1
    assert importado["archivos_saltados"] == [candado.name]
    assert candado.stat().st_ino == estado.st_ino
    assert candado.read_bytes() == b"original"


def test_un_temporal_retenido_no_impide_recuperar_los_demas(tmp_path, monkeypatch, capsys):
    with recuperacion.recuperar_temporales(tmp_path) as prefijo:
        retenido = tmp_path / f"{prefijo}retenido"
        recuperable = tmp_path / f"{prefijo}recuperable"
        retenido.mkdir()
        recuperable.mkdir()
    borrar = recuperacion.shutil.rmtree

    def borrar_salvo_retenido(ruta):
        if ruta == retenido:
            raise PermissionError("archivo en uso")
        borrar(ruta)

    monkeypatch.setattr(recuperacion.shutil, "rmtree", borrar_salvo_retenido)
    with recuperacion.recuperar_temporales(tmp_path) as mismo:
        assert mismo == prefijo
        assert retenido.is_dir()
        assert not recuperable.exists()
    assert "retenido" in capsys.readouterr().err

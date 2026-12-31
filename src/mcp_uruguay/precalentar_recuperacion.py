"""Exclusión y recuperación de temporales de los dos comandos de precalentado."""

from __future__ import annotations

import contextlib
import errno
import os
import re
import secrets
import shutil
import stat
import sys
from pathlib import Path
from typing import Iterator

from mcp_uruguay.cache import CANDADO_PRECALENTAR


class PrecalentamientoOcupado(Exception):
    pass


@contextlib.contextmanager
def _exclusivo(base: Path) -> Iterator[str]:
    # Nunca se borra el archivo de bloqueo: dos procesos deben abrir el mismo objeto.
    # El SO suelta el bloqueo al cerrar el descriptor, incluso tras matar el proceso.
    with (base / CANDADO_PRECALENTAR).open("a+b") as archivo:
        if os.name == "nt":
            import msvcrt

            # Fuera del contenido: Windows permite bloquear un byte más allá del EOF.
            archivo.seek(4096)

            def tomar():
                msvcrt.locking(archivo.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            def tomar():
                fcntl.flock(archivo.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)

        try:
            tomar()
        except OSError as exc:
            if exc.errno not in (errno.EACCES, errno.EAGAIN):
                raise
            raise PrecalentamientoOcupado("Ya hay un precalentamiento en curso para esta caché.") from exc
        # La identidad persistente no depende de cómo se escribió la ruta ni del dispositivo del SO.
        archivo.seek(0)
        identidad = archivo.read(33)
        if re.fullmatch(rb"[a-f0-9]{32}", identidad) is None:
            identidad = secrets.token_hex(16).encode("ascii")
            archivo.truncate(0)
            archivo.write(identidad)
            archivo.flush()
            os.fsync(archivo.fileno())
        yield identidad.decode("ascii")


def _es_directorio_propio(ruta: Path) -> bool:
    try:
        estado = ruta.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISDIR(estado.st_mode) and not (
        getattr(estado, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


@contextlib.contextmanager
def recuperar_temporales(base: Path) -> Iterator[str]:
    """Solo retira el espacio de nombres que participa en este mismo bloqueo."""
    with _exclusivo(base) as identidad:
        prefijo = f".nuevo-precalentar-v2-{identidad}-"
        patron = re.compile(re.escape(prefijo) + r"[a-z0-9_]+")
        for padre, directorios, _ in os.walk(base):
            for nombre in directorios[:]:
                ruta = Path(padre) / nombre
                if not _es_directorio_propio(ruta):
                    directorios.remove(nombre)
                elif patron.fullmatch(nombre):
                    directorios.remove(nombre)
                    try:
                        shutil.rmtree(ruta)
                    except FileNotFoundError:
                        pass
                    except OSError as exc:
                        print(f"No se pudo retirar el temporal {ruta}: {exc}", file=sys.stderr)
                elif nombre.startswith(".nuevo-"):
                    # Temporal ajeno o de una versión anterior: ni borrarlo ni entrar.
                    directorios.remove(nombre)
        yield prefijo

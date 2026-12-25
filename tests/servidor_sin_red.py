"""El servidor real por stdio, con las fuentes externas falsas y la red cortada.

Lo lanzan los tests E2E como subproceso: todo lo que hay entre el cliente y la fuente es el código de
producción; solo se reemplaza la bajada. Una fuente sin falso falla en vez de salir a internet.
"""

from __future__ import annotations

import socket

from conftest import BcuFalso, SgFalso
from uydatos import bcu, salto_grande

from mcp_uruguay.servidor import main


def _sin_red(*args: object, **kwargs: object) -> None:
    raise OSError("test E2E sin red: falta un falso para esta fuente")


def _exigir_loopback(direccion: object) -> None:
    # En Windows asyncio usa `connect` contra 127.0.0.1 para su canal interno: eso no es la red.
    if not (isinstance(direccion, tuple) and direccion[0] in ("127.0.0.1", "::1")):
        _sin_red()


def cortar_red() -> None:
    """Deja pasar solo el loopback, por `socket.connect` y por `create_connection`."""
    conectar, crear_conexion = socket.socket.connect, socket.create_connection

    def conectar_loopback(self: socket.socket, direccion: object) -> None:
        _exigir_loopback(direccion)
        conectar(self, direccion)

    def crear_conexion_loopback(direccion: object, *args: object, **kwargs: object) -> socket.socket:
        _exigir_loopback(direccion)
        return crear_conexion(direccion, *args, **kwargs)

    socket.socket.connect = conectar_loopback
    socket.create_connection = crear_conexion_loopback


if __name__ == "__main__":
    cortar_red()
    bcu.descargar = BcuFalso()
    salto_grande.descargar_datos = SgFalso()
    main()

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


if __name__ == "__main__":
    socket.socket.connect = _sin_red
    socket.create_connection = _sin_red
    bcu.descargar = BcuFalso()
    salto_grande.descargar_datos = SgFalso()
    main()

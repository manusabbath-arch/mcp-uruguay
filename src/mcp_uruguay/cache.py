"""Caché en disco de lo que se baja de cada fuente.

Lo bajado se guarda tal cual vino, así cada respuesta puede decir **cuándo** se obtuvo el dato.
Dos reglas:

- **Lo cerrado no se vuelve a pedir.** Un mes ya terminado del BCU no cambia.
- **Lo vivo vence.** El mes en curso, la serie del IPC o el CSV de ANCAP se refrescan cuando el
  archivo es más viejo que su `ttl`.

Una descarga que no se puede leer **no queda en la caché**: si quedara, envenenaría todas las
consultas siguientes con el mismo error. Y tampoco **reemplaza a una copia buena**: se baja aparte y
solo se pone en su lugar si se lee. Si no se pudo refrescar y se sirvió la copia anterior, la
respuesta lo dice (`copia_vencida`).

A veces la fuente contesta que ese dato **no existe**. Eso no es un error: si su respuesta lo prueba
(cada fuente sabe con qué bytes se prueba), la copia se guarda aparte, como
`<archivo>.sin-datos.<ext>`, y la consulta sube como `SinDatos`; dentro de su `ttl` no se vuelve a
pedir. Un corte, un plazo vencido, una respuesta mal formada o una búsqueda sin resultados **nunca**
se informan como ausencia.

La hora es siempre la de Uruguay (`ahora()`), no la de la máquina: en un servidor en UTC, entre las
21:00 y la medianoche de Montevideo, «hoy» ya sería mañana.

Directorio: la variable `MCP_URUGUAY_CACHE`, o `~/.cache/mcp-uruguay`.
"""

from __future__ import annotations

import contextlib
import json
import os
import secrets
import shutil
import tempfile
import time
from contextvars import ContextVar
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Iterator, Optional, TypeVar, Union
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from typing_extensions import NotRequired, TypedDict
from uydatos import bcu, procedencia, salto_grande

from mcp_uruguay.contrato_datos import ContratoDatos
from mcp_uruguay.criterios import CriterioUso

T = TypeVar("T")


class CopiaUsada(TypedDict):
    """Una copia del disco que respaldó la respuesta: qué archivo, de cuándo y con qué sha256.

    Es lo que permite verificar un número contra los bytes exactos que leyó el servidor, sin creerle
    nada a la respuesta. `url` va en `None` cuando la dirección la arma la fuente dentro de `uydatos`
    y no llega hasta acá: preferible un hueco a una URL inventada.
    """

    archivo: str
    url: Optional[str]
    sha256: str
    bajado: str
    bytes: int


class BloqueProcedencia(TypedDict):
    """Un bloque del contrato de procedencia (`mcp_uruguay.contrato`): una fuente de la respuesta.

    Un campo que no se conoce va en `None` y su motivo en `faltantes`. Cuando el bloque describe una
    copia del disco, trae además los campos de `CopiaUsada`, que ya recibían los clientes.
    """

    fuente: str
    # Con `detalle="minimo"` las claves en null y un `faltantes` vacío no se emiten (#97).
    url: NotRequired[Optional[str]]
    periodo: NotRequired[Optional[str]]
    publicado: NotRequired[Optional[str]]
    descargado: NotRequired[Optional[str]]
    licencia: NotRequired[Optional[str]]
    faltantes: NotRequired[dict[str, str]]
    archivo: NotRequired[str]
    sha256: NotRequired[str]
    bajado: NotRequired[Optional[str]]
    bytes: NotRequired[int]
    # Completo: un dict por archivo. Mínimo: los nombres, o el patrón si son más de 10 (`contrato._manifiesto`).
    archivos: NotRequired[Union[list[dict[str, Any]], list[str], dict[str, Any]]]


class Procedencia(TypedDict, total=False):
    """Lo que el servidor agrega a la respuesta: de dónde sale cada dato, en la forma de `contrato`.

    Va en la salida y no en las definiciones de las herramientas: el trinquete de
    `tests/test_presupuesto_herramientas.py` no se mueve. Los tipos de respuesta de las herramientas
    heredan de acá, porque el SDK descarta las claves que el esquema declarado no tiene.
    """

    procedencia: list[BloqueProcedencia]
    # Criterios de uso que aplican a esta llamada (`mcp_uruguay.criterios`). Se declara para que la forma
    # quede escrita en el tipo; solo los esquemas de las herramientas que tienen alguno la publican: ver
    # `_publicar_criterios` en `servidor.py`.
    criterios: list[CriterioUso]
    # Contrato de datos v1.0 (`mcp_uruguay.contrato_datos`, `CONTRATO.md`): qué es cada número, por serie.
    # Lo publican las herramientas del remoto: ver `_publicar_contrato_datos` en `servidor.py`.
    contrato_datos: ContratoDatos


class SinDatos(ValueError):
    """La fuente respondió y su respuesta **prueba** que ese dato no existe.

    No es un error de red, ni una copia ilegible, ni una respuesta mal formada: es una ausencia
    declarada por la fuente y se cita como tal. Hereda de `ValueError` porque el mensaje ya está
    escrito para quien llama. `motivo` es el texto de la fuente y `bajado` el sello de la copia que
    lo prueba (`""` si no quedó ninguna).
    """

    def __init__(self, motivo: str, *, bajado: str = "") -> None:
        super().__init__(motivo)
        self.motivo = motivo
        self.bajado = bajado


HORA = 3600
DIA = 24 * HORA


def directorio() -> Path:
    base = os.environ.get("MCP_URUGUAY_CACHE")
    d = Path(base) if base else Path.home() / ".cache" / "mcp-uruguay"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _zona() -> timezone | ZoneInfo:
    """Montevideo. Uruguay no tiene horario de verano desde 2015: si la máquina no trae la base de
    zonas horarias (Windows sin `tzdata`), UTC-3 fijo es la misma hora."""
    try:
        return ZoneInfo("America/Montevideo")
    except (ZoneInfoNotFoundError, ValueError):
        return timezone(timedelta(hours=-3), "America/Montevideo")


def ahora() -> datetime:
    """El instante actual en Uruguay, con su desplazamiento. Lo único que dice qué hora es."""
    return datetime.fromtimestamp(time.time(), tz=_zona())


def hoy() -> date:
    """La fecha de hoy en Uruguay, no la de la máquina."""
    return ahora().date()


def _sello_de(instante: float) -> str:
    """Un instante en ISO 8601 con el desplazamiento de Uruguay (`-03:00`)."""
    return datetime.fromtimestamp(instante, tz=_zona()).isoformat(timespec="minutes")


def sello(ruta: Path) -> str:
    """Cuándo se bajó el archivo, en ISO 8601 con el desplazamiento de Uruguay (`-03:00`)."""
    return _sello_de(ruta.stat().st_mtime)


# Las copias vencidas que se sirvieron durante una llamada: el servidor las pone en la respuesta.
_vencidas: ContextVar[list[str] | None] = ContextVar("copias_vencidas", default=None)


@contextlib.contextmanager
def vigilar_copias() -> Iterator[list[str]]:
    """Anota, durante una llamada, los sellos de las copias vencidas que se sirvieron."""
    lista: list[str] = []
    marca = _vencidas.set(lista)
    try:
        yield lista
    finally:
        _vencidas.reset(marca)


def _servida_vencida(ruta: Path) -> None:
    lista = _vencidas.get()
    if lista is not None and ruta.exists():
        lista.append(sello(ruta))


# Las copias del disco que se leyeron durante una llamada: el servidor las pone en la respuesta.
_leidas: ContextVar[Optional[list[CopiaUsada]]] = ContextVar("copias_leidas", default=None)


@contextlib.contextmanager
def vigilar_procedencia() -> Iterator[list[CopiaUsada]]:
    """Anota, durante una llamada, cada copia que se leyó y su sha256.

    El sha256 se calcula solo si alguien está escuchando: fuera de una herramienta (scripts, tests)
    nadie paga el hash de un CSV de 122 MB.
    """
    lista: list[CopiaUsada] = []
    marca = _leidas.set(lista)
    try:
        yield lista
    finally:
        _leidas.reset(marca)


# Los sha256 ya calculados, por (camino, mtime y tamaño): rehacer el de un CSV de 122 MB en cada
# llamada costaba 430 ms (medido); con esto, la segunda llamada no lo paga. Un archivo reemplazado
# cambia de mtime.
_hashes: dict[tuple[str, int, int], str] = {}


def _sha256(ruta: Path) -> str:
    """El sha256 de la copia, recordado mientras el archivo no cambie."""
    estado = ruta.stat()
    clave = (str(ruta), estado.st_mtime_ns, estado.st_size)
    if clave not in _hashes:
        if len(_hashes) > 512:  # un servidor remoto vive meses: el recordado no crece sin techo
            _hashes.clear()
        _hashes[clave] = procedencia.sha256(ruta)
    return _hashes[clave]


def _identidad(ruta: Path) -> Optional[tuple[int, int]]:
    """(mtime, tamaño) de la copia: lo que dice si es la misma que se acaba de leer.

    `None` si el archivo no está: otro proceso lo está reemplazando o lo borró.
    """
    try:
        estado = ruta.stat()
    except FileNotFoundError:
        return None
    return estado.st_mtime_ns, estado.st_size


def _medida(ruta: Path) -> Optional[dict]:
    """sha256, sello y tamaño de `ruta`, o `None` si nadie escucha o la copia ya no está.

    El tamaño y la fecha salen de un solo `stat`; el sha256, del memo de `_sha256`.
    """
    if _leidas.get() is None:
        return None
    try:
        estado = ruta.stat()
    except FileNotFoundError:
        return None
    return {
        "sha256": _sha256(ruta),
        "bajado": _sello_de(estado.st_mtime),
        "bytes": estado.st_size,
    }


def _anotar(ruta: Path, url: Optional[str], medida: Optional[dict]) -> None:
    """Agrega la copia medida a la lista de la llamada con el nombre de `ruta`, una sola vez."""
    lista = _leidas.get()
    if lista is None or medida is None:
        return
    nombre = _nombre(ruta)
    if any(c["archivo"] == nombre for c in lista):
        return
    lista.append({"archivo": nombre, "url": url, **medida})


def anotar_lectura(ruta: Path, url: Optional[str] = None) -> None:
    """Registra la copia `ruta` como respaldo de la respuesta en curso, una sola vez.

    `url` es la dirección de la que salió el archivo, si la herramienta la conoce: las fuentes que
    arman su URL dentro de `uydatos` la dejan en `None`.

    No compara identidades: la llaman las herramientas que ya leyeron el archivo y solo necesitan su
    huella. Entre esa lectura y este hash otro proceso puede publicar una copia nueva; quien quiera
    cerrar esa ventana tiene que leer con `_leer_anotando`, que sí compara.
    """
    _anotar(ruta, url, _medida(ruta))


def _nombre(ruta: Path) -> str:
    """El camino relativo a la caché: en modo remoto, la ruta completa expondría el usuario del
    servidor a cualquiera de internet."""
    try:
        return str(ruta.relative_to(directorio())).replace("\\", "/")
    except ValueError:
        return ruta.name


def _reintentando(accion: Callable[[], T]) -> T:
    """Corre `accion` y, si Windows dice `PermissionError` (otro hilo o proceso está reemplazando el
    archivo justo ahora), reintenta unas veces antes de dejar subir el error."""
    for intento in range(6):
        try:
            return accion()
        except PermissionError:
            if intento == 5:
                raise
            time.sleep(0.05 * (intento + 1))
    raise AssertionError("inalcanzable")


def _poner_en_su_lugar(nueva: Path, ruta: Path) -> bool:
    """`os.replace` con reintentos: en Windows falla con `PermissionError` si otro hilo o proceso
    tiene abierta la copia justo ahora (dos clientes MCP comparten la caché).

    Devuelve `True` si publicó la copia nueva. Si se rindió y ya hay una copia en el destino,
    devuelve `False` y no toca nada: esa copia puede no ser la misma descarga (dos bajadas de la
    misma URL no traen necesariamente los mismos bytes), así que el llamador decide qué servir. Solo
    deja subir `PermissionError` si no hay ninguna copia, porque ahí no hay nada que servir.
    """
    for intento in range(6):
        try:
            os.replace(nueva, ruta)
            return True
        except PermissionError:
            if intento == 5:
                if ruta.exists():
                    return False
                raise
            time.sleep(0.05 * (intento + 1))
    raise AssertionError("inalcanzable")


def _leer_anotando(ruta: Path, leer: Callable[[Path], T], url: Optional[str] = None) -> T:
    """Lee `ruta` y anota la copia, solo si es la misma que sustentó la lectura.

    Otro proceso que comparte la caché publica con `os.replace` en cualquier momento. Si el reemplazo
    cae entre `leer` y el hash, el sha256 publicado describe el archivo nuevo y la respuesta se armó
    con el anterior: dos copias distintas contadas como una. Por eso se compara la identidad de la
    copia (mtime y tamaño) antes de leer y después de hashear; si cambió, se vuelve a leer.

    Si aun así no hay dos lecturas estables, el dato sale **sin** anotar: un bloque sin `sha256` se
    nota, un hash que no corresponde a los bytes servidos no. Sin nadie escuchando la procedencia no
    se paga el hash ni se comparan identidades.
    """
    if _leidas.get() is None:
        return _reintentando(lambda: leer(ruta))
    for _ in range(4):
        antes = _identidad(ruta)
        dato = _reintentando(lambda: leer(ruta))
        medida = _medida(ruta)
        if medida is not None and _identidad(ruta) == antes:
            _anotar(ruta, url, medida)
            return dato
    return dato


_Reserva = Callable[[], contextlib.AbstractContextManager[None]]
_temporales_propios: ContextVar[tuple[contextlib.ExitStack, dict[Path, Path], _Reserva, str] | None] = ContextVar(
    "temporales_propios", default=None
)


@contextlib.contextmanager
def limpiar_temporales_propios(
    reserva: _Reserva = contextlib.nullcontext, *, prefijo: str = ".nuevo-precalentar-"
) -> Iterator[None]:
    """Aísla la escritura temporal de esta corrida sin barrer la caché de otros clientes."""
    with contextlib.ExitStack() as limpieza:
        token = _temporales_propios.set((limpieza, {}, reserva, prefijo))
        try:
            yield
        finally:
            _temporales_propios.reset(token)
            with reserva():
                limpieza.close()


def carpeta_temporal_propia(carpeta: Path) -> Path:
    """Durante el precalentado, prepara en un directorio privado del mismo sistema de archivos."""
    propios = _temporales_propios.get()
    if propios is None:
        return carpeta
    limpieza, carpetas, reserva, prefijo = propios
    if carpeta not in carpetas:
        with reserva():
            propia = limpieza.enter_context(tempfile.TemporaryDirectory(prefix=prefijo, dir=carpeta))
            carpetas[carpeta] = Path(propia)
    return carpetas[carpeta]


def _temporal(ruta: Path) -> Path:
    """Un temporal propio de esta bajada, junto a `ruta`.

    Dos clientes MCP comparten `~/.cache/mcp-uruguay`: con un nombre fijo (`<archivo>.nuevo`) dos
    bajadas del mismo archivo escribían el mismo temporal y una publicaba la copia a medio escribir
    de la otra. El sufijo `.nuevo` se mantiene porque `diagnostico` ignora esas copias: son
    descargas en curso, no datos. El archivo se crea con `O_EXCL` y los permisos de siempre
    (`0o666` menos el `umask`), que es lo que dejaba `write_bytes`.
    """
    carpeta = carpeta_temporal_propia(ruta.parent)
    for _ in range(10):
        nombre = carpeta / f".{ruta.name}.{secrets.token_hex(4)}.nuevo"
        try:
            os.close(os.open(nombre, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o666))
        except FileExistsError:
            continue
        return nombre
    raise FileExistsError(f"no se pudo crear un temporal único para {ruta}")


CANDADO_PRECALENTAR = ".precalentar.lock"


def es_temporal(relativa: Path) -> bool:
    """¿Es un temporal o un archivo de coordinación, en vez de datos utilizables?"""
    return any(
        parte.endswith(".nuevo") or parte.startswith(".nuevo-") or parte.rstrip(" .").casefold() == CANDADO_PRECALENTAR
        for parte in relativa.parts
    )


def vencido(ruta: Path, ttl: float) -> bool:
    """Si hay que volver a bajar: falta la copia, o su mtime pasó del `ttl`.

    Un solo `stat`: entre mirar si existe y leer su fecha, otra purga o otro proceso que comparte
    la caché puede borrarla. Que desaparezca durante la inspección cuenta como vencida, no como
    error que tumbe la consulta.
    """
    try:
        return time.time() - ruta.stat().st_mtime > ttl
    except FileNotFoundError:
        return True


def _ruta_negativa(ruta: Path) -> Path:
    """La copia de una ausencia probada: `<archivo>.sin-datos.<ext>`, junto a la canónica.

    Es la misma forma que usa el BCU para el vacío del mes en curso, y por la misma razón: una
    ausencia **nunca** se pone encima de los datos.
    """
    return ruta.with_suffix(f".sin-datos{ruta.suffix}")


def _motivo_de_ausencia(ausencia: Optional[Callable[[Path], Optional[str]]], copia: Path) -> Optional[str]:
    """El motivo que prueban los bytes de `copia`, o `None` si no prueban nada.

    Un clasificador que levanta se comporta como si no hubiera: una ausencia inventada por un
    clasificador roto es peor que un error.
    """
    if ausencia is None:
        return None
    try:
        return ausencia(copia) or None
    except Exception:
        return None


def archivo(
    ruta: Path,
    bajar: Callable[[Path], object],
    leer: Callable[[Path], T],
    ttl: float,
    *,
    url: Optional[str] = None,
    ausencia: Optional[Callable[[Path], Optional[str]]] = None,
) -> tuple[T, Path]:
    """Devuelve `(leer(ruta), ruta)`, bajando antes si falta o venció.

    Si la descarga nueva no se puede leer, se descarta y se vuelve a la copia anterior si la
    había. Sin copia anterior, el error sube.

    `ausencia` es opcional y decide **solo** sobre la copia recién bajada: devuelve el motivo
    cuando sus bytes prueban que ese dato no existe (la forma exacta de probarlo la conoce cada
    fuente). Sin motivo, o sin `ausencia`, todo sigue igual. Tres estados, entonces:

    - **copia servida**: el retorno normal, con la copia anotada en `procedencia`.
    - **ausencia probada**: se guarda **aparte** (`<archivo>.sin-datos.<ext>`, como el vacío del
      mes en curso del BCU: nunca encima de los datos) y sube `SinDatos`. Dentro del `ttl` no se
      vuelve a pedir; una fuente que después publica el dato lo reemplaza.
    - **sin copia**: una bajada que falla, un clasificador que no reconoce nada o una respuesta
      mal formada suben como siempre. Una caída **nunca** se informa como ausencia.

    La copia que se sirve queda anotada como respaldo de la respuesta en curso (su sha256), con `url`
    si la herramienta la conoce. El sha256 es siempre el de los bytes que sustentaron el dato: se
    calcula sobre la descarga **antes** de publicarla, y si el reemplazo se rinde (otro proceso ganó
    el archivo) se sirve y se anota la copia que quedó en disco, no la que se bajó.
    """
    ruta.parent.mkdir(parents=True, exist_ok=True)
    negativa = _ruta_negativa(ruta)
    if vencido(ruta, ttl):
        # Una ausencia ya probada no se vuelve a pedir dentro de su `ttl`, y solo se consulta cuando
        # no hay ninguna copia: los datos que ya tenemos no se pisan con una página.
        if ausencia is not None and not ruta.exists() and not vencido(negativa, ttl):
            motivo = _motivo_de_ausencia(ausencia, negativa)
            if motivo is not None:
                _anotar(negativa, url, _medida(negativa))
                raise SinDatos(motivo, bajado=sello(negativa))
        nueva = _temporal(ruta)
        try:
            bajar(nueva)
            motivo = _motivo_de_ausencia(ausencia, nueva)
            if motivo is not None:
                if ruta.exists():
                    # Los datos que ya tenemos no se pisan con una página: se sirve la copia propia,
                    # marcada como vencida. La ausencia se guarda solo si no hay nada que servir.
                    nueva.unlink(missing_ok=True)
                    _servida_vencida(ruta)
                    return _leer_anotando(ruta, leer, url), ruta
                medida = _medida(nueva)  # antes del reemplazo: después, `nueva` ya no existe
                sello_negativa = _sello_de(nueva.stat().st_mtime)
                publicada = _poner_en_su_lugar(nueva, negativa)
                if publicada:
                    _anotar(negativa, url, medida)
                else:  # otro escritor ganó el archivo: no queda temporal ni se cita una copia ajena
                    nueva.unlink(missing_ok=True)
                raise SinDatos(motivo, bajado=sello_negativa if publicada else "")
            dato = leer(nueva)
        except SinDatos:
            raise  # la copia que prueba la ausencia ya quedó guardada aparte: no se borra
        except Exception:
            nueva.unlink(missing_ok=True)
            if ruta.exists():
                _servida_vencida(ruta)
                return _leer_anotando(ruta, leer, url), ruta
            raise
        medida = _medida(nueva)  # antes del reemplazo: después, `nueva` ya no existe
        if _poner_en_su_lugar(nueva, ruta):
            _anotar(ruta, url, medida)
            negativa.unlink(missing_ok=True)  # la ausencia vieja no queda al lado de los datos
            return dato, ruta
        # Se sirve la copia del disco para que dato y procedencia describan los mismos bytes. Si esa
        # copia no se puede leer, queda la descarga propia, sin bloque de disco: el sha256 de `nueva`
        # no corresponde a ningún archivo de la caché.
        try:
            dato = _leer_anotando(ruta, leer, url)
        except Exception:
            pass
        finally:
            nueva.unlink(missing_ok=True)
        return dato, ruta
    return _leer_anotando(ruta, leer, url), ruta


def _meses(desde: date, hasta: date) -> list[date]:
    out, d = [], desde.replace(day=1)
    while d <= hasta:
        out.append(d)
        d = (d + timedelta(days=32)).replace(day=1)
    return out


def _fin_de_mes(mes: date) -> date:
    return (mes.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)


def cerrado_en_disco(ruta: Path, mes: date) -> bool:
    """¿La copia de `mes` se bajó **después** de que el mes terminó?

    Un mes bajado mientras corría tiene solo los días hasta ese momento. Cuando el mes termina, el
    archivo ya existe y parece cerrado, pero está incompleto: hay que volver a pedirlo una vez.
    """
    return ruta.exists() and datetime.fromtimestamp(ruta.stat().st_mtime, tz=_zona()).date() > _fin_de_mes(mes)


def _vigente(ruta: Path, mes: date, hoy: date, ttl_en_curso: float) -> bool:
    """Si la copia de `mes` sirve: cerrada, o del mes en curso y todavía fresca."""
    if not ruta.exists():
        return False
    if (mes.year, mes.month) == (hoy.year, hoy.month):
        return not vencido(ruta, ttl_en_curso)
    return cerrado_en_disco(ruta, mes)


def _copia_mes_bcu(ruta: Path, moneda: int) -> Path:
    """El vacío del mes en curso nunca tiene prioridad sobre cotizaciones legibles."""
    vacia = ruta.with_suffix(".sin-datos.xml")
    if vacia.exists():
        try:
            _reintentando(lambda: bcu.leer_crudo(ruta, moneda))
        except (FileNotFoundError, bcu.BcuInvalido):
            return vacia
    return ruta


def _refrescar_mes_bcu(moneda: int, mes: date, ruta: Path, *, tolera_sin_datos: bool) -> bool:
    """Baja el mes **aparte** y lo pone en `ruta` solo si se lee: nunca se borra la copia buena antes.

    Si la descarga falla o viene ilegible, queda la copia anterior (y la respuesta avisa que está
    vencida); sin copia anterior, el error sube. Cada bajada usa su propia carpeta temporal, así que
    dos procesos que comparten la caché no se pisan el archivo. Devuelve True si la fuente no
    trajo datos; el llamador decide si sirvió efectivamente una copia vencida.
    """
    aparte = Path(tempfile.mkdtemp(prefix=".nuevo-", dir=ruta.parent))
    destino = ruta
    try:
        try:
            bcu.descargar(moneda, f"{mes:%Y-%m}", f"{mes:%Y-%m}", aparte)
            nueva = aparte / ruta.name
            try:
                bcu.leer_crudo(nueva, moneda)
            except bcu.BcuInvalido as e:
                if not (tolera_sin_datos and "sin datos" in str(e)):
                    raise
                # Otro proceso puede publicar datos después de esta lectura. Un vacío
                # se guarda en otra ruta, nunca encima de las cotizaciones.
                try:
                    _reintentando(lambda: bcu.leer_crudo(ruta, moneda))
                except (FileNotFoundError, bcu.BcuInvalido):
                    destino = ruta.with_suffix(".sin-datos.xml")
                else:
                    return True
        except Exception:
            copia = _copia_mes_bcu(ruta, moneda) if tolera_sin_datos else ruta
            if copia.exists():
                _servida_vencida(copia)
                return False
            raise
        try:
            _poner_en_su_lugar(nueva, destino)
        except PermissionError:
            if destino != ruta:
                # Otro escritor pudo publicar cotizaciones mientras fallaba el auxiliar.
                try:
                    _reintentando(lambda: bcu.leer_crudo(ruta, moneda))
                except (FileNotFoundError, bcu.BcuInvalido):
                    pass
                else:
                    return True
            raise
        return destino != ruta
    finally:
        shutil.rmtree(aparte, ignore_errors=True)


def bcu_serie(
    moneda: int, desde: date, hasta: date, hoy: date | None = None, forzar: bool = False
) -> tuple[dict[date, float], str]:
    """La serie diaria de una moneda entre dos fechas, bajando solo los meses que faltan.

    El mes en curso se vuelve a pedir si el archivo tiene más de 3 horas, y un mes bajado mientras
    corría se vuelve a pedir una vez cerrado. Un mes en curso sin publicaciones todavía (el 1.º de
    enero, por ejemplo) no es un error: aporta cero días. `forzar` vuelve a bajar el mes en curso
    aunque la copia esté vigente: sirve para el dato de hoy, que se publica durante la mañana.

    La respuesta es el rango pedido, inclusive en los dos extremos y recortado en «hoy»: el mes en
    curso puede traer en la copia días posteriores a hoy (el BCU los publica con anticipación) y no
    entran en una serie «hasta hoy». El recorte es del resultado, no de la copia: el archivo se lee
    entero y no se trunca ni se vuelve a bajar por el corte.

    `bajado` es el de la copia que **aportó el dato más nuevo** de los servidos, no el de la más
    vieja: con un rango que cruza el fin de mes, citar la copia vieja daba una fecha que no era la
    del archivo del que salió el último valor. Cada copia conserva la suya en `procedencia`.
    """
    hoy = hoy or ahora().date()
    if desde > hoy:
        raise ValueError(f"{desde} es posterior a hoy ({hoy}): el BCU no publica el futuro")
    hasta = min(hasta, hoy)
    carpeta = directorio() / "bcu"
    carpeta.mkdir(parents=True, exist_ok=True)
    serie: dict[date, float] = {}
    sellos_mes: dict[tuple[int, int], str] = {}  # (año, mes) de la copia -> su sello
    for mes in _meses(desde, hasta):
        ruta = carpeta / f"{moneda}_{mes:%Y-%m}.xml"
        en_curso = (mes.year, mes.month) == (hoy.year, hoy.month)
        copia = _copia_mes_bcu(ruta, moneda) if en_curso else ruta
        sin_datos = False
        if (forzar and en_curso) or not _vigente(copia, mes, hoy, 3 * HORA):
            sin_datos = _refrescar_mes_bcu(moneda, mes, ruta, tolera_sin_datos=en_curso)
            if en_curso:
                copia = _copia_mes_bcu(ruta, moneda)
        try:
            valores = _reintentando(lambda: bcu.leer_crudo(copia, moneda))
            serie.update(valores)
        except bcu.BcuInvalido as e:
            if en_curso and "sin datos" in str(e):
                sellos_mes[(mes.year, mes.month)] = sello(copia)
                continue  # no aporta valores: se cita solo si ninguna otra copia aportó
            copia.unlink(missing_ok=True)  # una respuesta mala no se queda en la caché
            raise
        if sin_datos and vencido(copia, 3 * HORA):
            _servida_vencida(copia)
        sellos_mes[(mes.year, mes.month)] = sello(copia)
        anotar_lectura(copia)
    en_rango = {f: v for f, v in serie.items() if desde <= f <= hasta}
    return en_rango, _sello_del_dato_mas_nuevo(en_rango, sellos_mes)


def _sello_del_dato_mas_nuevo(datos: dict[date, object], sellos_mes: dict[tuple[int, int], str]) -> str:
    """El sello de la copia que contiene el dato más nuevo servido.

    No es el sello más reciente: un mes viejo que se vuelve a bajar por un fallo tendría el mtime de
    hoy y pasaría por delante de la copia que aportó el último dato. Sin datos, se cita la copia leída
    más nueva, para no dejar el campo vacío.
    """
    if datos:
        ultima = max(datos)
        if (ultima.year, ultima.month) in sellos_mes:
            return sellos_mes[(ultima.year, ultima.month)]
    return max(sellos_mes.values()) if sellos_mes else ""


def sg_lecturas(estacion: str, desde: date, hasta: date, hoy: date | None = None) -> tuple[list[dict], str]:
    """Las lecturas de una estación de Salto Grande, `desde`..`hasta` inclusive, por mes en disco.

    Cada mes es un pedido (a lo sumo 31 días, el límite del servicio). Un mes cerrado no se vuelve a
    pedir; el mes en curso vence a la media hora. Una respuesta con error no queda en la caché.

    `bajado` es el de la copia que **aportó la lectura más nueva** servida, no el de la más vieja: el
    rango por defecto de `nivel_rio` cruza el fin de mes y citaba la copia del mes anterior. Cada
    copia conserva la suya en `procedencia`.
    """
    hoy = hoy or ahora().date()
    if desde > hoy:
        raise ValueError(f"{desde} es posterior a hoy ({hoy})")
    hasta = min(hasta, hoy)
    carpeta = directorio() / "salto_grande"
    carpeta.mkdir(parents=True, exist_ok=True)
    ini = datetime.combine(desde, datetime.min.time())
    fin = datetime.combine(hasta + timedelta(days=1), datetime.min.time())
    lecturas: list[dict] = []
    sellos_mes: dict[tuple[int, int], str] = {}  # (año, mes) de la copia -> su sello
    for mes in _meses(desde, hasta):
        ruta = carpeta / f"{estacion}_{mes:%Y-%m}.xml"
        if not _vigente(ruta, mes, hoy, 30 * 60):
            nueva = _temporal(ruta)
            try:
                salto_grande.descargar_datos(estacion, mes, _fin_de_mes(mes) + timedelta(days=1), nueva)
                salto_grande.leer_datos(nueva)
            except Exception:
                nueva.unlink(missing_ok=True)
                raise
            _poner_en_su_lugar(nueva, ruta)
        lecturas += _reintentando(lambda: salto_grande.leer_datos(ruta))
        sellos_mes[(mes.year, mes.month)] = sello(ruta)
        anotar_lectura(ruta)
    vistas, unicas = set(), []
    for f in lecturas:  # la medianoche que cierra un mes es también la que abre el siguiente
        if ini <= f["fecha"] < fin and f["fecha"] not in vistas:
            vistas.add(f["fecha"])
            unicas.append(f)
    fechas = {f["fecha"].date(): f for f in unicas}
    return unicas, _sello_del_dato_mas_nuevo(fechas, sellos_mes)


# --- último intento fallido por herramienta, para `estado_fuentes` ------------------------------------

_RUTA_FALLOS = "_fallos.json"
_MAX_FALLOS = 200


def _ruta_fallos() -> Path:
    return directorio() / _RUTA_FALLOS


def registrar_fallo(
    herramienta: str,
    mensaje: str,
    *,
    url: Optional[str] = None,
    codigo_http: Optional[int] = None,
) -> None:
    """Anota un fallo de red para que `estado_fuentes` diga cuándo fue el último intento fallido.

    Es evidencia para diagnosticar, no parte de la respuesta: se guarda en `_fallos.json` dentro
    de la caché, con escritura atómica y mejor esfuerzo. Un fallo al anotar nunca tapa el error
    original.
    """
    try:
        ruta = _ruta_fallos()
        lista: list[dict[str, Any]] = []
        if ruta.exists():
            try:
                cargado = json.loads(ruta.read_text(encoding="utf-8"))
                if isinstance(cargado, list):
                    lista = [x for x in cargado if isinstance(x, dict)]
            except (OSError, ValueError):
                lista = []
        lista.append(
            {
                "herramienta": herramienta,
                "momento": ahora().isoformat(timespec="seconds"),
                "mensaje": mensaje[:300],
                "url": url,
                "codigo_http": codigo_http,
            }
        )
        ruta.parent.mkdir(parents=True, exist_ok=True)
        temporal = _temporal(ruta)
        try:
            temporal.write_text(json.dumps(lista[-_MAX_FALLOS:], ensure_ascii=False), encoding="utf-8")
            _poner_en_su_lugar(temporal, ruta)
        finally:
            temporal.unlink(missing_ok=True)
    except Exception:  # noqa: BLE001 - anotar un fallo no puede tumbar la respuesta de error
        pass


def leer_fallos() -> list[dict[str, Any]]:
    """Los últimos fallos de red anotados, del más viejo al más nuevo. Nunca lanza."""
    try:
        cargado = json.loads(_ruta_fallos().read_text(encoding="utf-8"))
        return [x for x in cargado if isinstance(x, dict)] if isinstance(cargado, list) else []
    except (OSError, ValueError):
        return []

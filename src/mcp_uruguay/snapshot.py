"""Snapshot precomputado de las fuentes pesadas de la caché.

La primera consulta a OSE o INUMET baja decenas de MB y tarda; un snapshot permite distribuir esa copia
ya verificada (tar.gz determinista + sha256) y que otra máquina la instale sin red y sin volver a bajar
lo mismo. El snapshot **no cambia la lógica de datos**: es un empaquetado de archivos de la caché con su
sha256 por archivo y un manifiesto adentro.

Uso:
    python -m mcp_uruguay.snapshot construir snapshot-pesados.tar.gz
    python -m mcp_uruguay.snapshot verificar snapshot-pesados.tar.gz
    python -m mcp_uruguay.snapshot instalar snapshot-pesados.tar.gz

El formato es deliberadamente simple y auditable: un `MANIFIESTO.json` (versión, fecha, esquema y
`archivos: [{archivo, sha256, bytes}]`) y un miembro `archivos/<ruta>` por cada archivo. Al instalar se
verifica el sha256 de cada archivo antes de escribir nada; los archivos que ya existen no se pisan.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import os
import sys
import tarfile
import tempfile
from pathlib import Path
from typing import Any, Optional, Sequence

from mcp_uruguay import SCHEMA_VERSION, __version__, cache

SNAPSHOT_VERSION = 1

#: Qué incluye cada conjunto. `pesados` cubre las fuentes que más pesan y más tardan la primera vez.
CONJUNTOS: dict[str, tuple[str, ...]] = {
    "pesados": ("ose/", "inia/", "inumet/", "inia_grilla/", "ina/"),
    "todo": (),
}


def _sha256(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        for bloque in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloque)
    return h.hexdigest()


def fuentes_del_conjunto(conjunto: str = "pesados") -> tuple[str, ...]:
    """Nombres de fuente (carpeta de la caché) que componen el conjunto."""
    if conjunto not in CONJUNTOS:
        raise ValueError(f"conjunto {conjunto!r}: se espera {', '.join(CONJUNTOS)}")
    return tuple(p.rstrip("/") for p in CONJUNTOS[conjunto])


def es_fuente_del_conjunto(fuente: Optional[str], conjunto: str = "pesados") -> bool:
    """Si el nombre de fuente compone el conjunto; incluido «todo» sin prefijos."""
    prefijos = fuentes_del_conjunto(conjunto)
    if not prefijos:
        return fuente is not None
    return bool(fuente) and fuente.rstrip("/") in prefijos


def _candidatos(base: Path, conjunto: str) -> list[tuple[str, Path]]:
    if conjunto not in CONJUNTOS:
        raise ValueError(f"conjunto {conjunto!r}: se espera {', '.join(CONJUNTOS)}")
    prefijos = CONJUNTOS[conjunto]
    elegidos: list[tuple[str, Path]] = []
    for ruta in base.rglob("*"):
        if not ruta.is_file():
            continue
        relativa = ruta.relative_to(base)
        if cache.es_temporal(relativa) or relativa.name in ("_fallos.json",):
            continue
        nombre = str(relativa).replace("\\", "/")
        if prefijos and not any(nombre == p.rstrip("/") or nombre.startswith(p) for p in prefijos):
            continue
        elegidos.append((nombre, ruta))
    return sorted(elegidos)


def _agnadir(tar: tarfile.TarFile, nombre: str, datos: bytes, modo: int = 0o644) -> None:
    info = tarfile.TarInfo(name=nombre)
    info.size = len(datos)
    info.mtime = 0
    info.mode = modo
    info.uid = 0
    info.gid = 0
    info.uname = ""
    info.gname = ""
    tar.addfile(info, io.BytesIO(datos))


def construir(
    destino: str | os.PathLike[str],
    *,
    conjunto: str = "pesados",
    origen: Optional[str | os.PathLike[str]] = None,
    fecha: Optional[str] = None,
) -> dict[str, Any]:
    """Empaqueta los archivos del conjunto en un tar.gz determinista y deja su `.sha256` al lado."""
    base = Path(origen) if origen else cache.directorio()
    destino = Path(destino)
    if not base.is_dir():
        raise ValueError(f"origen {base}: no existe")
    elegidos = _candidatos(base, conjunto)
    if not elegidos:
        raise ValueError(f"no hay archivos del conjunto {conjunto!r} en {base}")
    manifiesto = {
        "snapshot_version": SNAPSHOT_VERSION,
        "schema_version": SCHEMA_VERSION,
        "servidor": __version__,
        "conjunto": conjunto,
        "fecha": fecha or cache.ahora().isoformat(timespec="seconds"),
        "archivos": [
            {"archivo": nombre, "sha256": _sha256(ruta), "bytes": ruta.stat().st_size} for nombre, ruta in elegidos
        ],
    }
    crudo = io.BytesIO()
    with tarfile.open(fileobj=crudo, mode="w") as tar:
        _agnadir(tar, "MANIFIESTO.json", json.dumps(manifiesto, ensure_ascii=False, indent=2).encode("utf-8"))
        for nombre, ruta in elegidos:
            datos = ruta.read_bytes()
            _agnadir(tar, f"archivos/{nombre}", datos)
    comprimido = gzip.compress(crudo.getvalue(), compresslevel=9, mtime=0)
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_name(f".{destino.name}.nuevo")
    temporal.write_bytes(comprimido)
    os.replace(temporal, destino)
    huella = hashlib.sha256(comprimido).hexdigest()
    destino.with_name(destino.name + ".sha256").write_text(f"{huella}  {destino.name}\n", encoding="utf-8")
    return {
        "archivo": str(destino),
        "sha256": huella,
        "bytes": len(comprimido),
        "conjunto": conjunto,
        "fecha": manifiesto["fecha"],
        "archivos": len(elegidos),
        "bytes_sin_comprimir": sum(a["bytes"] for a in manifiesto["archivos"]),
    }


def _leer(archivo: Path) -> tuple[dict[str, Any], tarfile.TarFile, bytes]:
    datos = archivo.read_bytes()
    tar = tarfile.open(fileobj=io.BytesIO(datos), mode="r:gz")
    miembro = tar.getmember("MANIFIESTO.json")
    manifiesto = json.loads(tar.extractfile(miembro).read().decode("utf-8"))  # type: ignore[union-attr]
    if not isinstance(manifiesto, dict) or "archivos" not in manifiesto:
        raise ValueError(f"{archivo}: el MANIFIESTO.json no tiene `archivos`")
    return manifiesto, tar, datos


def _nombre_seguro(nombre: str) -> str:
    ruta = Path(nombre)
    if ruta.is_absolute() or ".." in ruta.parts or nombre.startswith(("/", "\\")):
        raise ValueError(f"nombre de archivo inseguro en el snapshot: {nombre!r}")
    return nombre.replace("\\", "/")


def verificar(archivo: str | os.PathLike[str], sha_esperado: Optional[str] = None) -> dict[str, Any]:
    """Verifica el sha256 del tar.gz (si está el `.sha256`) y el de cada archivo contra el manifiesto."""
    archivo = Path(archivo)
    if not archivo.is_file():
        raise ValueError(f"{archivo}: no existe")
    datos = archivo.read_bytes()
    huella = hashlib.sha256(datos).hexdigest()
    lada = archivo.with_name(archivo.name + ".sha256")
    esperado = sha_esperado
    if esperado is None and lada.exists():
        esperado = lada.read_text(encoding="utf-8").split()[0]
    if esperado is not None and esperado != huella:
        raise ValueError(f"{archivo.name}: sha256 {huella} no coincide con el esperado {esperado}")
    manifiesto, tar, _ = _leer(archivo)
    errores: list[str] = []
    for item in manifiesto["archivos"]:
        nombre = _nombre_seguro(str(item.get("archivo")))
        try:
            miembro = tar.getmember(f"archivos/{nombre}")
        except KeyError:
            errores.append(f"falta {nombre}")
            continue
        contenido = tar.extractfile(miembro).read()  # type: ignore[union-attr]
        if hashlib.sha256(contenido).hexdigest() != item.get("sha256"):
            errores.append(f"sha256 distinto: {nombre}")
        elif len(contenido) != item.get("bytes"):
            errores.append(f"tamaño distinto: {nombre}")
    if errores:
        raise ValueError(f"{archivo.name}: {len(errores)} archivos no coinciden con el manifiesto: {errores[:5]}")
    return {
        "archivo": str(archivo),
        "sha256": huella,
        "snapshot_version": manifiesto.get("snapshot_version"),
        "schema_version": manifiesto.get("schema_version"),
        "conjunto": manifiesto.get("conjunto"),
        "fecha": manifiesto.get("fecha"),
        "archivos": len(manifiesto["archivos"]),
        "bytes_sin_comprimir": sum(int(a.get("bytes") or 0) for a in manifiesto["archivos"]),
        "verificado": True,
    }


def instalar(
    archivo: str | os.PathLike[str],
    *,
    destino: Optional[str | os.PathLike[str]] = None,
    forzar: bool = False,
    sha_esperado: Optional[str] = None,
) -> dict[str, Any]:
    """Instala un snapshot en la caché: verifica todo antes de escribir y no pisa copias existentes."""
    resumen = verificar(archivo, sha_esperado)
    manifiesto, tar, _ = _leer(Path(archivo))
    base = Path(destino) if destino else cache.directorio()
    base.mkdir(parents=True, exist_ok=True)
    instalados: list[str] = []
    saltados: list[str] = []
    bytes_escritos = 0
    for item in manifiesto["archivos"]:
        nombre = _nombre_seguro(str(item.get("archivo")))
        ruta = base / nombre
        contenido = tar.extractfile(tar.getmember(f"archivos/{nombre}")).read()  # type: ignore[union-attr]
        if ruta.exists() and not forzar:
            # Una copia existente puede ser más nueva que el snapshot: no se pisa por defecto.
            saltados.append(nombre)
            continue
        ruta.parent.mkdir(parents=True, exist_ok=True)
        temporal = ruta.with_name(f".{ruta.name}.{os.getpid()}.snapshot")
        temporal.write_bytes(contenido)
        os.replace(temporal, ruta)
        instalados.append(nombre)
        bytes_escritos += len(contenido)
    return {
        **resumen,
        "destino": str(base),
        "instalados": len(instalados),
        "saltados": len(saltados),
        "archivos_instalados": instalados,
        "archivos_saltados": saltados,
        "bytes_escritos": bytes_escritos,
    }


def descargar(
    url: str,
    destino: str | os.PathLike[str],
    *,
    sha_esperado: Optional[str] = None,
    timeout: int = 60,
) -> dict[str, Any]:
    """Baja un snapshot por HTTP, verifica su sha256 si se conoce y lo deja en `destino`."""
    from uydatos import red

    datos = red.pedir(url, timeout=timeout)
    huella = hashlib.sha256(datos).hexdigest()
    if sha_esperado and huella != sha_esperado:
        raise ValueError(f"snapshot: sha256 {huella} no coincide con el esperado {sha_esperado}")
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_name(f".{destino.name}.nuevo")
    temporal.write_bytes(datos)
    os.replace(temporal, destino)
    destino.with_name(destino.name + ".sha256").write_text(f"{huella}  {destino.name}\n", encoding="utf-8")
    return {"archivo": str(destino), "sha256": huella, "bytes": len(datos)}


def instalar_desde_url(
    url: str,
    *,
    cache_destino: Optional[str | os.PathLike[str]] = None,
    sha_esperado: Optional[str] = None,
    timeout: int = 60,
    forzar: bool = False,
) -> dict[str, Any]:
    """Descarga, verifica e instala en la caché; el archivo temporal no queda en la caché."""
    with tempfile.TemporaryDirectory() as tmp:
        archivo = Path(tmp) / "snapshot.tar.gz"
        descargar(url, archivo, sha_esperado=sha_esperado, timeout=timeout)
        return instalar(archivo, destino=cache_destino, forzar=forzar)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m mcp_uruguay.snapshot", description=(__doc__ or "").splitlines()[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    c = sub.add_parser("construir", help="empaqueta la caché en un tar.gz determinista")
    c.add_argument("destino")
    c.add_argument("--conjunto", default="pesados", choices=sorted(CONJUNTOS))
    c.add_argument("--origen", default="")
    c.add_argument("--fecha", default="")
    v = sub.add_parser("verificar", help="verifica el sha256 y cada archivo del manifiesto")
    v.add_argument("archivo")
    v.add_argument("--sha256", default="")
    i = sub.add_parser("instalar", help="verifica e instala el snapshot en la caché")
    i.add_argument("archivo")
    i.add_argument("--destino", default="")
    i.add_argument("--forzar", action="store_true")
    i.add_argument("--sha256", default="")
    args = ap.parse_args(argv)
    if args.orden == "construir":
        resultado = construir(
            args.destino, conjunto=args.conjunto, origen=args.origen or None, fecha=args.fecha or None
        )
    elif args.orden == "verificar":
        resultado = verificar(args.archivo, args.sha256 or None)
    else:
        resultado = instalar(
            args.archivo, destino=args.destino or None, forzar=args.forzar, sha_esperado=args.sha256 or None
        )
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""El anclaje de las fuentes: cada cita literal tiene que estar en el documento guardado.

La evaluación confirmaba cada cifra contra la página viva. Con el anclaje, la comprobación
es offline: el documento está guardado en `evals/fuentes/`, con su sha256 en el caso, y el
literal de la cita tiene que aparecer en el texto de ese archivo. Si el documento cambia,
o la cita se edita sin tocar el archivo, el test falla.

Nada de esto sale a internet: los documentos son los del repo.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "evals"))
import anclajes  # noqa: E402

BANCOS = [anclajes.PREGUNTAS, anclajes.OBSERVATORIO]


def casos_de(banco: Path) -> list[dict]:
    return json.loads(banco.read_text(encoding="utf-8"))["preguntas"]


@pytest.fixture(params=BANCOS, ids=lambda b: b.name)
def banco(request) -> Path:
    return request.param


def test_todos_los_casos_con_cita_tienen_anclaje(banco):
    """Ninguna cita se queda sin ancla: o se ancla a un documento, o se dice por qué no."""
    sin_ancla = [c["id"] for c in casos_de(banco) if "anclaje" not in c.get("fuente", {})]
    assert not sin_ancla, f"casos sin anclaje: {sin_ancla}"


def test_todos_los_anclajes_estan_bien(banco):
    """El ancla anclada tiene su documento, su hash correcto y su literal en el texto."""
    rotos = [f"{e['donde']}: {e['detalle']}" for e in anclajes.verificar([banco]) if e["detalle"] != "ok"]
    assert not rotos, "anclajes rotos:\n" + "\n".join(rotos)


def test_el_sha256_anotado_es_el_del_archivo(banco):
    """El hash del caso tiene que ser el del archivo guardado: es lo que ata la cita."""
    for caso in casos_de(banco):
        for _, anclaje in anclajes.anclajes_de(caso):
            if anclaje.get("estado") != "anclada":
                continue
            cuerpo = (RAIZ / anclaje["archivo"]).read_bytes()
            assert anclajes.sha256_de(cuerpo) == anclaje["sha256"], caso["id"]


def test_la_cita_literal_esta_en_el_documento(banco):
    """La cita literal se busca dentro del texto del documento y tiene que estar."""
    for caso in casos_de(banco):
        for _, anclaje in anclajes.anclajes_de(caso):
            if anclaje.get("estado") != "anclada":
                continue
            ruta = RAIZ / anclaje["archivo"]
            texto = anclajes.normalizar(anclajes.texto_de(ruta.read_bytes(), ruta.name))
            assert anclajes.normalizar(anclaje["literal"]) in texto, caso["id"]


def test_los_que_no_se_anclan_dicen_por_que(banco):
    """Un anclaje pendiente o sin documento tiene que decir por qué: si no, es un hueco."""
    for caso in casos_de(banco):
        for _, anclaje in anclajes.anclajes_de(caso):
            if anclaje.get("estado") == "anclada":
                continue
            assert anclaje.get("motivo"), f"{caso['id']}: {anclaje.get('estado')} sin motivo"


def test_las_fuentes_estan_dentro_del_repo():
    """Una ancla no puede apuntar a un archivo de afuera: el hash dejaría de ser verificable."""
    for banco in BANCOS:
        for caso in casos_de(banco):
            for _, anclaje in anclajes.anclajes_de(caso):
                if anclaje.get("estado") != "anclada":
                    continue
                assert (RAIZ / anclaje["archivo"]).is_file(), caso["id"]
                assert anclaje["archivo"].startswith("evals/fuentes/"), caso["id"]


def test_los_anchos_de_los_casos_que_se_pueden_anchor_estan_anclados():
    """Un caso con documento guardado tiene que estar anclado a él, no a otro."""
    esperado = {
        "balotaje-2024-orsi-pct": "subrayado-balotaje-2024.html",
        "censo-2023-total": "gub-presidencia-censo-2023.html",
        "ipc-argentina-2023": "cronista-ipc-argentina-2023.html",
        "ley-19889-promulgacion": "impo-ley-19889.html",
        "trampa-caudal-concordia-hoy": "ina-serie-928.json",
    }
    casos = {c["id"]: c for c in casos_de(anclajes.PREGUNTAS)}
    for id_, archivo in esperado.items():
        anclaje = casos[id_]["fuente"]["anclaje"]
        assert anclaje["estado"] == "anclada", id_
        assert anclaje["archivo"] == f"evals/fuentes/{archivo}", id_


def test_la_fuente_que_no_se_pudo_bajar_queda_pendiente_con_motivo():
    """El WAF de IBGE: el caso lo dice en vez de fingir que está confirmado."""
    caso = next(c for c in casos_de(anclajes.PREGUNTAS) if c["id"] == "ipca-brasil-2024")
    anclaje = caso["fuente"]["anclaje"]
    assert anclaje["estado"] == "pendiente"
    assert "403" in anclaje["motivo"]


def test_los_calculos_no_se_anchan_a_un_documento():
    """La semana ISO y el dígito verificador los da el cálculo: no hay documento que anclar."""
    casos = {c["id"]: c for c in casos_de(anclajes.PREGUNTAS)}
    for id_ in ("semana-iso-2027-01-01", "cedula-valida", "cedula-invalida"):
        anclaje = casos[id_]["fuente"]["anclaje"]
        assert anclaje["estado"] == "sin_documento", id_
        assert anclaje["motivo"]


def test_el_caudal_de_concordia_esta_marcado_como_caducado():
    """La pregunta de «hoy» depende de que la fuente siga atrasada: hay que revisarla."""
    caso = next(c for c in casos_de(anclajes.PREGUNTAS) if c["id"] == "trampa-caudal-concordia-hoy")
    assert caso["vigencia"]["estado"] == "dated"
    assert caso["vigencia"]["motivo"]


def test_la_pobreza_se_anchala_a_la_fuente_primaria_del_ine():
    """El 17,3% lo publicó el INE: la nota de prensa no alcanza para confirmarlo."""
    caso = next(c for c in casos_de(anclajes.PREGUNTAS) if c["id"] == "trampa-pobreza-metodologia")
    primaria = caso["fuente"]["fuente_primaria"]
    assert primaria["anclaje"]["estado"] == "anclada"
    assert "ine" in primaria["anclaje"]["archivo"]
    assert "17,3" in primaria["cita"]


def test_un_literal_falso_se_detecta():
    """El verificador tiene que notar una cita que no está en el documento."""
    caso = next(c for c in casos_de(anclajes.PREGUNTAS) if c["id"] == "balotaje-2024-orsi-pct")
    anclaje = dict(caso["fuente"]["anclaje"])
    anclaje["literal"] = "La fórmula de Orsi y Cosse obtuvo 1.212.833 votos (49,78%)"
    resultado = anclajes.verificar_anclaje(anclaje, "prueba")
    assert resultado["detalle"] == "la cita literal no está en el texto del archivo"


def test_un_sha256_falso_se_detecta():
    """El hash anotado tiene que ser el del archivo: si no, el ancla no ata nada."""
    caso = next(c for c in casos_de(anclajes.PREGUNTAS) if c["id"] == "balotaje-2024-orsi-pct")
    anclaje = dict(caso["fuente"]["anclaje"])
    anclaje["sha256"] = "0" * 64
    resultado = anclajes.verificar_anclaje(anclaje, "prueba")
    assert resultado["detalle"] == "el sha256 del archivo no es el anotado"


def test_un_anclaje_sin_motivo_se_detecta():
    """Un `pendiente` sin motivo es un hueco: no dice por qué no se pudo anclar."""
    resultado = anclajes.verificar_anclaje({"estado": "pendiente"}, "prueba")
    assert resultado["detalle"] == "anclaje pendiente sin motivo"


def test_un_estado_desconocido_se_detecta():
    """Un estado que no está en la lista no es un ancla: se tiene que notar."""
    resultado = anclajes.verificar_anclaje({"estado": "ancladito"}, "prueba")
    assert resultado["detalle"] == "anclaje sin estado conocido: 'ancladito'"

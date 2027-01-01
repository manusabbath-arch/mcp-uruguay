"""Ejemplos de llamada para el esquema de entrada de cada herramienta.

Un esquema dice los tipos; un ejemplo dice cómo se arma la llamada. Se publican en
`inputSchema.examples` (JSON Schema) y en `docs/herramientas.md`. Los curados usan ids y valores
reales; para el resto se arma con los campos obligatorios del esquema y valores tipados, de modo que
ninguna herramienta queda sin ejemplo. Un ejemplo no reemplaza la descripción: si el ejemplo y la
validación no coinciden, manda la validación.
"""

from __future__ import annotations

from typing import Any

#: Ejemplos curados de las herramientas con más fricción medida en las pasadas de sondeo.
CURADOS: dict[str, dict[str, Any]] = {
    "cotizacion": {"moneda": "USD", "fecha": "2026-12-17"},
    "cotizacion_mensual": {"moneda": "USD", "desde": "2026-01", "hasta": "2026-12"},
    "pesos_constantes": {"montos": [{"mes": "2025-01", "monto": 1000}], "base": "ultimo", "indice": "UI"},
    "clima": {"desde": "2026-11-01", "hasta": "2026-11-30", "agregacion": "dia"},
    "observaciones_inumet": {
        "variable": "temperatura",
        "estacion": "Salto",
        "desde": "2026-12-01",
        "hasta": "2026-12-07",
        "agregacion": "max",
    },
    "estaciones_cercanas": {"localidad": "Salto", "cantidad": 5},
    "nivel_rio": {"estacion": "Salto", "desde": "2026-12-01", "hasta": "2026-12-10"},
    "nivel_rio_comparado": {"estacion": "Salto", "dias": 7},
    "nivel_rio_ina": {
        "escala": "Concordia",
        "variable": "H",
        "desde": "2026-11-01",
        "hasta": "2026-12-01",
        "agregacion": "diaria",
    },
    "calidad_agua": {"localidad": "Salto", "parametro": "turbidez", "desde": "2025-T1", "hasta": "2025-T4"},
    "avisos_inumet": {"incluir_vencidos": False},
    "balance_hidrico": {"lat": -31.39, "lon": -57.96, "variable": "ibh", "anio": 2025},
    "feriados": {"anio": 2026},
    "costo_ute": {
        "consumo_csv": (
            "Fecha Hora;Energia Activa Entrante kWh;Tipo de medida;Energia Reactiva - Q1 kVArh;Tipo de medida\n"
            "13-02-2026 00:00:00;0,50;Real;0;Real\n"
        )
    },
    "semana": {"fecha": "2026-12-09"},
    "validar_documento": {"numero": "1.234.567-2", "tipo": "ci"},
    "estado_fuentes": {},
    "catalogo": {"tipo": "estaciones_ctm"},
    "serie": {"indicador": "UI", "desde": "2026-01", "hasta": "2026-06", "agregacion": "mensual"},
    "buscar_datasets_catalogo": {"consulta": "salud", "limite": 5},
    "recursos_catalogo": {"dataset": "ancap-precio-combustible-pe"},
    "precio_hacienda": {"categoria": "novillo"},
    "precio_racion": {"producto": "TERNEROS RECRIA"},
    "precio_tierra": {},
    "remision_leche": {},
    "poder_compra_leche": {},
    "precio_industria_lactea": {},
    "stock_ganadero": {},
    "ajuste_alquiler": {"monto": 20000, "desde": "2025-11", "hasta": "ultimo", "indice": "ipc"},
    "combustible_ancap": {"producto": "GASOIL 50-S", "anio": 2026, "mes": 11},
    "paridad_combustibles": {"producto": "GASOIL 50-S", "desde": "2025-01", "hasta": "2026-06"},
    "valor_bps": {"tipo": "salario_minimo", "mes": "2026-11"},
    "vencimientos_dgi": {"anio": 2026},
    "ipc_uruguay": {"desde": "2025-01", "hasta": "2026-11"},
    "ipc_argentina": {"desde": "2025-01", "hasta": "2026-11"},
    "ipca_brasil": {"desde": "2025-01", "hasta": "2026-11"},
    "variacion_real": {"monto_inicial": 1000, "mes_inicial": "2020-01", "monto_final": 1500, "mes_final": "2026-10"},
    "indicador_social": {"indicador": "tasa-empleo-segun-departamento-total-pais"},
    "buscar_indicador_social": {"texto": "pobreza"},
    "localidad": {"nombre": "Salto"},
    "geocodificar_direccion": {"direccion": "18 de Julio 1234", "localidad": "Salto"},
    "ubicar_punto": {"lat": -31.39, "lon": -57.96},
    "rios_del_pais": {"variable": "nivel", "buscar": "Salto"},
    "compras_estado": {"anio": 2025},
    "leyes": {"desde": "2025-01-01", "hasta": "2025-12-31"},
    "norma_impo": {"anio": 2026, "numero": "146", "tipo": "decretos"},
}

_TIPOS = {
    "fecha": "2026-12-09",
    "desde": "2026-12-01",
    "hasta": "2026-12-10",
    "mes": "2026-11",
    "anio": 2026,
    "lat": -31.39,
    "lon": -57.96,
    "cantidad": 5,
    "limite": 10,
    "numero": "1.234.567-2",
    "direccion": "18 de Julio 1234",
    "localidad": "Salto",
    "departamento": "Salto",
    "estacion": "Salto",
    "escala": "Concordia",
    "moneda": "USD",
    "variable": "H",
    "texto": "salud",
    "consulta": "salud",
    "dataset": "ancap-precio-combustible-pe",
    "producto": "GASOIL 50-S",
    "documento": "1.234.567-2",
    "razon_social": "PRUEBA SA",
    "recurso": "0",
    "camara": "diputados",
    "comision": "salud",
    "eleccion": "nacionales-2024",
    "norma": "leyes",
    "mes_inicial": "2026-01",
    "mes_final": "2026-06",
}


def _valor(nombre: str, esquema: dict[str, Any]) -> Any:
    if "enum" in esquema and esquema["enum"]:
        return esquema["enum"][0]
    if nombre in _TIPOS:
        return _TIPOS[nombre]
    if "const" in esquema:
        return esquema["const"]
    tipo = esquema.get("type")
    if not tipo and "anyOf" in esquema:
        tipos = [t for t in esquema["anyOf"] if t.get("type") != "null"]
        if tipos:
            return _valor(nombre, tipos[0])
    if tipo == "integer":
        return 1
    if tipo == "number":
        return 1.0
    if tipo == "boolean":
        return False
    if tipo == "array":
        return []
    if tipo == "object":
        return {}
    return nombre or "valor"


def ejemplo_para(nombre: str, esquema: dict[str, Any]) -> dict[str, Any]:
    """El ejemplo de llamada: el curado si existe; si no, los campos obligatorios con valores tipados."""
    if nombre in CURADOS:
        return dict(CURADOS[nombre])
    propiedades = esquema.get("properties") or {}
    return {clave: _valor(clave, propiedades.get(clave, {})) for clave in esquema.get("required") or []}

---
name: informe-semanal-rio
description: "Informe semanal del río Uruguay con varias fuentes. Informe semanal del río Uruguay con varias fuentes."
---

# Informe semanal del río Uruguay con varias fuentes

> Archivo generado por `scripts/generar_skills.py` desde `src/mcp_uruguay/guias.py`. No editar a mano: se regenera y `--check` falla si difiere.

Armá un informe del río Uruguay en <estacion> para los últimos <dias> días, con fuentes y fechas:

1. `nivel_rio_comparado` con estacion="<estacion>" y dias=<dias>: nivel actual contra los años anteriores y la posición relativa.
2. `nivel_rio_ina` con escala="Concordia" y variable="H": serie reciente, atraso y umbrales de alerta/evacuación/aguas bajas. Si la escala de la CTM no es comparable con la del INA, decilo: no restes alturas de escalas distintas.
3. `avisos_inumet` para avisos meteorológicos vigentes y `observaciones_inumet` de lluvia si hace falta.
4. `nivel_rio` con estacion="<estacion>", desde="ultimo_habil" y hasta="hoy" solo si piden el detalle diario.

Citá cada número con `fuente`, `bajado`, `datos_hasta` y los avisos (`copia_vencida`, `dias_de_atraso`). No pronostiques ni declares crecida o sequía: informá lo que las fuentes publican.

## Trampas de las herramientas que nombra

- `nivel_rio_comparado`: la unidad de la altura la publica el servicio sin declararla y la cifra es viva: cambia entre dos corridas
- `nivel_rio_ina`: el id es de serie y no de estación (hay una 'Concordia' de Brasil); `dias_de_atraso: 0` solo garantiza para alturas (H), para caudales (Q) el dato viene con meses de atraso; el dato del día se carga por la tarde: mirar `dias_de_atraso`; un período que el rango corta viene con `completo: false`
- `avisos_inumet`: sin histórico; una lista vacía no es una garantía de buen tiempo; `vence` no trae hora (está en el texto); la lista puede traer avisos vencidos (`vigente`); no se deducen zonas, umbrales ni colores que el aviso no diga
- `observaciones_inumet`: la fuente publica en UTC y el día es el local (UTC-3); un día incompleto devuelve null; la agregación es obligatoria
- `nivel_rio`: declara la cobertura; una estación sin lecturas no es un cero

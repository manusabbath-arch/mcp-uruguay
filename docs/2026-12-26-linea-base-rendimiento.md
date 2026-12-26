# Línea base de rendimiento: agua y agro

Fecha: 2026-12-26. Commit medido: `e29ff35`. Máquina: Windows 10, Python 3.14.7. Repeticiones con caché: 10 por caso.

## Resultado

Con la caché llena, 23 de 30 casos quedan por debajo de la meta de 2 s en p95.

| Operación | Argumentos | Fría (s) | Mediana (s) | p95 (s) | Máximo (s) | Tamaño (kB) | Resultados | Meta |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| `calidad_agua` | `{"localidad": "Salto", "desde": "2024", "hasta": "2024"}` | 81,5 | 6,89 | 11,87 | 11,87 | 7 | datos: 10 | no |
| `calidad_agua` | `{"localidad": "Salto", "parametro": "turbidez", "desde": "2024-T3", "hasta": "2024-T4"}` | no aplica | 6,61 | 10,66 | 10,66 | 4 | datos: 10 | no |
| `clima` | `{"desde": "2025-01-01", "hasta": "2025-01-31"}` | 24,7 | 0,29 | 0,37 | 0,37 | 17 | datos: 10 | sí |
| `clima` | `{"desde": "2023", "hasta": "2025", "agregacion": "anio"}` | no aplica | 0,15 | 0,17 | 0,17 | 13 | datos: 10 | sí |
| `observaciones_inumet` | `{"variable": "precipitacion"}` | 10,2 | 1,42 | 2,61 | 2,61 | 3 | datos: 10 | no |
| `observaciones_inumet` | `{"variable": "precipitacion", "estacion": "Salto", "desde": "2025-01-01", "hasta": "2025-01-31", "agregacion": "suma"}` | no aplica | 1,29 | 2,27 | 2,27 | 5 | datos: 10 | no |
| `balance_hidrico` | `{"lat": -31.39, "lon": -57.96, "variable": "pad", "anio": 2025}` | 0,8 | 0,03 | 0,03 | 0,03 | 4 | datos: 10 | sí |
| `balance_hidrico` | `{"lat": -31.39, "lon": -57.96, "anio": 2024}` | no aplica | 0,03 | 1,00 | 1,00 | 4 | datos: 10 | sí |
| `precio_tierra` | `{"departamento": "Salto", "desde": 2023, "hasta": 2025}` | 4,0 | 0,11 | 0,32 | 0,32 | 5 | datos: 10 | sí |
| `precio_tierra` | `{"tipo": "compraventas"}` | no aplica | 0,12 | 1,21 | 1,21 | 6 | datos: 10 | sí |
| `rios_del_pais` | `{"buscar": "paso de los toros"}` | 4,2 | 0,68 | 0,94 | 0,94 | 5 | datos: 10 | sí |
| `rios_del_pais` | `{"lat": -31.39, "lon": -57.96, "cantidad": 3}` | no aplica | 0,71 | 0,91 | 0,91 | 6 | datos: 10 | sí |
| `nivel_rio` | `por defecto` | 0,9 | 0,12 | 0,13 | 0,13 | 5 | datos: 10 | sí |
| `nivel_rio` | `{"estacion": "Salto", "desde": "2026-11-01", "hasta": "2026-11-30"}` | no aplica | 0,15 | 0,77 | 0,77 | 6 | datos: 10 | sí |
| `nivel_rio_comparado` | `por defecto` | 5,9 | 1,43 | 2,24 | 2,24 | 5 | datos: 10 | no |
| `nivel_rio_comparado` | `{"dias": 30}` | no aplica | 2,93 | 9,99 | 9,99 | 7 | datos: 10 | no |
| `nivel_rio_ina` | `por defecto` | 0,9 | 0,06 | 0,13 | 0,13 | 6 | datos: 10 | sí |
| `nivel_rio_ina` | `{"variable": "Q", "agregacion": "mensual", "desde": "2025-01-01", "hasta": "2025-12-31"}` | no aplica | 0,15 | 0,99 | 0,99 | 6 | datos: 10 | sí |
| `estaciones_cercanas` | `{"lat": -31.39, "lon": -57.96, "cantidad": 3}` | 0,1 | 0,03 | 0,09 | 0,09 | 2 | datos: 10 | sí |
| `estaciones_cercanas` | `{"localidad": "Salto"}` | no aplica | 0,05 | 3,65 | 3,65 | 3 | datos: 10 | no |
| `avisos_inumet` | `por defecto` | 0,3 | 0,03 | 0,06 | 0,06 | 2 | vacio: 10 | sí |
| `avisos_inumet` | `{"incluir_vencidos": true}` | no aplica | 0,03 | 0,03 | 0,03 | 8 | datos: 10 | sí |
| `stock_ganadero` | `por defecto` | 0,4 | 0,07 | 0,21 | 0,21 | 4 | datos: 10 | sí |
| `stock_ganadero` | `{"departamento": "Salto"}` | no aplica | 0,06 | 0,08 | 0,08 | 3 | datos: 10 | sí |
| `remision_leche` | `por defecto` | 3,3 | 0,06 | 0,07 | 0,07 | 6 | datos: 10 | sí |
| `remision_leche` | `{"desde": "2025-01", "hasta": "2025-12"}` | no aplica | 0,06 | 0,07 | 0,07 | 5 | datos: 10 | sí |
| `poder_compra_leche` | `por defecto` | 2,1 | 0,23 | 0,26 | 0,26 | 6 | datos: 10 | sí |
| `poder_compra_leche` | `{"desde": "2025-01", "hasta": "2025-12"}` | no aplica | 0,23 | 0,59 | 0,59 | 6 | datos: 10 | sí |
| `precio_industria_lactea` | `por defecto` | 2,1 | 0,44 | 0,79 | 0,79 | 9 | datos: 10 | sí |
| `precio_industria_lactea` | `{"desde": "2025-01", "hasta": "2025-12"}` | no aplica | 0,63 | 1,40 | 1,40 | 8 | datos: 10 | sí |

## Cómo leerlo

- **Fría** es la primera llamada de cada operación en un proceso nuevo y con la caché vacía: incluye
  la descarga de la fuente. Se mide una vez. Si otra operación ya bajó la misma fuente, la segunda
  no la vuelve a bajar: el orden de la tabla es el orden de medición.
- **Mediana, p95 y máximo** salen de las repeticiones siguientes, en el mismo proceso. Cada valor es
  una medición observada, sin interpolar. Con pocas repeticiones el p95 coincide con el máximo.
- Una fuente con vigencia corta puede volver a bajarse durante las repeticiones: ese tiempo cuenta,
  porque es lo que vería quien llama.
- **Resultados** cuenta las repeticiones por tipo: `datos`, `vacio` (respondió sin registros),
  `rechazo` (el pedido) y `fuente` (no se pudo servir). Los tiempos solo usan `datos` y `vacio`.
- La medición es en proceso, con el cliente MCP en memoria: no incluye red entre cliente y servidor
  ni el transporte HTTP.

## Alcance

Es la medición de una máquina de desarrollo en un momento dado. Sirve para comparar contra una
corrida posterior hecha del mismo modo, no como latencia de un servicio en producción. Se regenera
con `scripts/linea_base.py`.

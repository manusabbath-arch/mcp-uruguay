# Línea base de rendimiento: agua y agro

Fecha: 2026-12-27. Commit medido: `d735122`. Máquina: Windows 10, Python 3.14.7. Repeticiones con caché: 10 por caso.

## Resultado

Con la caché llena, 27 de 30 casos quedan por debajo de la meta de 2 s en p95.

| Operación | Argumentos | Fría (s) | Mediana (s) | p95 (s) | Máximo (s) | Tamaño (kB) | Resultados | Meta |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| `calidad_agua` | `{"localidad": "Salto", "desde": "2024", "hasta": "2024"}` | 71,4 | 0,47 | 0,54 | 0,54 | 7 | datos: 10 | sí |
| `calidad_agua` | `{"localidad": "Salto", "parametro": "turbidez", "desde": "2024-T3", "hasta": "2024-T4"}` | no aplica | 0,45 | 0,55 | 0,55 | 4 | datos: 10 | sí |
| `clima` | `{"desde": "2025-01-01", "hasta": "2025-01-31"}` | 34,0 | 0,28 | 0,36 | 0,36 | 17 | datos: 10 | sí |
| `clima` | `{"desde": "2023", "hasta": "2025", "agregacion": "anio"}` | no aplica | 0,15 | 0,24 | 0,24 | 13 | datos: 10 | sí |
| `observaciones_inumet` | `{"variable": "precipitacion"}` | 9,8 | 1,19 | 1,38 | 1,38 | 3 | datos: 10 | sí |
| `observaciones_inumet` | `{"variable": "precipitacion", "estacion": "Salto", "desde": "2025-01-01", "hasta": "2025-01-31", "agregacion": "suma"}` | no aplica | 1,43 | 2,75 | 2,75 | 5 | datos: 10 | no |
| `balance_hidrico` | `{"lat": -31.39, "lon": -57.96, "variable": "pad", "anio": 2025}` | 1,0 | 0,03 | 0,04 | 0,04 | 4 | datos: 10 | sí |
| `balance_hidrico` | `{"lat": -31.39, "lon": -57.96, "anio": 2024}` | no aplica | 0,03 | 0,71 | 0,71 | 4 | datos: 10 | sí |
| `precio_tierra` | `{"departamento": "Salto", "desde": 2023, "hasta": 2025}` | 4,7 | 0,11 | 0,36 | 0,36 | 5 | datos: 10 | sí |
| `precio_tierra` | `{"tipo": "compraventas"}` | no aplica | 0,13 | 1,17 | 1,17 | 6 | datos: 10 | sí |
| `rios_del_pais` | `{"buscar": "paso de los toros"}` | 4,3 | 0,74 | 1,18 | 1,18 | 5 | datos: 10 | sí |
| `rios_del_pais` | `{"lat": -31.39, "lon": -57.96, "cantidad": 3}` | no aplica | 0,74 | 0,97 | 0,97 | 6 | datos: 10 | sí |
| `nivel_rio` | `por defecto` | 1,4 | 0,13 | 0,17 | 0,17 | 5 | datos: 10 | sí |
| `nivel_rio` | `{"estacion": "Salto", "desde": "2026-11-01", "hasta": "2026-11-30"}` | no aplica | 0,16 | 0,71 | 0,71 | 6 | datos: 10 | sí |
| `nivel_rio_comparado` | `por defecto` | 7,4 | 1,33 | 1,74 | 1,74 | 5 | datos: 10 | sí |
| `nivel_rio_comparado` | `{"dias": 30}` | no aplica | 2,71 | 8,43 | 8,43 | 7 | datos: 10 | no |
| `nivel_rio_ina` | `por defecto` | 1,1 | 0,02 | 0,02 | 0,02 | 6 | datos: 10 | sí |
| `nivel_rio_ina` | `{"variable": "Q", "agregacion": "mensual", "desde": "2025-01-01", "hasta": "2025-12-31"}` | no aplica | 0,06 | 0,83 | 0,83 | 6 | datos: 10 | sí |
| `estaciones_cercanas` | `{"lat": -31.39, "lon": -57.96, "cantidad": 3}` | 0,0 | 0,01 | 0,02 | 0,02 | 2 | datos: 10 | sí |
| `estaciones_cercanas` | `{"localidad": "Salto"}` | no aplica | 0,02 | 3,31 | 3,31 | 3 | datos: 10 | no |
| `avisos_inumet` | `por defecto` | 0,6 | 0,01 | 0,02 | 0,02 | 2 | vacio: 10 | sí |
| `avisos_inumet` | `{"incluir_vencidos": true}` | no aplica | 0,01 | 0,01 | 0,01 | 8 | datos: 10 | sí |
| `stock_ganadero` | `por defecto` | 3,6 | 0,05 | 0,07 | 0,07 | 4 | datos: 10 | sí |
| `stock_ganadero` | `{"departamento": "Salto"}` | no aplica | 0,05 | 0,06 | 0,06 | 3 | datos: 10 | sí |
| `remision_leche` | `por defecto` | 2,5 | 0,07 | 0,09 | 0,09 | 6 | datos: 10 | sí |
| `remision_leche` | `{"desde": "2025-01", "hasta": "2025-12"}` | no aplica | 0,06 | 0,30 | 0,30 | 5 | datos: 10 | sí |
| `poder_compra_leche` | `por defecto` | 2,0 | 0,22 | 0,25 | 0,25 | 6 | datos: 10 | sí |
| `poder_compra_leche` | `{"desde": "2025-01", "hasta": "2025-12"}` | no aplica | 0,22 | 0,58 | 0,58 | 6 | datos: 10 | sí |
| `precio_industria_lactea` | `por defecto` | 2,5 | 0,40 | 0,77 | 0,77 | 9 | datos: 10 | sí |
| `precio_industria_lactea` | `{"desde": "2025-01", "hasta": "2025-12"}` | no aplica | 0,39 | 0,76 | 0,76 | 8 | datos: 10 | sí |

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

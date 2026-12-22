# 2. ¿Cuánto subió el precio real de la hacienda en 12 meses?

**Pregunta:** ¿Cuánto subió, en términos reales, el precio del novillo para faena en el último año?

**Respuesta correcta:** **+16,3 %** en pesos constantes (deflactado por IPC, base diciembre de 2025).

El precio «en pie» pasó de USD 2,905/kg (dic-2025) a USD 3,428/kg (nov-2026). Ese es el número que
más rápido sale —y el que más engaña—. La cadena completa:

| Paso | dic-2025 | nov-2026 | variación |
|---|---|---|---|
| Precio en pie (INAC, USD corrientes) | USD 2,905 | USD 3,428 | **+18,0 %** |
| Cotización USD (BCU, promedio mensual) | $ 39,15 | $ 40,56 | +3,6 % |
| Precio en pesos corrientes | $ 113,73/kg | $ 139,05/kg | +22,3 % |
| Pesos de dic-2025 (deflactado por IPC) | $ 113,73/kg | $ 132,25/kg | **+16,3 %** |

**El error ingenuo:** citar «la hacienda subió 18 %». Ese número es nominal en dólares: no es lo que
recibe el productor en pesos ni descuenta la inflación. Un lector que convierta con la cotización de
un solo día (o que mezcle el promedio mensual con un día puntual) mete ruido del tipo de cambio en la
serie. Y el que saltee la deflación confunde los +22,3 % de pesos corrientes con una ganancia real.

**Qué lo atrapa:** `precio_hacienda` declara en su `nota` «Son dólares corrientes: no son pesos ni
descuentan inflación», y que un precio nulo es «la fuente no lo publica para ese mes, no cero».
`cotizacion_mensual` marca el mes en curso como incompleto (diciembre de 2026 llega con
`completo: false`, 14 días). `pesos_constantes` hace la deflación con el IPC del INE y devuelve el
índice usado para cada mes, de modo que el resultado se rastrea mes a mes.

**Cómo reproducir:**

1. `precio_hacienda(categoria="novillo")` → 12 meses en USD/kg.
2. `cotizacion_mensual(moneda="USD", desde="2025-11", hasta="2026-12")` → promedio mensual.
3. Precio en pesos = en_pie × cotización (ver `scripts/precio_hacienda_real.py`).
4. `pesos_constantes(montos={…}, base="2025-12", indice="IPC")` → pesos de la base.

**Procedencia:** INAC `inac/hacienda.xlsx` (sha256 `045c1970…`, 142.480 bytes); BCU `bcu/2225_*.xml`
(un archivo por mes); INE `ine/ipc.xlsx` (sha256 `74c22b61…`, 165.436 bytes). Todos descargados el
2026-12-19 (IPC el 2026-12-18).

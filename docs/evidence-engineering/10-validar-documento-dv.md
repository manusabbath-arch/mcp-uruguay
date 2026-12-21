# 10. Un dígito verificador válido no prueba que la persona exista

**Pregunta:** ¿Es válida la cédula de identidad 1.111.111-1?

**Respuesta correcta:** el **dígito verificador es correcto** (`estado: "valido"`), y eso es todo lo
que se puede afirmar. La herramienta no consulta DGI: no dice que la persona exista ni que el
documento esté inscrito.

**El error ingenuo:** dos direcciones opuestas. (1) Tratar «DV válido» como «documento real»: es
solo aritmética, y un número inventado con el DV bien calculado pasa igual. (2) No validar el DV y
confiar en lo que el usuario tipea: un dígito mal (1.111.111-2) se aceptaría como bueno.

**Qué lo atrapa:** la respuesta devuelve `valido` y un `estado` explícito (`valido` / `dv_no_valida`),
normaliza el número («1.111.111-1» → «11111111», admite puntos, guiones y comas, rechaza signo
negativo) y la `nota` aclara el alcance: «Validez aritmética del dígito verificador, no inscripción
ante DGI ni existencia de la persona». No sobre-promete.

**Cómo reproducir:**
- `validar_documento(numero="1.111.111-1", tipo="ci")` → `valido`.
- `validar_documento(numero="1.111.111-2", tipo="ci")` → `dv_no_valida`.

**Procedencia:** algoritmo del dígito verificador de RUT y CI uruguayos. Cálculo local, sin descarga.

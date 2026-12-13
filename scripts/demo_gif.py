"""Genera `docs/demo.gif`, la animación que abre el README.

No es una grabación de pantalla: muestra tres respuestas que el servidor dio contra las fuentes
reales, las mismas que el README cita en «Tres preguntas para empezar» (medidas el 2026-12-09) y
en el ejemplo de `cotizacion` (bajado el 2026-10-09). Si cambian esas cifras, se cambian acá y se vuelve a generar:

    uv run --no-project --with pillow python scripts/demo_gif.py
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ANCHO, ALTO = 960, 540
FONDO = (13, 17, 23)
PANEL = (22, 27, 34)
BORDE = (48, 54, 61)
TEXTO = (230, 237, 243)
TENUE = (139, 148, 158)
CELESTE = (88, 166, 255)
VERDE = (63, 185, 80)
AMBAR = (210, 153, 34)

ESCENAS = [
    {
        "pregunta": "¿Cuánto equivalen 1.000 pesos de enero de 2020 en pesos de noviembre de 2026?",
        "llamada": 'pesos_constantes({"2020-01": 1000}, base="2026-11")',
        "respuesta": ["1.534,80 pesos de noviembre de 2026"],
        "detalle": [
            "Unidad Indexada promedio: 4,367629 → 6,703450",
            "Con el IPC daría otro número (1.514,04): conviene decir qué índice.",
        ],
        "fuente": "fuente: BCU · medido contra la fuente el 2026-12-09",
    },
    {
        "pregunta": "¿Cuánto adjudicó el Estado en guantes en 2025 y a qué precio unitario?",
        "llamada": 'compras_estado(anio=2025, buscar="guantes")',
        "respuesta": ["794 adjudicaciones, 5 grupos de precio"],
        "detalle": [
            "Guantes de nitrilo por UNIDAD: mediana 1,09 en 49 organismos",
            "No mezcla una caja con una unidad ni inventa lo que el archivo no trae.",
        ],
        "fuente": "fuente: ARCE, compras públicas (OCDS) · medido el 2026-12-09",
    },
    {
        "pregunta": "¿Cuánto valía el dólar el domingo 4 de octubre de 2026?",
        "llamada": 'cotizacion(moneda="USD", fecha="2026-10-04")',
        "respuesta": ["$ 40,342 por dólar"],
        "detalle": [
            "Era domingo: usó el viernes 2, último día publicado,",
            "y lo dice en la respuesta en vez de esconderlo.",
        ],
        "fuente": "fuente: Banco Central del Uruguay · bajado 2026-10-09 20:45 -03:00",
    },
]


def fuente(tamano: int, negrita: bool = False, mono: bool = False) -> ImageFont.ImageFont:
    nombres = (
        ["DejaVuSansMono-Bold.ttf" if negrita else "DejaVuSansMono.ttf"]
        if mono
        else ["DejaVuSans-Bold.ttf" if negrita else "DejaVuSans.ttf"]
    )
    for nombre in nombres:
        for carpeta in ("/usr/share/fonts/truetype/dejavu", "/Library/Fonts", "C:/Windows/Fonts", ""):
            try:
                return ImageFont.truetype(str(Path(carpeta) / nombre) if carpeta else nombre, tamano)
            except OSError:
                continue
    return ImageFont.load_default(tamano)


TITULO = fuente(20, negrita=True)
NORMAL = fuente(21)
GRANDE = fuente(30, negrita=True)
CODIGO = fuente(18, mono=True)
CHICO = fuente(16)


def envolver(texto: str, letra: ImageFont.ImageFont, ancho: int) -> list[str]:
    lineas, actual = [], ""
    for palabra in texto.split():
        prueba = f"{actual} {palabra}".strip()
        if letra.getlength(prueba) <= ancho:
            actual = prueba
        else:
            lineas.append(actual)
            actual = palabra
    return [*lineas, actual] if actual else lineas


def cuadro(escena: dict, letras: int, etapa: int) -> Image.Image:
    """etapa: 0 escribiendo la pregunta, 1 con la llamada, 2 con la respuesta."""
    img = Image.new("RGB", (ANCHO, ALTO), FONDO)
    d = ImageDraw.Draw(img)

    d.text((40, 26), "mcp-uruguay", font=TITULO, fill=TEXTO)
    d.text(
        (40 + TITULO.getlength("mcp-uruguay  "), 29),
        "datos públicos de Uruguay para agentes de IA",
        font=CHICO,
        fill=TENUE,
    )
    d.line((40, 64, ANCHO - 40, 64), fill=BORDE, width=1)

    y = 88
    pregunta = escena["pregunta"][:letras] + ("▌" if etapa == 0 else "")
    lineas = envolver(pregunta, NORMAL, ANCHO - 180)
    alto = 22 + 30 * len(lineas)
    d.rounded_rectangle((40, y, ANCHO - 40, y + alto), radius=12, fill=PANEL, outline=BORDE)
    d.text((58, y + 11), "Vos", font=CHICO, fill=CELESTE)
    for i, linea in enumerate(lineas):
        d.text((110, y + 9 + 30 * i), linea, font=NORMAL, fill=TEXTO)
    y += alto + 22

    if etapa >= 1:
        d.text((40, y), "→", font=CODIGO, fill=AMBAR)
        d.text((66, y), escena["llamada"], font=CODIGO, fill=AMBAR)
        y += 40

    if etapa >= 2:
        d.rounded_rectangle((40, y, ANCHO - 40, y + 190), radius=12, fill=PANEL, outline=VERDE)
        yy = y + 18
        for linea in escena["respuesta"]:
            d.text((62, yy), linea, font=GRANDE, fill=VERDE)
            yy += 44
        for linea in escena["detalle"]:
            d.text((62, yy), linea, font=NORMAL, fill=TEXTO)
            yy += 30
        d.text((62, y + 190 - 34), escena["fuente"], font=CHICO, fill=TENUE)

    d.text(
        (40, ALTO - 34),
        "Respuestas reales del servidor, las mismas que cita el README.   Instalar:  uvx mcp-uruguay",
        font=CHICO,
        fill=TENUE,
    )
    return img


def main() -> None:
    cuadros, duraciones = [], []
    for escena in ESCENAS:
        total = len(escena["pregunta"])
        for letras in range(0, total + 1, 3):
            cuadros.append(cuadro(escena, letras, 0))
            duraciones.append(40)
        cuadros.append(cuadro(escena, total, 0))
        duraciones.append(500)
        cuadros.append(cuadro(escena, total, 1))
        duraciones.append(900)
        cuadros.append(cuadro(escena, total, 2))
        duraciones.append(4200)

    destino = Path(__file__).resolve().parent.parent / "docs" / "demo.gif"
    paleta = [c.quantize(colors=48, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for c in cuadros]
    paleta[0].save(destino, save_all=True, append_images=paleta[1:], duration=duraciones, loop=0, optimize=True)
    print(f"{destino} · {len(cuadros)} cuadros · {destino.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()

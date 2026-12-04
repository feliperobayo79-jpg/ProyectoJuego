# juego_grafico.py · Juego con pygame · The Last Platform (equipo ROR)
# Es el front del juego: dibuja y lee el teclado. NO tiene reglas propias: todo
# lo que pasa (movimiento, gravedad, trampas, puertas, monedas, tiempo, resultado)
# lo decide game_logic.py. Se ejecuta con:  python juego_grafico.py
# Instalar:  pip install pygame
# Necesita la carpeta "assets" junto a este archivo (viene en assets.zip).

import colorsys
import math
import os
import random
import pygame

from game_logic import (
    NIVELES,
    TICK,
    VIDAS_INICIALES,
    clave,
    crear_estado,
    describir_resultado,
    lista_de_jugadores,
    mapa_del_nivel,
    medidas_del_mapa,
    procesar_tick,
    total_monedas,
    validar_modo,
)

# ------------------------- CONFIGURACIÓN
ANCHO, ALTO = 960, 700
ALTO_HUD = 70  # barra de arriba (vidas, tiempo)
ALTO_AYUDA = 54  # barra de abajo (controles)

RUTA = os.path.dirname(os.path.abspath(__file__))


def buscar_assets():
    """Busca la carpeta de imágenes (donde está planet_3_2.png) dentro de la carpeta
    del juego, aunque el zip se haya descomprimido en una carpeta anidada."""
    for raiz, _, archivos in os.walk(RUTA):
        if "planet_3_2.png" in archivos:
            return raiz
    return os.path.join(RUTA, "assets")


ASSETS = buscar_assets()
AVISADOS = set()


def avisar_falta(ruta):
    """Avisa por consola (una sola vez) de una imagen que no se encontró."""
    if ruta not in AVISADOS:
        AVISADOS.add(ruta)
        print("AVISO: no se encontró la imagen:", ruta)
        print("       Carpeta de imágenes usada:", ASSETS)


# Fondo de cada nivel (los niveles nuevos solo añaden su línea aquí)
FONDO_MENU = "double_planet_0.png"
FONDOS_NIVEL = {1: "planet_3_2.png"}

COLOR_TEXTO = (240, 240, 248)
COLOR_SUAVE = (160, 166, 190)
COLOR_OK = (110, 225, 140)
COLOR_ERROR = (255, 110, 110)
COLOR_VIDA = (255, 90, 110)
COLOR_VIDA_VACIA = (70, 74, 96)
COLOR_ORO = (255, 205, 70)
COLOR_JUGADOR = {1: (90, 170, 255), 2: (255, 175, 70)}
TONO_JUGADOR = {1: 0.60, 2: 0.13}  # tono (0 a 1) al que se tiñe el gorro verde

# Controles: en cooperativo cada jugador usa los suyos; en solitario valen los dos
CONTROLES = {
    1: {
        "izq": pygame.K_LEFT,
        "der": pygame.K_RIGHT,
        "arriba": pygame.K_UP,
        "abajo": pygame.K_DOWN,
        "puerta": pygame.K_m,
    },
    2: {
        "izq": pygame.K_a,
        "der": pygame.K_d,
        "arriba": pygame.K_w,
        "abajo": pygame.K_s,
        "puerta": pygame.K_e,
    },
}
TECLAS_JUEGO = {tecla for jugador in CONTROLES.values() for tecla in jugador.values()}

# Fotogramas del personaje (números de Player/player_XX.png). Si alguna pose
# no te gusta, cambia aquí el número.
FRAME_QUIETO = 1
FRAME_META = (23, 24)
FRAME_ESCALERA = (2, 3)
FRAMES_CAMINAR = {"derecha": (12, 13), "izquierda": (14, 15)}
FRAMES_AIRE = {"derecha": 11, "izquierda": 16}


# ------------------------- IMÁGENES (con caché)
CACHE = {}


def imagen(nombre, lado=None):
    """Carga assets/<nombre>. Si lado no es None, la escala a lado x lado.
    Si falta el archivo, devuelve un cuadro magenta para que el juego no se caiga."""
    llave = (nombre, lado)
    if llave in CACHE:
        return CACHE[llave]
    ruta = os.path.join(ASSETS, *nombre.split("/"))
    try:
        img = pygame.image.load(ruta).convert_alpha()
    except (pygame.error, FileNotFoundError):
        avisar_falta(ruta)
        img = pygame.Surface((lado or 64, lado or 64))
        img.fill((220, 0, 220))
    if lado is not None:
        img = pygame.transform.smoothscale(img, (lado, lado))
    CACHE[llave] = img
    return img


def fondo(nombre, cubrir):
    """Fondo escalado: cubrir=True llena toda la ventana (recortando);
    cubrir=False lo ajusta al alto de la ventana."""
    llave = ("fondo", nombre, cubrir)
    if llave in CACHE:
        return CACHE[llave]
    ruta = os.path.join(ASSETS, nombre)
    try:
        img = pygame.image.load(ruta).convert()
    except (pygame.error, FileNotFoundError):
        avisar_falta(ruta)
        img = pygame.Surface((ANCHO, ALTO))
    ancho, alto = img.get_size()
    if cubrir:
        escala = max(ANCHO / ancho, ALTO / alto) * 1.06  # un poco más grande: se mueve
    else:
        escala = ALTO / alto
    img = pygame.transform.smoothscale(img, (int(ancho * escala), int(alto * escala)))
    CACHE[llave] = img
    return img


def tenir_sprite(original, tono):
    """Copia del sprite con el verde (gorro) cambiado a otro tono."""
    img = original.copy()
    ancho, alto = img.get_size()
    for x in range(ancho):
        for y in range(alto):
            r, g, b, a = img.get_at((x, y))
            if a == 0:
                continue
            h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            if 0.22 < h < 0.5 and s > 0.25:
                r2, g2, b2 = colorsys.hsv_to_rgb(tono, s, v)
                img.set_at((x, y), (int(r2 * 255), int(g2 * 255), int(b2 * 255), a))
    return img


def sprite_jugador(jugador, numero, lado):
    """Fotograma del jugador tenido con su color."""
    llave = ("jugador", jugador, numero, lado)
    if llave not in CACHE:
        original = imagen("Player/player_%02d.png" % numero)
        tenido = tenir_sprite(original, TONO_JUGADOR[jugador])
        CACHE[llave] = pygame.transform.smoothscale(tenido, (lado, lado))
    return CACHE[llave]


# ------------------------- AYUDAS DE DIBUJO
def texto(pantalla, fuente, cadena, x, y, color):
    """Texto con la esquina superior izquierda en (x, y)."""
    pantalla.blit(fuente.render(cadena, True, color), (x, y))


def texto_centrado(pantalla, fuente, cadena, cx, cy, color, sombra=False):
    """Texto centrado en (cx, cy), con sombra si se pide."""
    if sombra:
        img = fuente.render(cadena, True, (0, 0, 0))
        pantalla.blit(
            img, (cx - img.get_width() // 2 + 2, cy - img.get_height() // 2 + 3)
        )
    img = fuente.render(cadena, True, color)
    pantalla.blit(img, (cx - img.get_width() // 2, cy - img.get_height() // 2))


def texto_derecha(pantalla, fuente, cadena, x_derecha, y, color):
    """Texto cuyo borde derecho está en x_derecha."""
    img = fuente.render(cadena, True, color)
    pantalla.blit(img, (x_derecha - img.get_width(), y))


def lineas_ajustadas(fuente, cadena, ancho_max):
    """Parte un texto largo en varias líneas que caben en ancho_max."""
    lineas, actual = [], ""
    for palabra in cadena.split():
        prueba = (actual + " " + palabra).strip()
        if fuente.size(prueba)[0] <= ancho_max or actual == "":
            actual = prueba
        else:
            lineas.append(actual)
            actual = palabra
    if actual != "":
        lineas.append(actual)
    return lineas


def panel(pantalla, rect, color, radio=14):
    """Rectángulo redondeado semitransparente (color = (r, g, b, alfa))."""
    x, y, ancho, alto = rect
    capa = pygame.Surface((ancho, alto), pygame.SRCALPHA)
    pygame.draw.rect(capa, color, (0, 0, ancho, alto), border_radius=radio)
    pantalla.blit(capa, (x, y))


def corazon(pantalla, cx, cy, r, color):
    """Corazón relleno de ancho 2*r centrado en (cx, cy)."""
    rc = int(r * 0.56)
    pygame.draw.circle(pantalla, color, (int(cx - r * 0.5), int(cy - r * 0.3)), rc)
    pygame.draw.circle(pantalla, color, (int(cx + r * 0.5), int(cy - r * 0.3)), rc)
    pygame.draw.polygon(
        pantalla,
        color,
        [
            (int(cx - r * 1.04), int(cy - r * 0.1)),
            (int(cx + r * 1.04), int(cy - r * 0.1)),
            (cx, int(cy + r * 1.0)),
        ],
    )


def mmss(segundos):
    """Segundos -> 'mm:ss'."""
    segundos = int(math.ceil(segundos))
    return "%02d:%02d" % (segundos // 60, segundos % 60)


# ------------------------- ESTRELLAS (fondo animado)
_azar = random.Random(7)
ESTRELLAS = [
    (
        _azar.randint(0, ANCHO),
        _azar.randint(0, ALTO),
        _azar.choice((1, 1, 2)),
        _azar.random() * 6.28,
    )
    for _ in range(110)
]


def dibujar_fondo(pantalla, nombre, cubrir, t, mover):
    """Negro + estrellas que parpadean + imagen del fondo sumada encima."""
    pantalla.fill((2, 3, 10))
    for x, y, radio, fase in ESTRELLAS:
        brillo = int(150 + 95 * math.sin(t * 1.4 + fase))
        pygame.draw.circle(
            pantalla, (brillo, brillo, min(255, brillo + 25)), (x, y), radio
        )
    img = fondo(nombre, cubrir)
    dx = int(math.sin(t * 0.25) * 14) if mover else 0
    dy = int(math.cos(t * 0.2) * 8) if mover else 0
    x = (ANCHO - img.get_width()) // 2 + dx
    y = (ALTO - img.get_height()) // 2 + dy
    pantalla.blit(img, (x, y), special_flags=pygame.BLEND_ADD)


# ------------------------- MAPA
def medidas_de_dibujo(estado):
    """Devuelve (tamaño de casilla, x0, y0) para centrar el mapa en la ventana."""
    columnas, filas = medidas_del_mapa(estado)
    libre_alto = ALTO - ALTO_HUD - ALTO_AYUDA
    tam = min(ANCHO // columnas, libre_alto // filas)
    x0 = (ANCHO - columnas * tam) // 2
    y0 = ALTO_HUD + (libre_alto - filas * tam) // 2
    return tam, x0, y0


def solido_en_mapa(mapa, col, fila):
    """True si en el mapa base hay bloque o puerta (fuera del mapa cuenta como sólido)."""
    if fila < 0 or fila >= len(mapa) or col < 0 or col >= len(mapa[0]):
        return True
    return mapa[fila][col] in ("#", "D")


def nombre_bloque(mapa, col, fila):
    """Qué imagen usar para el bloque: gris en los bordes del nivel, marrón dentro;
    con 'tapa' si no hay nada encima."""
    es_borde = col == 0 or col == len(mapa[0]) - 1 or fila == len(mapa) - 1
    con_tapa = not solido_en_mapa(mapa, col, fila - 1)
    if es_borde:
        return "Blocks/block_02.png" if con_tapa else "Blocks/block_06.png"
    return "Blocks/block_03.png" if con_tapa else "Blocks/block_07.png"


def dibujar_escalera(pantalla, x, y, tam):
    madera = (214, 168, 98)
    borde = (96, 62, 34)
    izq = x + int(tam * 0.2)
    der = x + int(tam * 0.74)
    ancho_riel = max(4, tam // 10)
    for riel in (izq, der):
        pygame.draw.rect(pantalla, borde, (riel - 1, y, ancho_riel + 2, tam))
        pygame.draw.rect(pantalla, madera, (riel, y, ancho_riel, tam))
    for k in range(4):
        yy = y + int(tam * (0.12 + k * 0.25))
        pygame.draw.rect(
            pantalla, borde, (izq, yy - 1, der - izq + ancho_riel, ancho_riel)
        )
        pygame.draw.rect(
            pantalla, madera, (izq, yy, der - izq + ancho_riel, ancho_riel - 2)
        )


def dibujar_puerta(pantalla, mapa, col, fila, x, y, tam):
    madera = (128, 84, 48)
    oscuro = (78, 50, 28)
    pygame.draw.rect(pantalla, oscuro, (x + 2, y, tam - 4, tam))
    pygame.draw.rect(pantalla, madera, (x + 5, y, tam - 10, tam))
    for k in (1, 2):
        pygame.draw.line(
            pantalla,
            oscuro,
            (x + 5 + k * (tam - 10) // 3, y),
            (x + 5 + k * (tam - 10) // 3, y + tam),
            2,
        )
    if (
        fila + 1 < len(mapa) and mapa[fila + 1][col] != "D"
    ):  # casilla de abajo: cerradura
        pygame.draw.circle(
            pantalla,
            COLOR_ORO,
            (x + int(tam * 0.72), y + int(tam * 0.5)),
            max(4, tam // 9),
        )
        pygame.draw.circle(
            pantalla,
            oscuro,
            (x + int(tam * 0.72), y + int(tam * 0.5)),
            max(2, tam // 20),
        )


def dibujar_mapa(pantalla, estado, t):
    mapa = mapa_del_nivel(estado)
    tam, x0, y0 = medidas_de_dibujo(estado)
    for fila in range(len(mapa)):
        for col in range(len(mapa[0])):
            caracter = mapa[fila][col]
            x, y = x0 + col * tam, y0 + fila * tam
            if caracter == "#":
                pantalla.blit(imagen(nombre_bloque(mapa, col, fila), tam), (x, y))
            elif caracter == "D" and [col, fila] not in estado["puertas_abiertas"]:
                dibujar_puerta(pantalla, mapa, col, fila, x, y, tam)
            elif caracter == "H":
                dibujar_escalera(pantalla, x, y, tam)
            elif caracter == "^":
                pulso = 0.85 + 0.15 * math.sin(t * 5 + col)
                lado = int(tam * pulso)
                halo = pygame.Surface((tam, tam), pygame.SRCALPHA)
                pygame.draw.circle(
                    halo,
                    (255, 60, 60, 70),
                    (tam // 2, tam // 2),
                    int(tam * 0.46 * pulso),
                )
                pantalla.blit(halo, (x, y))
                pantalla.blit(
                    imagen("Environment/environment_05.png", lado),
                    (x + (tam - lado) // 2, y + (tam - lado) // 2),
                )
            elif caracter == "C" and [col, fila] not in estado["monedas_recogidas"]:
                numero = 11 if int(t * 4 + col) % 2 == 0 else 12
                flota = int(math.sin(t * 3 + col) * tam * 0.05)
                lado = int(tam * 0.7)
                pantalla.blit(
                    imagen("Environment/environment_%02d.png" % numero, lado),
                    (x + (tam - lado) // 2, y + (tam - lado) // 2 + flota),
                )
            elif caracter == "G":
                pantalla.blit(imagen("Ground/ground_02.png", tam), (x, y))
                brillo = pygame.Surface((tam, tam), pygame.SRCALPHA)
                brillo.fill((150, 255, 170, int(35 + 35 * math.sin(t * 3))))
                pantalla.blit(brillo, (x, y))


# ------------------------- JUGADORES
def frame_del_jugador(datos, dx, dy, t):
    """Elige el fotograma según lo que está haciendo el personaje."""
    if datos["en_meta"]:
        return FRAME_META[int(t * 3) % 2]
    if datos["en_escalera"]:
        if abs(dy) > 0.05:
            return FRAME_ESCALERA[int(t * 8) % 2]
        return FRAME_ESCALERA[0]
    if not datos["en_suelo"]:
        return FRAMES_AIRE[datos["mira"]]
    if abs(dx) > 0.08:
        return FRAMES_CAMINAR[datos["mira"]][int(t * 10) % 2]
    return FRAME_QUIETO


def dibujar_jugador(pantalla, fuentes, ctx, jugador):
    estado = ctx["estado"]
    datos = estado["jugadores"][clave(jugador)]
    tam, x0, y0 = medidas_de_dibujo(estado)
    vx, vy = ctx["vis"][jugador]
    x = x0 + vx * tam
    y = y0 + vy * tam
    color = COLOR_JUGADOR[jugador]

    # Aro de color bajo los pies (así se distinguen los dos jugadores)
    aro = pygame.Surface((tam, tam), pygame.SRCALPHA)
    pygame.draw.ellipse(
        aro,
        color + (60,),
        (int(tam * 0.1), int(tam * 0.74), int(tam * 0.8), int(tam * 0.22)),
    )
    pygame.draw.ellipse(
        aro,
        color + (255,),
        (int(tam * 0.1), int(tam * 0.74), int(tam * 0.8), int(tam * 0.22)),
        2,
    )
    pantalla.blit(aro, (int(x), int(y)))

    numero = frame_del_jugador(datos, datos["col"] - vx, datos["fila"] - vy, ctx["t"])
    pantalla.blit(sprite_jugador(jugador, numero, tam), (int(x), int(y)))

    # Nickname sobre la cabeza
    etiqueta = fuentes["p"].render(datos["nick"], True, COLOR_TEXTO)
    fondo_et = pygame.Surface(
        (etiqueta.get_width() + 12, etiqueta.get_height() + 4), pygame.SRCALPHA
    )
    pygame.draw.rect(
        fondo_et,
        (10, 12, 24, 170),
        (0, 0, fondo_et.get_width(), fondo_et.get_height()),
        border_radius=8,
    )
    pygame.draw.rect(
        fondo_et,
        color + (255,),
        (0, 0, fondo_et.get_width(), fondo_et.get_height()),
        2,
        border_radius=8,
    )
    fondo_et.blit(etiqueta, (6, 2))
    pantalla.blit(
        fondo_et,
        (
            int(x + tam / 2 - fondo_et.get_width() / 2),
            int(y - fondo_et.get_height() - 2),
        ),
    )


def dibujar_popups(pantalla, fuentes, ctx):
    for p in ctx["popups"]:
        img = fuentes["m"].render(p["texto"], True, p["color"])
        img.set_alpha(max(0, int(255 * (1 - p["t"] / 1.0))))
        pantalla.blit(img, (int(p["x"] - img.get_width() / 2), int(p["y"])))


# ------------------------- HUD
def dibujar_hud(pantalla, fuentes, ctx):
    estado = ctx["estado"]
    panel(pantalla, (0, 0, ANCHO, ALTO_HUD), (8, 10, 22, 205), 0)
    pygame.draw.line(pantalla, (60, 66, 96), (0, ALTO_HUD), (ANCHO, ALTO_HUD), 2)

    # Centro: nivel, tiempo y monedas del equipo
    nombre = NIVELES[estado["nivel"]]["nombre"]
    texto_centrado(pantalla, fuentes["p"], nombre.upper(), ANCHO // 2, 14, COLOR_SUAVE)
    poco = estado["tiempo"] < 30
    color_t = COLOR_ERROR if poco and int(ctx["t"] * 2) % 2 == 0 else COLOR_TEXTO
    texto_centrado(
        pantalla, fuentes["g"], mmss(estado["tiempo"]), ANCHO // 2, 40, color_t
    )
    pantalla.blit(imagen("Environment/environment_11.png", 26), (ANCHO // 2 + 70, 28))
    texto(
        pantalla,
        fuentes["m"],
        str(len(estado["monedas_recogidas"])) + "/" + str(total_monedas(estado)),
        ANCHO // 2 + 100,
        30,
        COLOR_ORO,
    )

    # Lados: nick y vidas de cada jugador
    for jugador in lista_de_jugadores(estado):
        datos = estado["jugadores"][clave(jugador)]
        color = COLOR_JUGADOR[jugador]
        ancho_vidas = VIDAS_INICIALES * 30
        if jugador == 1:
            x_izq = 24
            texto(pantalla, fuentes["m"], datos["nick"], x_izq, 10, color)
        else:
            x_izq = ANCHO - 24 - ancho_vidas
            texto_derecha(pantalla, fuentes["m"], datos["nick"], ANCHO - 24, 10, color)
        for k in range(VIDAS_INICIALES):
            relleno = COLOR_VIDA if k < datos["vidas"] else COLOR_VIDA_VACIA
            corazon(pantalla, x_izq + 13 + k * 30, 51, 11, relleno)


def dibujar_ayuda(pantalla, fuentes, estado):
    y0 = ALTO - ALTO_AYUDA
    panel(pantalla, (0, y0, ANCHO, ALTO_AYUDA), (8, 10, 22, 205), 0)
    pygame.draw.line(pantalla, (60, 66, 96), (0, y0), (ANCHO, y0), 2)
    if estado["modo"] == "cooperativo":
        texto_centrado(
            pantalla,
            fuentes["p"],
            "J1: FLECHAS mover / saltar / escalera    M abrir puerta",
            ANCHO // 2,
            y0 + 15,
            COLOR_JUGADOR[1],
        )
        texto_centrado(
            pantalla,
            fuentes["p"],
            "J2: A D W S mover / saltar / escalera    E abrir puerta        ESC = menu",
            ANCHO // 2,
            y0 + 38,
            COLOR_JUGADOR[2],
        )
    else:
        texto_centrado(
            pantalla,
            fuentes["p"],
            "FLECHAS o A D W S: mover / saltar / escalera    M o E: abrir puerta",
            ANCHO // 2,
            y0 + 15,
            COLOR_TEXTO,
        )
        texto_centrado(
            pantalla, fuentes["p"], "ESC = menu", ANCHO // 2, y0 + 38, COLOR_SUAVE
        )


# ------------------------- PANTALLAS
def dibujar_menu(pantalla, fuentes, ctx):
    dibujar_fondo(pantalla, FONDO_MENU, True, ctx["t"], True)
    panel(pantalla, (0, 0, ANCHO, ALTO), (0, 0, 0, 70), 0)
    texto_centrado(
        pantalla, fuentes["t"], "THE LAST PLATFORM", ANCHO // 2, 170, COLOR_TEXTO, True
    )
    texto_centrado(
        pantalla,
        fuentes["m"],
        "cooperativo de plataformas",
        ANCHO // 2,
        225,
        COLOR_SUAVE,
        True,
    )
    opciones = [
        ("1", "Solitario", COLOR_JUGADOR[1]),
        ("2", "Cooperativo", COLOR_JUGADOR[2]),
        ("3", "Salir", COLOR_SUAVE),
    ]
    for k, (tecla, nombre, color) in enumerate(opciones):
        cy = 330 + k * 70
        panel(pantalla, (ANCHO // 2 - 190, cy - 27, 380, 54), (10, 12, 26, 190))
        pygame.draw.rect(
            pantalla, color, (ANCHO // 2 - 190, cy - 27, 380, 54), 2, border_radius=14
        )
        texto_centrado(
            pantalla, fuentes["g"], tecla + "   " + nombre, ANCHO // 2, cy, color
        )
    texto_centrado(
        pantalla, fuentes["p"], "Equipo ROR", ANCHO // 2, ALTO - 30, COLOR_SUAVE, True
    )


def dibujar_nick(pantalla, fuentes, ctx):
    dibujar_fondo(pantalla, FONDO_MENU, True, ctx["t"], True)
    panel(pantalla, (0, 0, ANCHO, ALTO), (0, 0, 0, 120), 0)
    numero = ctx["jugador_nick"]
    color = COLOR_JUGADOR[numero]
    texto_centrado(
        pantalla,
        fuentes["g"],
        "Nickname del Jugador " + str(numero),
        ANCHO // 2,
        220,
        color,
        True,
    )
    texto_centrado(
        pantalla,
        fuentes["p"],
        "de 1 a 12 caracteres",
        ANCHO // 2,
        262,
        COLOR_SUAVE,
        True,
    )
    panel(pantalla, (ANCHO // 2 - 220, 300, 440, 60), (10, 12, 26, 210))
    pygame.draw.rect(
        pantalla, color, (ANCHO // 2 - 220, 300, 440, 60), 2, border_radius=14
    )
    cursor = "_" if int(ctx["t"] * 2) % 2 == 0 else " "
    texto_centrado(
        pantalla, fuentes["g"], ctx["buffer"] + cursor, ANCHO // 2, 330, COLOR_TEXTO
    )
    texto_centrado(
        pantalla, fuentes["m"], ctx["error"], ANCHO // 2, 400, COLOR_ERROR, True
    )
    texto_centrado(
        pantalla,
        fuentes["p"],
        "ENTER = aceptar     ESC = volver al menu",
        ANCHO // 2,
        ALTO - 40,
        COLOR_SUAVE,
        True,
    )


def dibujar_juego(pantalla, fuentes, ctx):
    estado = ctx["estado"]
    dibujar_fondo(pantalla, FONDOS_NIVEL[estado["nivel"]], False, ctx["t"], False)
    panel(
        pantalla, (0, 0, ANCHO, ALTO), (0, 0, 0, 55), 0
    )  # oscurece un poco: se lee mejor
    dibujar_mapa(pantalla, estado, ctx["t"])
    for jugador in lista_de_jugadores(estado):
        dibujar_jugador(pantalla, fuentes, ctx, jugador)
    dibujar_popups(pantalla, fuentes, ctx)
    dibujar_hud(pantalla, fuentes, ctx)
    dibujar_ayuda(pantalla, fuentes, estado)
    if ctx["flash"] > 0:
        capa = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
        capa.fill((255, 40, 40, int(110 * ctx["flash"] / 0.25)))
        pantalla.blit(capa, (0, 0))


def dibujar_fin(pantalla, fuentes, ctx):
    estado = ctx["estado"]
    gano = estado["resultado"] == "victoria"
    color = COLOR_OK if gano else COLOR_ERROR
    panel(pantalla, (0, 0, ANCHO, ALTO), (0, 0, 0, 140), 0)
    panel(pantalla, (ANCHO // 2 - 400, 190, 800, 300), (12, 14, 30, 235), 22)
    pygame.draw.rect(
        pantalla, color, (ANCHO // 2 - 400, 190, 800, 300), 3, border_radius=22
    )
    titulo = "¡VICTORIA!" if gano else "DERROTA"
    texto_centrado(pantalla, fuentes["t"], titulo, ANCHO // 2, 245, color, True)
    y = 305
    for linea in lineas_ajustadas(
        fuentes["m"], describir_resultado(estado["resultado"], estado), 720
    ):
        texto_centrado(pantalla, fuentes["m"], linea, ANCHO // 2, y, COLOR_TEXTO)
        y += 32
    resumen = (
        "Monedas: "
        + str(len(estado["monedas_recogidas"]))
        + "/"
        + str(total_monedas(estado))
    )
    resumen += "     Tiempo restante: " + mmss(estado["tiempo"])
    texto_centrado(pantalla, fuentes["m"], resumen, ANCHO // 2, y + 14, COLOR_ORO)
    texto_centrado(
        pantalla,
        fuentes["m"],
        "1 = jugar de nuevo        2 = menu",
        ANCHO // 2,
        450,
        COLOR_TEXTO,
    )


def dibujar(pantalla, fuentes, ctx):
    if ctx["pantalla"] == "menu":
        dibujar_menu(pantalla, fuentes, ctx)
    elif ctx["pantalla"] == "nick":
        dibujar_nick(pantalla, fuentes, ctx)
    else:
        dibujar_juego(pantalla, fuentes, ctx)
        if ctx["pantalla"] == "fin":
            dibujar_fin(pantalla, fuentes, ctx)


# ------------------------- TECLADO (solo decide qué hacer; las reglas son de game_logic)
def nickname_valido(nick, otro_nick):
    """De 1 a 12 caracteres y distinto del nick del otro jugador."""
    return len(nick) >= 1 and len(nick) <= 12 and nick != otro_nick


def acciones_de_jugador(estado, jugador, activas):
    """Convierte las teclas pulsadas en acciones de game_logic para ese jugador.
    En solitario valen los dos juegos de teclas."""
    if estado["modo"] == "solitario":
        juegos = [CONTROLES[1], CONTROLES[2]]
    else:
        juegos = [CONTROLES[jugador]]

    def pulsada(nombre):
        return any(juego[nombre] in activas for juego in juegos)

    datos = estado["jugadores"][clave(jugador)]
    acciones = []
    if pulsada("der"):
        acciones.append("avanzar")
    if pulsada("izq"):
        acciones.append("retroceder")
    if pulsada("arriba"):
        # en una escalera sube; fuera de ella salta
        acciones.append("subir" if datos["en_escalera"] else "saltar")
    if pulsada("abajo"):
        acciones.append("bajar")
    if pulsada("puerta"):
        acciones.append("abrir puerta")
    return acciones


def iniciar_partida(ctx):
    estado = crear_estado(ctx["modo"], ctx["nick1"], ctx["nick2"])
    ctx["estado"] = estado
    ctx["vis"] = {}
    for jugador in lista_de_jugadores(estado):
        datos = estado["jugadores"][clave(jugador)]
        ctx["vis"][jugador] = [float(datos["col"]), float(datos["fila"])]
    ctx["popups"] = []
    ctx["flash"] = 0.0
    ctx["acum"] = 0.0
    ctx["pendientes"] = set()
    ctx["pantalla"] = "juego"


def manejar_nick(ctx, evento):
    numero = ctx["jugador_nick"]
    otro = ctx["nick1"] if numero == 2 else ""
    if evento.key == pygame.K_ESCAPE:
        ctx["pantalla"] = "menu"
    elif evento.key == pygame.K_BACKSPACE:
        ctx["buffer"] = ctx["buffer"][:-1]
    elif evento.key == pygame.K_RETURN:
        nick = ctx["buffer"]
        if nickname_valido(nick, otro):
            ctx["error"] = ""
            ctx["buffer"] = ""
            if numero == 1:
                ctx["nick1"] = nick
                if ctx["modo"] == "cooperativo":
                    ctx["jugador_nick"] = 2
                else:
                    iniciar_partida(ctx)
            else:
                ctx["nick2"] = nick
                iniciar_partida(ctx)
        elif nick == otro and otro != "":
            ctx["error"] = "El nickname debe ser distinto al del Jugador 1."
        else:
            ctx["error"] = "Nickname no válido: usa de 1 a 12 caracteres."
    elif (
        evento.unicode != ""
        and evento.unicode.isprintable()
        and len(ctx["buffer"]) < 12
    ):
        ctx["buffer"] = ctx["buffer"] + evento.unicode


def manejar_tecla(ctx, evento):
    """Devuelve False si hay que cerrar el programa."""
    tecla = evento.unicode
    if ctx["pantalla"] == "menu":
        if tecla == "1" or tecla == "2":
            _, ctx["modo"] = validar_modo(tecla)
            ctx["nick1"], ctx["nick2"] = "", None
            ctx["jugador_nick"], ctx["buffer"], ctx["error"] = 1, "", ""
            ctx["pantalla"] = "nick"
        elif tecla == "3" or evento.key == pygame.K_ESCAPE:
            return False
    elif ctx["pantalla"] == "nick":
        manejar_nick(ctx, evento)
    elif ctx["pantalla"] == "juego":
        if evento.key == pygame.K_ESCAPE:
            ctx["pantalla"] = "menu"
        elif evento.key in TECLAS_JUEGO:
            ctx["pendientes"].add(evento.key)  # para no perder toques muy cortos
    elif ctx["pantalla"] == "fin":
        if tecla == "1":
            iniciar_partida(ctx)
        elif tecla == "2" or evento.key == pygame.K_ESCAPE:
            ctx["pantalla"] = "menu"
    return True


# ------------------------- ACTUALIZAR (cada fotograma)
def agregar_popup(ctx, cadena, x, y, color):
    ctx["popups"].append({"texto": cadena, "x": x, "y": y, "t": 0.0, "color": color})


def procesar_eventos(ctx):
    """Efectos visuales de lo que pasó en el último tick."""
    estado = ctx["estado"]
    tam, x0, y0 = medidas_de_dibujo(estado)
    for evento in estado["eventos"]:
        jugador = evento["jugador"]
        vx, vy = ctx["vis"][jugador]
        px = x0 + vx * tam + tam / 2
        py = y0 + vy * tam - tam * 0.6
        if evento["tipo"] == "moneda":
            agregar_popup(ctx, "+1", px, py, COLOR_ORO)
        elif evento["tipo"] in ("trampa", "vacio"):
            agregar_popup(ctx, "-1 vida", px, py, COLOR_ERROR)
            ctx["flash"] = 0.25
            datos = estado["jugadores"][clave(jugador)]
            ctx["vis"][jugador] = [float(datos["col"]), float(datos["fila"])]
        elif evento["tipo"] == "puerta":
            agregar_popup(ctx, "Puerta abierta", px, py, COLOR_OK)


def actualizar_juego(ctx, dt, pulsadas):
    estado = ctx["estado"]
    if estado["resultado"] == "continua":
        ctx["acum"] += dt
        while ctx["acum"] >= TICK and estado["resultado"] == "continua":
            ctx["acum"] -= TICK
            activas = {tecla for tecla in TECLAS_JUEGO if pulsadas[tecla]} | ctx[
                "pendientes"
            ]
            ctx["pendientes"] = set()
            acciones = {
                j: acciones_de_jugador(estado, j, activas)
                for j in lista_de_jugadores(estado)
            }
            procesar_tick(estado, acciones)
            procesar_eventos(ctx)
        if estado["resultado"] != "continua":
            ctx["pantalla"] = "fin"

    # Movimiento suave: el dibujo "persigue" la casilla que dice la lógica
    for jugador in lista_de_jugadores(estado):
        datos = estado["jugadores"][clave(jugador)]
        vis = ctx["vis"][jugador]
        for i, objetivo in ((0, datos["col"]), (1, datos["fila"])):
            if abs(objetivo - vis[i]) > 4:
                vis[i] = float(objetivo)
            else:
                vis[i] += (objetivo - vis[i]) * min(1.0, dt * 16)

    for p in ctx["popups"]:
        p["t"] += dt
        p["y"] -= 45 * dt
    ctx["popups"] = [p for p in ctx["popups"] if p["t"] < 1.0]
    ctx["flash"] = max(0.0, ctx["flash"] - dt)


# ------------------------- PROGRAMA PRINCIPAL
def main():
    pygame.init()
    pantalla = pygame.display.set_mode((ANCHO, ALTO))
    pygame.display.set_caption("The Last Platform")
    nombres = "verdana,arial,dejavusans,liberationsans"
    fuentes = {
        "t": pygame.font.SysFont(nombres, 62, bold=True),
        "g": pygame.font.SysFont(nombres, 38, bold=True),
        "m": pygame.font.SysFont(nombres, 26, bold=True),
        "p": pygame.font.SysFont(nombres, 17, bold=True),
    }
    reloj = pygame.time.Clock()
    ctx = {
        "pantalla": "menu",
        "modo": None,
        "nick1": "",
        "nick2": None,
        "jugador_nick": 1,
        "buffer": "",
        "error": "",
        "estado": None,
        "vis": {},
        "popups": [],
        "flash": 0.0,
        "acum": 0.0,
        "pendientes": set(),
        "t": 0.0,
    }

    corriendo = True
    while corriendo:
        dt = min(reloj.tick(60) / 1000.0, 0.1)
        ctx["t"] += dt
        for evento in pygame.event.get():
            if evento.type == pygame.QUIT:
                corriendo = False
            elif evento.type == pygame.KEYDOWN:
                if not manejar_tecla(ctx, evento):
                    corriendo = False
        if ctx["pantalla"] in ("juego", "fin"):
            actualizar_juego(ctx, dt, pygame.key.get_pressed())
        dibujar(pantalla, fuentes, ctx)
        pygame.display.flip()
    pygame.quit()


if __name__ == "__main__":
    main()

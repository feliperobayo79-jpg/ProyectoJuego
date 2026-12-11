# juego_grafico.py · Juego con pygame · The Last Platform (equipo ROR)
# Es el front del juego: dibuja y lee el teclado. NO tiene reglas propias: todo
# lo que pasa (movimiento, gravedad, trampas, puertas, palancas, rejas, monedas,
# jefe, tiempo, cambio de nivel y resultado) lo decide game_logic.py. Se ejecuta con:  python juego_grafico.py
# Instalar:  pip install pygame
# Necesita la carpeta "assets" junto a este archivo (viene en assets.zip).

import colorsys
import math
import os
import random
import pygame

import red_grafica
from game_logic import (
    NIVEL_FINAL,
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
    progreso_del_nivel,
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
FONDOS_NIVEL = {1: "planet_3_2.png", 2: "planet_3_2.png", 3: "double_planet_0.png"}


def fondo_del_nivel(nivel):
    """Fondo del nivel; si un nivel no tiene uno propio, usa el del nivel 1."""
    return FONDOS_NIVEL.get(nivel, FONDOS_NIVEL[1])


COLOR_TEXTO = (240, 240, 248)
COLOR_SUAVE = (160, 166, 190)
COLOR_OK = (110, 225, 140)
COLOR_ERROR = (255, 110, 110)
COLOR_VIDA = (255, 90, 110)
COLOR_VIDA_VACIA = (70, 74, 96)
COLOR_ORO = (255, 205, 70)
COLOR_JUGADOR = {1: (90, 170, 255), 2: (255, 175, 70)}
COLOR_JEFE = (150, 70, 200)
COLOR_JEFE_FURIA = (230, 50, 60)
IMAGEN_JEFE = (
    "jefe.png"  # opcional: si está en assets se usa; si no, se dibuja con figuras
)
TONO_JUGADOR = {1: 0.60, 2: 0.13}  # tono (0 a 1) al que se tiñe el gorro verde

# Controles: en cooperativo cada jugador usa los suyos; en solitario valen los dos.
# Esperar = no pulsar ninguna tecla (la lógica sigue avanzando sola cada tick),
# así la X queda libre para atacar.
CONTROLES = {
    1: {
        "izq": pygame.K_LEFT,
        "der": pygame.K_RIGHT,
        "arriba": pygame.K_UP,
        "abajo": pygame.K_DOWN,
        "puerta": pygame.K_m,
        "atacar": pygame.K_n,
    },
    2: {
        "izq": pygame.K_a,
        "der": pygame.K_d,
        "arriba": pygame.K_w,
        "abajo": pygame.K_s,
        "puerta": pygame.K_e,
        "atacar": pygame.K_x,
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
    return mapa[fila][col] in ("#", "D", "R")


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


def dibujar_palanca(pantalla, x, y, tam, activada, t):
    """Palanca: base y palo inclinado a la izquierda (apagada) o a la derecha (activada)."""
    base_color = (90, 96, 120)
    pygame.draw.rect(
        pantalla,
        base_color,
        (x + int(tam * 0.2), y + int(tam * 0.78), int(tam * 0.6), int(tam * 0.18)),
        border_radius=4,
    )
    cx, cy = x + tam // 2, y + int(tam * 0.8)
    angulo = 0.6 if activada else -0.6
    punta = (
        cx + int(math.sin(angulo) * tam * 0.5),
        cy - int(math.cos(angulo) * tam * 0.5),
    )
    pygame.draw.line(pantalla, (200, 200, 210), (cx, cy), punta, max(3, tam // 10))
    color = COLOR_OK if activada else COLOR_ERROR
    if not activada:
        halo = pygame.Surface((tam, tam), pygame.SRCALPHA)
        pygame.draw.circle(
            halo,
            color + (int(60 + 40 * math.sin(t * 4)),),
            (punta[0] - x, punta[1] - y),
            tam // 4,
        )
        pantalla.blit(halo, (x, y))
    pygame.draw.circle(pantalla, color, punta, max(4, tam // 7))


def dibujar_reja(pantalla, x, y, tam):
    """Reja cerrada: barrotes de metal."""
    oscuro = (50, 54, 70)
    metal = (170, 176, 196)
    pygame.draw.rect(pantalla, (20, 22, 34), (x + 2, y, tam - 4, tam))
    for k in range(4):
        bx = x + int(tam * (0.14 + k * 0.24))
        pygame.draw.rect(pantalla, oscuro, (bx - 1, y, max(4, tam // 9) + 2, tam))
        pygame.draw.rect(pantalla, metal, (bx, y, max(4, tam // 9), tam))
    for yy in (y + int(tam * 0.2), y + int(tam * 0.75)):
        pygame.draw.rect(pantalla, metal, (x + 2, yy, tam - 4, max(3, tam // 12)))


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
            elif caracter == "L":
                dibujar_palanca(
                    pantalla, x, y, tam, [col, fila] in estado["palancas_activadas"], t
                )
            elif caracter == "R" and not estado["rejas_abiertas"]:
                dibujar_reja(pantalla, x, y, tam)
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

    # Golpe: arco blanco hacia donde mira (dura un instante)
    golpe = ctx["ataques"].get(jugador, 0.0)
    if golpe > 0:
        lado = 1 if datos["mira"] == "derecha" else -1
        capa = pygame.Surface((tam * 3, tam * 2), pygame.SRCALPHA)
        alfa = int(230 * golpe / 0.2)
        centro_x = tam * 3 // 2
        for k in range(3):
            radio = int(tam * (0.7 + k * 0.35))
            rect = (centro_x - radio, tam - radio, radio * 2, radio * 2)
            if lado == 1:
                pygame.draw.arc(
                    capa, (255, 255, 255, alfa), rect, -0.9, 0.9, max(2, tam // 12)
                )
            else:
                pygame.draw.arc(
                    capa,
                    (255, 255, 255, alfa),
                    rect,
                    math.pi - 0.9,
                    math.pi + 0.9,
                    max(2, tam // 12),
                )
        pantalla.blit(
            capa,
            (int(x + tam / 2 - centro_x + lado * tam * 0.4), int(y + tam / 2 - tam)),
        )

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


# ------------------------- JEFE (nivel 3)
def imagen_jefe(lado):
    """Imagen del jefe si existe assets/jefe.png; si no, None (se dibuja con figuras)."""
    llave = ("jefe", lado)
    if llave not in CACHE:
        ruta = os.path.join(ASSETS, IMAGEN_JEFE)
        img = None
        if os.path.exists(ruta):
            try:
                img = pygame.image.load(ruta).convert_alpha()
                img = pygame.transform.smoothscale(img, (lado, lado))
            except pygame.error:
                img = None
        CACHE[llave] = img
    return CACHE[llave]


def dibujar_jefe(pantalla, fuentes, ctx):
    """Dibuja al jefe (más grande que una casilla, apoyado en su casilla) y su vida."""
    estado = ctx["estado"]
    jefe = estado["jefe"]
    if jefe is None:
        return
    tam, x0, y0 = medidas_de_dibujo(estado)
    vx, vy = ctx["vis_jefe"]
    lado = int(tam * 1.7)
    cx = x0 + vx * tam + tam / 2
    abajo = y0 + (vy + 1) * tam
    t = ctx["t"]

    if jefe["derrotado"]:
        # Se desvanece hundiéndose en el suelo
        ctx["jefe_fin"] = min(1.0, ctx["jefe_fin"] + 0.01)
        if ctx["jefe_fin"] >= 1.0:
            return
    alfa = int(255 * (1 - ctx["jefe_fin"]))
    rebote = (
        0
        if jefe["derrotado"]
        else int(math.sin(t * (9 if jefe["furia"] else 5)) * tam * 0.06)
    )
    temblor = int(math.sin(t * 60) * tam * 0.08) if ctx["jefe_golpe"] > 0 else 0
    capa = pygame.Surface((lado, lado), pygame.SRCALPHA)

    img = imagen_jefe(lado)
    if img is not None:
        capa.blit(
            (
                img
                if jefe["direccion"] == "izquierda"
                else pygame.transform.flip(img, True, False)
            ),
            (0, 0),
        )
    else:
        color = COLOR_JEFE_FURIA if jefe["furia"] else COLOR_JEFE
        oscuro = tuple(max(0, c - 70) for c in color)
        # cuernos
        for s in (-1, 1):
            pygame.draw.polygon(
                capa,
                (235, 225, 200),
                [
                    (lado // 2 + s * int(lado * 0.18), int(lado * 0.3)),
                    (lado // 2 + s * int(lado * 0.42), int(lado * 0.02)),
                    (lado // 2 + s * int(lado * 0.3), int(lado * 0.36)),
                ],
            )
        # cuerpo
        pygame.draw.ellipse(
            capa,
            oscuro,
            (int(lado * 0.06), int(lado * 0.2), int(lado * 0.88), int(lado * 0.8)),
        )
        pygame.draw.ellipse(
            capa,
            color,
            (int(lado * 0.1), int(lado * 0.22), int(lado * 0.8), int(lado * 0.72)),
        )
        # ojos (miran hacia donde camina)
        mira = -1 if jefe["direccion"] == "izquierda" else 1
        brillo_ojo = (255, 240, 90) if not jefe["furia"] else (255, 255, 255)
        for s in (-1, 1):
            ox = lado // 2 + s * int(lado * 0.15) + mira * int(lado * 0.05)
            oy = int(lado * 0.46)
            pygame.draw.circle(capa, (20, 10, 30), (ox, oy), int(lado * 0.09))
            pygame.draw.circle(
                capa, brillo_ojo, (ox + mira * int(lado * 0.02), oy), int(lado * 0.05)
            )
        # boca con dientes
        boca = (int(lado * 0.3), int(lado * 0.66), int(lado * 0.4), int(lado * 0.14))
        pygame.draw.rect(capa, (30, 10, 20), boca, border_radius=6)
        for k in range(4):
            dx = boca[0] + int(boca[2] * (0.12 + k * 0.25))
            pygame.draw.polygon(
                capa,
                (245, 245, 235),
                [
                    (dx, boca[1]),
                    (dx + int(lado * 0.05), boca[1]),
                    (dx + int(lado * 0.025), boca[1] + int(lado * 0.06)),
                ],
            )
    if ctx["jefe_golpe"] > 0:  # parpadeo blanco al recibir un golpe
        blanco = pygame.Surface((lado, lado), pygame.SRCALPHA)
        blanco.fill((150, 150, 150, 0))
        capa.blit(blanco, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    if jefe["derrotado"]:
        capa.set_alpha(alfa)
    if jefe["furia"] and not jefe["derrotado"]:
        aura = pygame.Surface((lado + 20, lado + 20), pygame.SRCALPHA)
        pygame.draw.ellipse(
            aura,
            (255, 60, 60, int(60 + 40 * math.sin(t * 8))),
            (0, 10, lado + 20, lado + 10),
        )
        pantalla.blit(aura, (int(cx - lado / 2 - 10), int(abajo - lado - 10)))
    pantalla.blit(capa, (int(cx - lado / 2 + temblor), int(abajo - lado + rebote)))

    # Barra de vida sobre el jefe
    if not jefe["derrotado"]:
        ancho = int(tam * 1.8)
        bx, by = int(cx - ancho / 2), int(abajo - lado - 14)
        pygame.draw.rect(
            pantalla, (20, 20, 30), (bx - 2, by - 2, ancho + 4, 10), border_radius=4
        )
        lleno = int(ancho * jefe["vida"] / jefe["vida_max"])
        color_barra = COLOR_JEFE_FURIA if jefe["furia"] else COLOR_OK
        pygame.draw.rect(pantalla, color_barra, (bx, by, lleno, 6), border_radius=3)


def dibujar_barra_jefe(pantalla, fuentes, estado, t):
    """Barra grande de vida del jefe bajo el HUD."""
    jefe = estado["jefe"]
    if jefe is None:
        return
    ancho, alto = 420, 18
    x, y = ANCHO // 2 - ancho // 2, ALTO_HUD + 10
    panel(pantalla, (x - 12, y - 6, ancho + 24, alto + 30), (8, 10, 22, 190), 10)
    if jefe["derrotado"]:
        texto_centrado(
            pantalla,
            fuentes["p"],
            "JEFE DERROTADO: ¡vayan a la meta!",
            ANCHO // 2,
            y + 18,
            COLOR_OK,
        )
        return
    color = COLOR_JEFE_FURIA if jefe["furia"] else COLOR_JEFE
    pygame.draw.rect(
        pantalla, (40, 40, 56), (x, y + 18, ancho, alto - 6), border_radius=6
    )
    pygame.draw.rect(
        pantalla,
        color,
        (x, y + 18, int(ancho * jefe["vida"] / jefe["vida_max"]), alto - 6),
        border_radius=6,
    )
    nombre = (
        jefe["nombre"].upper() + "  " + str(jefe["vida"]) + "/" + str(jefe["vida_max"])
    )
    if jefe["furia"]:
        nombre += "  ¡FURIA!"
    color_t = COLOR_JEFE_FURIA if jefe["furia"] and int(t * 4) % 2 == 0 else COLOR_TEXTO
    texto_centrado(pantalla, fuentes["p"], nombre, ANCHO // 2, y + 6, color_t)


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
    progreso = progreso_del_nivel(estado)
    nombre = (
        progreso["nombre"]
        + "  ("
        + str(progreso["nivel"])
        + "/"
        + str(progreso["niveles"])
        + ")"
    )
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
    # Palancas del nivel (solo si el nivel tiene)
    if progreso["total_palancas"] > 0:
        color_p = COLOR_OK if progreso["rejas_abiertas"] else COLOR_TEXTO
        texto_derecha(
            pantalla,
            fuentes["p"],
            "Palancas "
            + str(progreso["palancas"])
            + "/"
            + str(progreso["total_palancas"]),
            ANCHO // 2 - 70,
            38,
            color_p,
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


def dibujar_ayuda(pantalla, fuentes, estado, en_red=False):
    y0 = ALTO - ALTO_AYUDA
    panel(pantalla, (0, y0, ANCHO, ALTO_AYUDA), (8, 10, 22, 205), 0)
    pygame.draw.line(pantalla, (60, 66, 96), (0, y0), (ANCHO, y0), 2)
    if estado["modo"] == "cooperativo" and not en_red:
        texto_centrado(
            pantalla,
            fuentes["p"],
            "J1: FLECHAS mover/saltar/escalera   M puerta/palanca   N atacar",
            ANCHO // 2,
            y0 + 15,
            COLOR_JUGADOR[1],
        )
        texto_centrado(
            pantalla,
            fuentes["p"],
            "J2: A D W S mover/saltar/escalera   E puerta/palanca   X atacar   ESC menu",
            ANCHO // 2,
            y0 + 38,
            COLOR_JUGADOR[2],
        )
    else:
        texto_centrado(
            pantalla,
            fuentes["p"],
            "FLECHAS o A D W S: mover/saltar/escalera   M o E: puerta/palanca   X o N: atacar",
            ANCHO // 2,
            y0 + 15,
            COLOR_TEXTO,
        )
        texto_centrado(
            pantalla,
            fuentes["p"],
            "Sin pulsar teclas = esperar        ESC = menu",
            ANCHO // 2,
            y0 + 38,
            COLOR_SUAVE,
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
        "cooperativo de plataformas  ·  3 niveles y un jefe final",
        ANCHO // 2,
        225,
        COLOR_SUAVE,
        True,
    )
    opciones = [
        ("1", "Solitario", COLOR_JUGADOR[1]),
        ("2", "Cooperativo local", COLOR_JUGADOR[2]),
        ("3", "Crear sala LAN", COLOR_OK),
        ("4", "Unirse a sala LAN", COLOR_OK),
        ("5", "Salir", COLOR_SUAVE),
    ]
    for k, (tecla, nombre, color) in enumerate(opciones):
        cy = 300 + k * 64
        panel(pantalla, (ANCHO // 2 - 230, cy - 27, 460, 54), (10, 12, 26, 190))
        pygame.draw.rect(
            pantalla, color, (ANCHO // 2 - 230, cy - 27, 460, 54), 2, border_radius=14
        )
        texto_centrado(
            pantalla, fuentes["m"], tecla + "   " + nombre, ANCHO // 2, cy, color
        )
    if ctx["aviso"]:
        texto_centrado(
            pantalla,
            fuentes["p"],
            ctx["aviso"],
            ANCHO // 2,
            ALTO - 70,
            COLOR_ERROR,
            True,
        )
    texto_centrado(
        pantalla, fuentes["p"], "Equipo ROR", ANCHO // 2, ALTO - 30, COLOR_SUAVE, True
    )


def dibujar_nick(
    pantalla, fuentes, ctx, titulo=None, subtitulo="de 1 a 12 caracteres", color=None
):
    dibujar_fondo(pantalla, FONDO_MENU, True, ctx["t"], True)
    panel(pantalla, (0, 0, ANCHO, ALTO), (0, 0, 0, 120), 0)
    numero = ctx["jugador_nick"]
    color = color or COLOR_JUGADOR[numero]
    texto_centrado(
        pantalla,
        fuentes["g"],
        titulo or "Nickname del Jugador " + str(numero),
        ANCHO // 2,
        220,
        color,
        True,
    )
    texto_centrado(
        pantalla,
        fuentes["p"],
        subtitulo,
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


def dibujar_entrada(pantalla, fuentes, ctx):
    """Pide la IP del servidor o el código de la sala (Jugador 2 en LAN)."""
    if ctx["campo"] == "ip":
        titulo = "IP del servidor"
        subtitulo = "La que muestra el Jugador 1 (vacio = esta misma computadora)"
    else:
        titulo = "Código de la sala"
        subtitulo = "4 caracteres que muestra el Jugador 1"
    dibujar_nick(pantalla, fuentes, ctx, titulo, subtitulo, COLOR_JUGADOR[2])


def dibujar_espera(pantalla, fuentes, ctx):
    dibujar_fondo(pantalla, FONDO_MENU, True, ctx["t"], True)
    panel(pantalla, (0, 0, ANCHO, ALTO), (0, 0, 0, 120), 0)
    sesion = ctx["sesion"]
    puntos = "." * (int(ctx["t"] * 2) % 4)
    if ctx["red"] == "host":
        texto_centrado(
            pantalla,
            fuentes["g"],
            "Sala creada",
            ANCHO // 2,
            150,
            COLOR_JUGADOR[1],
            True,
        )
        texto_centrado(
            pantalla,
            fuentes["p"],
            "Dile al Jugador 2 esta IP y este código",
            ANCHO // 2,
            200,
            COLOR_SUAVE,
            True,
        )
        caja = (ANCHO // 2 - 220, 250, 440, 110)
        panel(pantalla, caja, (10, 12, 26, 210))
        pygame.draw.rect(pantalla, COLOR_ORO, caja, 2, border_radius=14)
        texto_centrado(
            pantalla, fuentes["t"], sesion.codigo, ANCHO // 2, 305, COLOR_ORO
        )
        texto_centrado(
            pantalla,
            fuentes["m"],
            "IP: " + sesion.ip,
            ANCHO // 2,
            410,
            COLOR_TEXTO,
            True,
        )
        texto_centrado(
            pantalla,
            fuentes["m"],
            "Esperando al Jugador 2" + puntos,
            ANCHO // 2,
            480,
            COLOR_SUAVE,
            True,
        )
        texto_centrado(
            pantalla,
            fuentes["p"],
            "Los dos deben estar en la misma red.  Puerto " + str(sesion.servidor.port),
            ANCHO // 2,
            530,
            COLOR_SUAVE,
            True,
        )
    else:
        if sesion.fase == "conectando":
            linea = "Conectando a " + sesion.ip + puntos
        else:
            linea = "Dentro de la sala de " + sesion.nick_j1
        texto_centrado(
            pantalla, fuentes["g"], linea, ANCHO // 2, 280, COLOR_JUGADOR[2], True
        )
        if sesion.fase != "conectando":
            texto_centrado(
                pantalla,
                fuentes["m"],
                "Esperando que empiece la partida" + puntos,
                ANCHO // 2,
                340,
                COLOR_SUAVE,
                True,
            )
    texto_centrado(
        pantalla,
        fuentes["p"],
        "ESC = cancelar",
        ANCHO // 2,
        ALTO - 40,
        COLOR_SUAVE,
        True,
    )


def dibujar_juego(pantalla, fuentes, ctx):
    estado = ctx["estado"]
    dibujar_fondo(pantalla, fondo_del_nivel(estado["nivel"]), False, ctx["t"], False)
    panel(
        pantalla, (0, 0, ANCHO, ALTO), (0, 0, 0, 55), 0
    )  # oscurece un poco: se lee mejor
    dibujar_mapa(pantalla, estado, ctx["t"])
    dibujar_jefe(pantalla, fuentes, ctx)
    for jugador in lista_de_jugadores(estado):
        dibujar_jugador(pantalla, fuentes, ctx, jugador)
    dibujar_popups(pantalla, fuentes, ctx)
    dibujar_hud(pantalla, fuentes, ctx)
    dibujar_barra_jefe(pantalla, fuentes, estado, ctx["t"])
    dibujar_ayuda(pantalla, fuentes, estado, ctx["sesion"] is not None)
    if ctx["banner"] > 0 and ctx["pantalla"] == "juego":
        alfa = int(220 * min(1.0, ctx["banner"]))
        capa = pygame.Surface((ANCHO, 120), pygame.SRCALPHA)
        capa.fill((6, 8, 20, alfa))
        pantalla.blit(capa, (0, ALTO // 2 - 60))
        nombre = NIVELES[estado["nivel"]]["nombre"]
        texto_centrado(
            pantalla,
            fuentes["g"],
            nombre.upper(),
            ANCHO // 2,
            ALTO // 2 - 14,
            COLOR_TEXTO,
            True,
        )
        texto_centrado(
            pantalla,
            fuentes["p"],
            "Nivel "
            + str(estado["nivel"])
            + " de "
            + str(NIVEL_FINAL)
            + "  ·  300 segundos",
            ANCHO // 2,
            ALTO // 2 + 30,
            COLOR_SUAVE,
        )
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
    monedas = sum(
        estado["jugadores"][clave(j)]["monedas"] for j in lista_de_jugadores(estado)
    )
    resumen = "Monedas totales: " + str(monedas)
    resumen += "     Nivel " + str(estado["nivel"]) + "/" + str(NIVEL_FINAL)
    resumen += "     Tiempo: " + mmss(estado["tiempo"])
    texto_centrado(pantalla, fuentes["m"], resumen, ANCHO // 2, y + 14, COLOR_ORO)
    texto_centrado(
        pantalla,
        fuentes["m"],
        (
            "2 = menu"
            if ctx["sesion"] is not None
            else "1 = jugar de nuevo        2 = menu"
        ),
        ANCHO // 2,
        450,
        COLOR_TEXTO,
    )


def dibujar(pantalla, fuentes, ctx):
    if ctx["pantalla"] == "menu":
        dibujar_menu(pantalla, fuentes, ctx)
    elif ctx["pantalla"] == "nick":
        dibujar_nick(pantalla, fuentes, ctx)
    elif ctx["pantalla"] == "entrada":
        dibujar_entrada(pantalla, fuentes, ctx)
    elif ctx["pantalla"] == "espera":
        dibujar_espera(pantalla, fuentes, ctx)
    else:
        dibujar_juego(pantalla, fuentes, ctx)
        if ctx["pantalla"] == "fin":
            dibujar_fin(pantalla, fuentes, ctx)


# ------------------------- TECLADO (solo decide qué hacer; las reglas son de game_logic)
def nickname_valido(nick, otro_nick):
    """De 1 a 12 caracteres y distinto del nick del otro jugador."""
    return len(nick) >= 1 and len(nick) <= 12 and nick != otro_nick


def acciones_de_jugador(estado, jugador, activas, ambos=False):
    """Convierte las teclas pulsadas en acciones de game_logic para ese jugador.
    En solitario valen los dos juegos de teclas."""
    if estado["modo"] == "solitario" or ambos:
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
        acciones.append("abrir puerta")  # también activa palancas
    if pulsada("atacar"):
        acciones.append("atacar")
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
    reiniciar_visuales_nivel(ctx)
    ctx["pantalla"] = "juego"


def reiniciar_visuales_nivel(ctx):
    """Pone los dibujos en su sitio al empezar un nivel y muestra su nombre."""
    estado = ctx["estado"]
    for jugador in lista_de_jugadores(estado):
        datos = estado["jugadores"][clave(jugador)]
        ctx["vis"][jugador] = [float(datos["col"]), float(datos["fila"])]
    jefe = estado["jefe"]
    ctx["vis_jefe"] = [float(jefe["col"]), float(jefe["fila"])] if jefe else [0.0, 0.0]
    ctx["jefe_golpe"] = 0.0
    ctx["jefe_fin"] = 0.0
    ctx["ataques"] = {}
    ctx["banner"] = 2.0


def volver_al_menu(ctx):
    """Cierra la sala (si hay) y vuelve al menú."""
    if ctx["sesion"] is not None:
        ctx["sesion"].cerrar()
        ctx["sesion"] = None
    ctx["red"] = None
    ctx["pantalla"] = "menu"


def iniciar_host(ctx):
    """Jugador 1: crea la sala y espera al Jugador 2."""
    sesion = red_grafica.SesionHost(ctx["nick1"])
    sesion.iniciar()
    ctx["sesion"], ctx["mi_numero"], ctx["pantalla"] = sesion, 1, "espera"


def iniciar_cliente(ctx):
    """Jugador 2: se une a la sala con IP, código y nickname."""
    sesion = red_grafica.SesionCliente(ctx["ip"], ctx["codigo"], ctx["nick2"])
    sesion.iniciar()
    ctx["sesion"], ctx["mi_numero"], ctx["pantalla"] = sesion, 2, "espera"


def iniciar_partida_red(ctx):
    """Los dos jugadores ya están: empieza la partida (el estado lo manda la red)."""
    ctx["estado"] = ctx["sesion"].estado
    ctx["vis"] = {}
    ctx["popups"], ctx["flash"], ctx["acum"] = [], 0.0, 0.0
    ctx["pendientes"] = set()
    reiniciar_visuales_nivel(ctx)
    ctx["pantalla"] = "juego"


def actualizar_red(ctx):
    """Mira cómo va la conexión: errores y comienzo de la partida."""
    sesion = ctx["sesion"]
    if sesion.fase == "error":
        mensaje, campo, red = sesion.mensaje, sesion.campo, ctx["red"]
        sesion.cerrar()
        ctx["sesion"] = None
        ctx["error"] = mensaje
        if red == "cliente" and campo == "nick":
            ctx["jugador_nick"], ctx["buffer"], ctx["pantalla"] = (
                2,
                ctx["nick2"] or "",
                "nick",
            )
        elif red == "cliente" and campo in ("ip", "codigo"):
            ctx["campo"], ctx["buffer"], ctx["pantalla"] = campo, ctx[campo], "entrada"
        else:
            ctx["red"], ctx["aviso"], ctx["pantalla"] = None, mensaje, "menu"
    elif (
        sesion.fase == "jugando"
        and sesion.estado is not None
        and ctx["pantalla"] == "espera"
    ):
        iniciar_partida_red(ctx)


def manejar_entrada(ctx, evento):
    """Escribir la IP o el código de la sala."""
    campo = ctx["campo"]
    if evento.key == pygame.K_ESCAPE:
        volver_al_menu(ctx)
    elif evento.key == pygame.K_BACKSPACE:
        ctx["buffer"] = ctx["buffer"][:-1]
    elif evento.key == pygame.K_RETURN:
        valor = ctx["buffer"].strip()
        if campo == "ip":
            ctx["ip"] = valor or "127.0.0.1"
            ctx["campo"], ctx["buffer"], ctx["error"] = "codigo", ctx["codigo"], ""
        elif len(valor) != 4:
            ctx["error"] = "El código tiene 4 caracteres."
        else:
            ctx["codigo"] = valor.upper()
            ctx["jugador_nick"], ctx["buffer"], ctx["error"] = 2, ctx["nick2"] or "", ""
            ctx["pantalla"] = "nick"
    elif evento.unicode != "" and evento.unicode.isprintable():
        if len(ctx["buffer"]) < (15 if campo == "ip" else 4):
            ctx["buffer"] = ctx["buffer"] + evento.unicode


def manejar_nick(ctx, evento):
    numero = ctx["jugador_nick"]
    otro = ctx["nick1"] if numero == 2 else ""
    if evento.key == pygame.K_ESCAPE:
        volver_al_menu(ctx)
    elif evento.key == pygame.K_BACKSPACE:
        ctx["buffer"] = ctx["buffer"][:-1]
    elif evento.key == pygame.K_RETURN:
        nick = ctx["buffer"]
        if nickname_valido(nick, otro):
            ctx["error"] = ""
            ctx["buffer"] = ""
            if numero == 1:
                ctx["nick1"] = nick
                if ctx["red"] == "host":
                    iniciar_host(ctx)
                elif ctx["modo"] == "cooperativo":
                    ctx["jugador_nick"] = 2
                else:
                    iniciar_partida(ctx)
            else:
                ctx["nick2"] = nick
                if ctx["red"] == "cliente":
                    iniciar_cliente(ctx)
                else:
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
        if tecla in ("1", "2", "3", "4"):
            ctx["aviso"], ctx["red"] = "", None
            ctx["nick1"], ctx["nick2"] = "", None
            ctx["jugador_nick"], ctx["buffer"], ctx["error"] = 1, "", ""
            if tecla in ("1", "2"):
                _, ctx["modo"] = validar_modo(tecla)
                ctx["pantalla"] = "nick"
            elif tecla == "3":  # crear sala LAN (Jugador 1 / servidor)
                ctx["modo"], ctx["red"], ctx["pantalla"] = "cooperativo", "host", "nick"
            else:  # unirse a una sala LAN (Jugador 2 / cliente)
                ctx["modo"], ctx["red"] = "cooperativo", "cliente"
                ctx["campo"], ctx["buffer"], ctx["pantalla"] = (
                    "ip",
                    ctx["ip"],
                    "entrada",
                )
        elif tecla == "5" or evento.key == pygame.K_ESCAPE:
            return False
    elif ctx["pantalla"] == "nick":
        manejar_nick(ctx, evento)
    elif ctx["pantalla"] == "entrada":
        manejar_entrada(ctx, evento)
    elif ctx["pantalla"] == "espera":
        if evento.key == pygame.K_ESCAPE:
            volver_al_menu(ctx)
    elif ctx["pantalla"] == "juego":
        if evento.key == pygame.K_ESCAPE:
            volver_al_menu(ctx)
        elif evento.key in TECLAS_JUEGO:
            ctx["pendientes"].add(evento.key)  # para no perder toques muy cortos
    elif ctx["pantalla"] == "fin":
        if tecla == "1" and ctx["sesion"] is None:
            iniciar_partida(ctx)
        elif tecla == "2" or evento.key == pygame.K_ESCAPE:
            volver_al_menu(ctx)
    return True


# ------------------------- ACTUALIZAR (cada fotograma)
def agregar_popup(ctx, cadena, x, y, color):
    ctx["popups"].append({"texto": cadena, "x": x, "y": y, "t": 0.0, "color": color})


def procesar_eventos(ctx, eventos):
    """Efectos visuales de lo que pasó en el último tick."""
    estado = ctx["estado"]
    tam, x0, y0 = medidas_de_dibujo(estado)
    for evento in eventos:
        jugador = evento["jugador"]
        vx, vy = ctx["vis"][jugador]
        px = x0 + vx * tam + tam / 2
        py = y0 + vy * tam - tam * 0.6
        if evento["tipo"] == "moneda":
            agregar_popup(ctx, "+1", px, py, COLOR_ORO)
        elif evento["tipo"] in ("trampa", "vacio", "jefe"):
            agregar_popup(ctx, "-1 vida", px, py, COLOR_ERROR)
            ctx["flash"] = 0.25
            datos = estado["jugadores"][clave(jugador)]
            ctx["vis"][jugador] = [float(datos["col"]), float(datos["fila"])]
        elif evento["tipo"] == "puerta":
            agregar_popup(ctx, "Puerta abierta", px, py, COLOR_OK)
        elif evento["tipo"] == "palanca":
            agregar_popup(ctx, "Palanca activada", px, py, COLOR_OK)
        elif evento["tipo"] == "rejas":
            agregar_popup(ctx, "¡Rejas abiertas!", ANCHO / 2, ALTO_HUD + 40, COLOR_OK)
        elif evento["tipo"] == "ataque":
            ctx["ataques"][jugador] = 0.2
        elif (
            evento["tipo"] in ("golpe_jefe", "furia_jefe", "jefe_derrotado")
            and estado["jefe"]
        ):
            jefe = estado["jefe"]
            jx = x0 + ctx["vis_jefe"][0] * tam + tam / 2
            jy = y0 + (ctx["vis_jefe"][1] - 1.2) * tam
            if evento["tipo"] == "golpe_jefe":
                ctx["jefe_golpe"] = 0.15
                agregar_popup(ctx, "-1", jx, jy, COLOR_TEXTO)
            elif evento["tipo"] == "furia_jefe":
                ctx["flash"] = 0.2
                agregar_popup(ctx, "¡FURIA!", jx, jy - 30, COLOR_JEFE_FURIA)
            else:
                agregar_popup(ctx, "¡Jefe derrotado!", jx, jy - 30, COLOR_OK)
        elif evento["tipo"] == "nivel":
            ctx["popups"] = []
            reiniciar_visuales_nivel(ctx)
            return  # el resto de eventos eran del nivel anterior


def avanzar_red(ctx, pulsadas):
    """En LAN el estado lo manda el servidor: aquí solo se envían las teclas."""
    sesion = ctx["sesion"]
    ctx["estado"] = estado = sesion.estado
    if estado["resultado"] == "continua":
        activas = {tecla for tecla in TECLAS_JUEGO if pulsadas[tecla]} | ctx[
            "pendientes"
        ]
        ctx["pendientes"] = set()
        acciones = acciones_de_jugador(estado, ctx["mi_numero"], activas, True)
        sesion.poner_acciones(acciones)
    procesar_eventos(ctx, sesion.tomar_eventos())
    if estado["resultado"] != "continua":
        ctx["pantalla"] = "fin"


def avanzar_local(ctx, dt, pulsadas):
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
            procesar_eventos(ctx, estado["eventos"])
        if estado["resultado"] != "continua":
            ctx["pantalla"] = "fin"


def actualizar_juego(ctx, dt, pulsadas):
    if ctx["sesion"] is not None:
        avanzar_red(ctx, pulsadas)
    else:
        avanzar_local(ctx, dt, pulsadas)
    estado = ctx["estado"]

    # Movimiento suave: el dibujo "persigue" la casilla que dice la lógica
    for jugador in lista_de_jugadores(estado):
        datos = estado["jugadores"][clave(jugador)]
        vis = ctx["vis"][jugador]
        for i, objetivo in ((0, datos["col"]), (1, datos["fila"])):
            if abs(objetivo - vis[i]) > 4:
                vis[i] = float(objetivo)
            else:
                vis[i] += (objetivo - vis[i]) * min(1.0, dt * 16)

    jefe = estado["jefe"]
    if jefe is not None:
        vis = ctx["vis_jefe"]
        for i, objetivo in ((0, jefe["col"]), (1, jefe["fila"])):
            if abs(objetivo - vis[i]) > 4:
                vis[i] = float(objetivo)
            else:
                vis[i] += (objetivo - vis[i]) * min(1.0, dt * 12)
    ctx["jefe_golpe"] = max(0.0, ctx["jefe_golpe"] - dt)
    ctx["banner"] = max(0.0, ctx["banner"] - dt)
    for jugador in list(ctx["ataques"]):
        ctx["ataques"][jugador] = max(0.0, ctx["ataques"][jugador] - dt)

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
        "vis_jefe": [0.0, 0.0],
        "jefe_golpe": 0.0,
        "jefe_fin": 0.0,
        "ataques": {},
        "banner": 0.0,
        "t": 0.0,
        # LAN
        "red": None,  # None | "host" | "cliente"
        "sesion": None,
        "mi_numero": 1,
        "campo": "ip",
        "ip": "127.0.0.1",
        "codigo": "",
        "aviso": "",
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
        if ctx["sesion"] is not None and ctx["pantalla"] in ("espera", "juego"):
            actualizar_red(ctx)
        if ctx["pantalla"] in ("juego", "fin"):
            actualizar_juego(ctx, dt, pygame.key.get_pressed())
        dibujar(pantalla, fuentes, ctx)
        pygame.display.flip()
    if ctx["sesion"] is not None:
        ctx["sesion"].cerrar()
    pygame.quit()


if __name__ == "__main__":
    main()

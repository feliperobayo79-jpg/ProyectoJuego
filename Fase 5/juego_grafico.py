# juego_grafico.py · Juego con pygame · The Last Platform (equipo ROR)
# Es el FRONT del juego: dibuja y lee el teclado. El BACK son game_logic.py (reglas),
# server.py (sala en red) y client.py (mensajes de red). Modos del menú:
#   1 Solitario  2 Cooperativo en el mismo teclado  3 Crear sala en red  4 Unirse a una sala
# En red, esta ventana usa la clase Servidor de server.py (quien crea la sala es el J1)
# o las funciones enviar/recibir de client.py (quien se une es el J2).
# NO tiene reglas propias: todo
# lo que pasa (movimiento, gravedad, trampas, puertas, palancas, rejas, monedas,
# jefe, tiempo, cambio de nivel y resultado) lo decide game_logic.py. Se ejecuta con:  python juego_grafico.py
# Instalar:  pip install pygame
# Necesita la carpeta "assets" junto a este archivo (viene en assets.zip).

import colorsys
import json
import math
import os
import queue
import random
import socket
import threading

import pygame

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
from server import Servidor
from client import PORT, enviar
from client import recibir as recibir_mensaje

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


def dibujar_ayuda(pantalla, fuentes, estado, red=None):
    y0 = ALTO - ALTO_AYUDA
    panel(pantalla, (0, y0, ANCHO, ALTO_AYUDA), (8, 10, 22, 205), 0)
    pygame.draw.line(pantalla, (60, 66, 96), (0, y0), (ANCHO, y0), 2)
    if red is not None:
        numero = red["numero"]
        texto_centrado(
            pantalla,
            fuentes["p"],
            "EN RED · juegas como J"
            + str(numero)
            + " ("
            + estado["jugadores"][clave(numero)]["nick"]
            + ")        ESC = salir de la sala",
            ANCHO // 2,
            y0 + 15,
            COLOR_JUGADOR[numero],
        )
        texto_centrado(
            pantalla,
            fuentes["p"],
            "FLECHAS o A D W S: mover/saltar/escalera   M o E: puerta/palanca   X o N: atacar",
            ANCHO // 2,
            y0 + 38,
            COLOR_TEXTO,
        )
    elif estado["modo"] == "cooperativo":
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
        pantalla, fuentes["t"], "THE LAST PLATFORM", ANCHO // 2, 140, COLOR_TEXTO, True
    )
    texto_centrado(
        pantalla,
        fuentes["m"],
        "cooperativo de plataformas  ·  3 niveles y un jefe final",
        ANCHO // 2,
        192,
        COLOR_SUAVE,
        True,
    )
    opciones = [
        ("1", "Solitario", COLOR_JUGADOR[1]),
        ("2", "Cooperativo (mismo teclado)", COLOR_JUGADOR[2]),
        ("3", "Crear sala en red", COLOR_OK),
        ("4", "Unirse a una sala", COLOR_OK),
        ("5", "Salir", COLOR_SUAVE),
    ]
    for k, (tecla, nombre, color) in enumerate(opciones):
        cy = 260 + k * 64
        panel(pantalla, (ANCHO // 2 - 250, cy - 25, 500, 50), (10, 12, 26, 190))
        pygame.draw.rect(
            pantalla, color, (ANCHO // 2 - 250, cy - 25, 500, 50), 2, border_radius=14
        )
        texto_centrado(
            pantalla, fuentes["m"], tecla + "   " + nombre, ANCHO // 2, cy, color
        )
    if ctx["aviso_menu"]:
        texto_centrado(
            pantalla,
            fuentes["p"],
            ctx["aviso_menu"],
            ANCHO // 2,
            ALTO - 62,
            COLOR_ERROR,
            True,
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
    dibujar_ayuda(pantalla, fuentes, estado, ctx["red"])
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
    mensaje = describir_resultado(estado["resultado"], estado)
    if ctx["aviso_red"]:
        titulo, mensaje = "CONEXIÓN PERDIDA", ctx["aviso_red"]
    texto_centrado(pantalla, fuentes["t"], titulo, ANCHO // 2, 245, color, True)
    y = 305
    for linea in lineas_ajustadas(fuentes["m"], mensaje, 720):
        texto_centrado(pantalla, fuentes["m"], linea, ANCHO // 2, y, COLOR_TEXTO)
        y += 32
    monedas = sum(
        estado["jugadores"][clave(j)]["monedas"] for j in lista_de_jugadores(estado)
    )
    resumen = "Monedas totales: " + str(monedas)
    resumen += "     Nivel " + str(estado["nivel"]) + "/" + str(NIVEL_FINAL)
    resumen += "     Tiempo: " + mmss(estado["tiempo"])
    texto_centrado(pantalla, fuentes["m"], resumen, ANCHO // 2, y + 14, COLOR_ORO)
    opciones = "1 = jugar de nuevo        2 = menu"
    if ctx["red"] is not None or ctx["aviso_red"]:
        opciones = "ENTER o ESC = volver al menu"
    texto_centrado(pantalla, fuentes["m"], opciones, ANCHO // 2, 450, COLOR_TEXTO)


def dibujar_pregunta(pantalla, fuentes, ctx):
    """Pantalla para escribir la IP o el código de sala."""
    dibujar_fondo(pantalla, FONDO_MENU, True, ctx["t"], True)
    panel(pantalla, (0, 0, ANCHO, ALTO), (0, 0, 0, 120), 0)
    pregunta = ctx["pregunta"]
    texto_centrado(
        pantalla, fuentes["g"], pregunta["titulo"], ANCHO // 2, 220, COLOR_OK, True
    )
    texto_centrado(
        pantalla, fuentes["p"], pregunta["ayuda"], ANCHO // 2, 262, COLOR_SUAVE, True
    )
    panel(pantalla, (ANCHO // 2 - 220, 300, 440, 60), (10, 12, 26, 210))
    pygame.draw.rect(
        pantalla, COLOR_OK, (ANCHO // 2 - 220, 300, 440, 60), 2, border_radius=14
    )
    cursor = "_" if int(ctx["t"] * 2) % 2 == 0 else " "
    texto_centrado(
        pantalla, fuentes["g"], ctx["buffer"] + cursor, ANCHO // 2, 330, COLOR_TEXTO
    )
    for k, linea in enumerate(lineas_ajustadas(fuentes["m"], ctx["error"], 820)):
        texto_centrado(
            pantalla, fuentes["m"], linea, ANCHO // 2, 400 + k * 32, COLOR_ERROR, True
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


def dibujar_espera_red(pantalla, fuentes, ctx):
    """Sala creada (esperando al J2) o conectándose a una sala."""
    dibujar_fondo(pantalla, FONDO_MENU, True, ctx["t"], True)
    panel(pantalla, (0, 0, ANCHO, ALTO), (0, 0, 0, 120), 0)
    puntos = "." * (int(ctx["t"] * 2) % 4)
    red = ctx["red"]
    if ctx["pantalla"] == "sala":
        texto_centrado(
            pantalla, fuentes["g"], "SALA CREADA", ANCHO // 2, 150, COLOR_OK, True
        )
        texto_centrado(
            pantalla,
            fuentes["m"],
            "Código de la sala",
            ANCHO // 2,
            225,
            COLOR_SUAVE,
            True,
        )
        panel(pantalla, (ANCHO // 2 - 160, 255, 320, 90), (10, 12, 26, 220))
        pygame.draw.rect(
            pantalla, COLOR_ORO, (ANCHO // 2 - 160, 255, 320, 90), 3, border_radius=14
        )
        texto_centrado(
            pantalla, fuentes["t"], red["codigo"], ANCHO // 2, 300, COLOR_ORO, True
        )
        texto_centrado(
            pantalla,
            fuentes["m"],
            "IP de esta computadora: " + red["ip"] + "  (puerto " + str(PORT) + ")",
            ANCHO // 2,
            385,
            COLOR_TEXTO,
            True,
        )
        texto_centrado(
            pantalla,
            fuentes["p"],
            'El otro jugador elige "Unirse a una sala" y escribe la IP y el código.',
            ANCHO // 2,
            425,
            COLOR_SUAVE,
            True,
        )
        texto_centrado(
            pantalla,
            fuentes["m"],
            ctx["aviso_sala"] or "Esperando al Jugador 2" + puntos,
            ANCHO // 2,
            490,
            COLOR_JUGADOR[2],
            True,
        )
        texto_centrado(
            pantalla,
            fuentes["p"],
            "ESC = cerrar la sala",
            ANCHO // 2,
            ALTO - 40,
            COLOR_SUAVE,
            True,
        )
    else:
        texto_centrado(
            pantalla,
            fuentes["g"],
            ctx["aviso_sala"] or "Conectando con " + red["ip"] + puntos,
            ANCHO // 2,
            300,
            COLOR_OK,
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


def dibujar(pantalla, fuentes, ctx):
    if ctx["pantalla"] == "menu":
        dibujar_menu(pantalla, fuentes, ctx)
    elif ctx["pantalla"] == "nick":
        dibujar_nick(pantalla, fuentes, ctx)
    elif ctx["pantalla"] == "pregunta":
        dibujar_pregunta(pantalla, fuentes, ctx)
    elif ctx["pantalla"] in ("sala", "conectando"):
        dibujar_espera_red(pantalla, fuentes, ctx)
    else:
        dibujar_juego(pantalla, fuentes, ctx)
        if ctx["pantalla"] == "fin":
            dibujar_fin(pantalla, fuentes, ctx)


# ------------------------- TECLADO (solo decide qué hacer; las reglas son de game_logic)
def nickname_valido(nick, otro_nick):
    """De 1 a 12 caracteres y distinto del nick del otro jugador."""
    return len(nick) >= 1 and len(nick) <= 12 and nick != otro_nick


def acciones_de_jugador(estado, jugador, activas, todas=False):
    """Convierte las teclas pulsadas en acciones de game_logic para ese jugador.
    En solitario (y en red, con todas=True) valen los dos juegos de teclas."""
    if estado["modo"] == "solitario" or todas:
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


def manejar_nick(ctx, evento):
    numero = ctx["jugador_nick"]
    otro = ctx["nick1"] if numero == 2 and ctx["red_modo"] is None else ""
    if evento.key == pygame.K_ESCAPE:
        cerrar_red(ctx)
        ctx["pantalla"] = "menu"
    elif evento.key == pygame.K_BACKSPACE:
        ctx["buffer"] = ctx["buffer"][:-1]
    elif evento.key == pygame.K_RETURN:
        nick = ctx["buffer"]
        if nickname_valido(nick, otro):
            ctx["error"] = ""
            ctx["buffer"] = ""
            if ctx["red_modo"] == "anfitrion":
                iniciar_anfitrion(ctx, nick)
            elif ctx["red_modo"] == "cliente":
                ctx["nick_red"] = nick
                lanzar_union(ctx)
            elif numero == 1:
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
        ctx["aviso_menu"] = ""
        if tecla in ("1", "2", "3"):
            _, ctx["modo"] = validar_modo("2" if tecla == "3" else tecla)
            ctx["red_modo"] = "anfitrion" if tecla == "3" else None
            ctx["nick1"], ctx["nick2"] = "", None
            ctx["jugador_nick"], ctx["buffer"], ctx["error"] = 1, "", ""
            ctx["pantalla"] = "nick"
        elif tecla == "4":
            ctx["red_modo"] = "cliente"
            ctx["red"] = {
                "tipo": "cliente",
                "numero": 2,
                "ip": "",
                "conexion": None,
                "archivo": None,
                "cola": queue.Queue(),
            }
            ctx["nick_red"] = None
            preguntar(ctx, "ip", "")
        elif tecla == "5" or evento.key == pygame.K_ESCAPE:
            return False
    elif ctx["pantalla"] == "nick":
        manejar_nick(ctx, evento)
    elif ctx["pantalla"] == "pregunta":
        manejar_pregunta(ctx, evento)
    elif ctx["pantalla"] in ("sala", "conectando"):
        if evento.key == pygame.K_ESCAPE:
            cerrar_red(ctx)
            ctx["pantalla"] = "menu"
    elif ctx["pantalla"] == "juego":
        if evento.key == pygame.K_ESCAPE:
            cerrar_red(ctx)
            ctx["pantalla"] = "menu"
        elif evento.key in TECLAS_JUEGO:
            ctx["pendientes"].add(evento.key)  # para no perder toques muy cortos
    elif ctx["pantalla"] == "fin":
        if ctx["red"] is not None or ctx["aviso_red"]:
            if evento.key in (pygame.K_RETURN, pygame.K_ESCAPE) or tecla in ("1", "2"):
                cerrar_red(ctx)
                ctx["aviso_red"] = ""
                ctx["pantalla"] = "menu"
        elif tecla == "1":
            iniciar_partida(ctx)
        elif tecla == "2" or evento.key == pygame.K_ESCAPE:
            ctx["pantalla"] = "menu"
    return True


# ------------------------- RED (usa server.py y client.py; aquí solo pantallas y hilos)
def ip_local():
    """IP de esta computadora en la red local (para decírsela al otro jugador)."""
    prueba = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        prueba.connect(
            ("10.255.255.255", 1)
        )  # no envía nada: solo elige la tarjeta de red
        return prueba.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        prueba.close()


def copia(estado):
    """Copia independiente del estado (el hilo del servidor lo sigue cambiando)."""
    return json.loads(json.dumps(estado))


def preguntar(ctx, que, error):
    """Abre la pantalla para escribir la IP ('ip') o el código de sala ('codigo')."""
    if que == "ip":
        ctx["pregunta"] = {
            "que": "ip",
            "titulo": "IP del servidor",
            "ayuda": "la que muestra la pantalla de quien creó la sala"
            " (Enter vacío = esta computadora)",
            "maximo": 39,
        }
    else:
        ctx["pregunta"] = {
            "que": "codigo",
            "titulo": "Código de la sala",
            "ayuda": "4 caracteres",
            "maximo": 4,
        }
    ctx["buffer"], ctx["error"] = "", error
    ctx["pantalla"] = "pregunta"


def manejar_pregunta(ctx, evento):
    pregunta = ctx["pregunta"]
    if evento.key == pygame.K_ESCAPE:
        cerrar_red(ctx)
        ctx["pantalla"] = "menu"
    elif evento.key == pygame.K_BACKSPACE:
        ctx["buffer"] = ctx["buffer"][:-1]
    elif evento.key == pygame.K_RETURN:
        texto_escrito = ctx["buffer"].strip()
        if pregunta["que"] == "ip":
            ctx["red"]["ip"] = texto_escrito or "127.0.0.1"
            preguntar(ctx, "codigo", "")
        elif len(texto_escrito) != 4:
            ctx["error"] = "El código tiene 4 caracteres."
        else:
            ctx["codigo_red"] = texto_escrito.upper()
            if ctx["nick_red"] is None:
                ctx["jugador_nick"], ctx["buffer"], ctx["error"] = 2, "", ""
                ctx["pantalla"] = "nick"
            else:
                lanzar_union(ctx)  # se reintenta con el nick que ya tenía
    elif (
        evento.unicode != ""
        and evento.unicode.isprintable()
        and len(ctx["buffer"]) < pregunta["maximo"]
    ):
        ctx["buffer"] = ctx["buffer"] + evento.unicode


def iniciar_anfitrion(ctx, nick):
    """Crea la sala con la clase Servidor de server.py y la deja esperando en un hilo."""
    servidor = Servidor(nick)
    try:
        codigo = servidor.abrir()
    except OSError:
        ctx["red_modo"] = None
        ctx["aviso_menu"] = (
            "No se pudo crear la sala: el puerto " + str(PORT) + " está ocupado."
        )
        ctx["pantalla"] = "menu"
        return
    ctx["red"] = {
        "tipo": "anfitrion",
        "numero": 1,
        "servidor": servidor,
        "codigo": codigo,
        "ip": ip_local(),
        "cola": queue.Queue(),
    }
    ctx["nick1"], ctx["estado"], ctx["aviso_sala"] = nick, None, ""
    ctx["pantalla"] = "sala"
    threading.Thread(target=hilo_anfitrion, args=(ctx["red"],), daemon=True).start()


def hilo_anfitrion(red):
    """Hilo del J1: espera al J2 y corre la partida con Servidor.jugar().
    Cada tick deja una copia del estado en la cola para que la ventana la dibuje."""
    servidor, cola = red["servidor"], red["cola"]
    try:
        if not servidor.esperar_jugador_2():
            return
        cola.put(("unido", servidor.nick_j2))
        resultado = servidor.jugar(
            al_actualizar=lambda estado: cola.put(("estado", copia(estado)))
        )
    except (OSError, ValueError):
        resultado = None
    if resultado is None and not servidor.detener.is_set():
        cola.put(("desconexion", "El Jugador 2 se desconectó."))


def lanzar_union(ctx):
    """Intenta entrar a la sala (en un hilo, para que la ventana no se congele)."""
    ctx["aviso_sala"] = ""
    ctx["pantalla"] = "conectando"
    threading.Thread(
        target=hilo_cliente,
        args=(ctx["red"], ctx["codigo_red"], ctx["nick_red"]),
        daemon=True,
    ).start()


def hilo_cliente(red, codigo, nick):
    """Hilo del J2: se conecta, manda código y nick (protocolo de client.py/server.py)
    y después deja en la cola cada mensaje que llega del servidor."""
    cola = red["cola"]
    if red["conexion"] is None:
        try:
            conexion = socket.create_connection((red["ip"], PORT), timeout=5)
            conexion.settimeout(None)
        except OSError:
            cola.put(
                (
                    "error_ip",
                    "No se pudo conectar a "
                    + red["ip"]
                    + ":"
                    + str(PORT)
                    + ". Revisa la IP y que la sala esté creada.",
                )
            )
            return
        red["conexion"] = conexion
        red["archivo"] = conexion.makefile("r", encoding="utf-8", newline="\n")
    if not enviar(red["conexion"], {"tipo": "unirse", "codigo": codigo, "nick": nick}):
        cola.put(("error_ip", "Se perdió la conexión con el servidor."))
        return
    while True:
        mensaje = recibir_mensaje(red["archivo"])
        if mensaje is None:
            cola.put(
                (
                    "error_ip",
                    "El servidor cerró la conexión (código incorrecto"
                    " demasiadas veces o la sala se cerró).",
                )
            )
            return
        if mensaje.get("tipo") == "ok":
            cola.put(("ok", mensaje))
            break
        if mensaje.get("tipo") == "error":
            campo = "nick" if mensaje.get("campo") == "nick" else "codigo"
            cola.put(
                ("error_" + campo, str(mensaje.get("mensaje", "Error al unirse.")))
            )
            return
    while True:
        mensaje = recibir_mensaje(red["archivo"])
        if mensaje is None:
            cola.put(("desconexion", "Se perdió la conexión con el servidor."))
            return
        cola.put(("mensaje", mensaje))


def cerrar_conexion_cliente(red):
    """Corta la conexión del J2. Primero shutdown (despierta al hilo que está leyendo)
    y después se cierran el archivo y el socket."""
    if red["conexion"] is not None:
        try:
            red["conexion"].shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
    for recurso in (red["archivo"], red["conexion"]):
        if recurso is not None:
            try:
                recurso.close()
            except OSError:
                pass
    red["conexion"], red["archivo"] = None, None


def cerrar_red(ctx):
    """Sale de la sala (si había una) y deja la ventana lista para el modo local."""
    red = ctx["red"]
    ctx["red"], ctx["red_modo"] = None, None
    if red is None:
        return
    if red["tipo"] == "anfitrion":
        servidor = red["servidor"]
        if servidor.conexion is not None:
            try:
                servidor.conexion.shutdown(socket.SHUT_RDWR)  # avisa al J2 al instante
            except OSError:
                pass
        servidor.cerrar()
    else:
        if red["conexion"] is not None:
            enviar(red["conexion"], {"tipo": "salir"})
        cerrar_conexion_cliente(red)


def recibir_estado(ctx, estado):
    """Pone en pantalla un estado que llegó por la red."""
    if not isinstance(estado, dict) or "jugadores" not in estado:
        return
    nueva = ctx["estado"] is None or ctx["pantalla"] not in ("juego", "fin")
    ctx["estado"] = estado
    if nueva:
        ctx["vis"], ctx["popups"], ctx["flash"] = {}, [], 0.0
        ctx["acum"], ctx["pendientes"], ctx["aviso_red"] = 0.0, set(), ""
        reiniciar_visuales_nivel(ctx)
        ctx["pantalla"] = "juego"
    else:
        procesar_eventos(ctx)
    if estado["resultado"] != "continua":
        ctx["pantalla"] = "fin"


def conexion_perdida(ctx, aviso):
    """El otro jugador o el servidor se fue."""
    if ctx["pantalla"] == "fin":
        return  # la partida ya había terminado: es el cierre normal
    if ctx["pantalla"] == "juego":
        ctx["aviso_red"] = aviso
        ctx["pantalla"] = "fin"
        return
    cerrar_red(ctx)
    ctx["aviso_menu"] = aviso
    ctx["pantalla"] = "menu"


def procesar_red(ctx):
    """Atiende lo que dejaron los hilos de red en la cola (se llama cada fotograma)."""
    red = ctx["red"]
    while red is not None and ctx["red"] is red:
        try:
            aviso = red["cola"].get_nowait()
        except queue.Empty:
            return
        tipo = aviso[0]
        if tipo == "estado":
            recibir_estado(ctx, aviso[1])
        elif tipo == "unido":
            ctx["nick2"] = aviso[1]
            ctx["aviso_sala"] = aviso[1] + " se unió. ¡Empieza la partida!"
        elif tipo == "ok":
            ctx["nick1"] = str(aviso[1].get("nick_j1", "Jugador 1"))
            ctx["aviso_sala"] = "Te uniste a la sala de " + ctx["nick1"] + "."
        elif tipo == "mensaje":
            mensaje = aviso[1]
            if mensaje.get("tipo") in ("inicio", "estado", "fin"):
                recibir_estado(ctx, mensaje.get("estado"))
                if mensaje.get("tipo") == "fin":
                    ctx["pantalla"] = "fin"
        elif tipo == "error_codigo":
            preguntar(ctx, "codigo", aviso[1])
        elif tipo == "error_nick":
            ctx["jugador_nick"], ctx["buffer"], ctx["error"] = 2, "", aviso[1]
            ctx["pantalla"] = "nick"
        elif tipo == "error_ip":
            cerrar_conexion_cliente(red)
            ctx["nick_red"] = None
            preguntar(ctx, "ip", aviso[1])
        elif tipo == "desconexion":
            conexion_perdida(ctx, aviso[1])


def enviar_teclas_red(ctx, dt, pulsadas):
    """En red, cada TICK manda las teclas pulsadas: el J1 a su Servidor y el J2 por la red.
    La lógica la corre el servidor; aquí solo se dibuja el estado que llega."""
    red = ctx["red"]
    if ctx["pantalla"] != "juego" or ctx["estado"] is None:
        return
    ctx["acum"] += dt
    if ctx["acum"] < TICK:
        return
    ctx["acum"] = min(ctx["acum"] - TICK, TICK)
    activas = {tecla for tecla in TECLAS_JUEGO if pulsadas[tecla]} | ctx["pendientes"]
    ctx["pendientes"] = set()
    acciones = acciones_de_jugador(ctx["estado"], red["numero"], activas, todas=True)
    if red["tipo"] == "anfitrion":
        red["servidor"].poner_acciones_j1(acciones, duracion=TICK * 1.2)
    elif not enviar(red["conexion"], {"tipo": "acciones", "acciones": acciones}):
        conexion_perdida(ctx, "Se perdió la conexión con el servidor.")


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


def avanzar_local(ctx, dt, pulsadas):
    """Modo local: esta misma ventana corre la lógica a ritmo fijo."""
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


def actualizar_juego(ctx, dt, pulsadas):
    if ctx["red"] is None:
        avanzar_local(ctx, dt, pulsadas)
    else:
        enviar_teclas_red(ctx, dt, pulsadas)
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
        "red": None,  # None = local; si no, datos de la sala en red
        "red_modo": None,  # None, "anfitrion" (crea la sala) o "cliente" (se une)
        "pregunta": None,
        "nick_red": None,
        "codigo_red": None,
        "aviso_menu": "",
        "aviso_sala": "",
        "aviso_red": "",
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
        procesar_red(ctx)
        if ctx["pantalla"] in ("juego", "fin") and ctx["estado"] is not None:
            actualizar_juego(ctx, dt, pygame.key.get_pressed())
        dibujar(pantalla, fuentes, ctx)
        pygame.display.flip()
    cerrar_red(ctx)
    pygame.quit()


if __name__ == "__main__":
    main()

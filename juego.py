# juego.py · Punto de entrada · The Last Platform (equipo ROR)
# Modo local en la terminal: menú y partida completa, una acción por paso.
# Solo maneja el menú y la interacción (input/print); toda la lógica vive en
# game_logic.py (que también usará server.py).
# Requisitos que cubre: RF-01 (modo cooperativo en una sola computadora), RF-02 (nicknames),
#                       RF-03 (marcador: vidas, monedas y tiempo), RF-10 (modo solitario),
#                       RF-15 (jugar de nuevo o volver al menú)

from game_logic import (
    celda,
    clave,
    crear_estado,
    describir_resultado,
    lista_de_jugadores,
    medidas_del_mapa,
    normalizar_jugada,
    procesar_tick,
    total_monedas,
    validar_accion,
    validar_modo,
)

# En la terminal no hay reloj en tiempo real: cada paso del juego "dura" estos segundos.
SEGUNDOS_POR_TURNO = 2.0

# Letras rápidas para escribir menos (la acción completa también se acepta)
ATAJOS = {
    "d": "avanzar",
    "a": "retroceder",
    "w": "saltar",
    "e": "subir",
    "s": "bajar",
    "p": "abrir puerta",
    "x": "esperar",
}

TEXTO_EVENTO = {
    "moneda": "recogió una moneda.",
    "trampa": "cayó en una trampa y pierde una vida.",
    "vacio": "cayó al vacío y pierde una vida.",
    "puerta": "abrió una puerta.",
}


# ------------------------- MENÚ
def pedir_opcion_menu():
    """Muestra el menú hasta que elijan 1, 2 o 3. Devuelve '1', '2' o '3'."""
    opcion = ""
    while not (opcion == "1" or opcion == "2" or opcion == "3"):
        print("1 Solitario | 2 Cooperativo | 3 Salir")
        opcion = input("Elige una opción: ")
        if not (opcion == "1" or opcion == "2" or opcion == "3"):
            print("Opción no válida. Elige 1, 2 o 3.")
    return opcion


# ------------------------- NICKNAMES (RF-02)
def nickname_valido(nick, otro_nick):
    """De 1 a 12 caracteres y distinto del nick del otro jugador."""
    return len(nick) >= 1 and len(nick) <= 12 and nick != otro_nick


def pedir_nickname(numero, otro_nick=""):
    """Pide el nickname del jugador hasta que sea válido."""
    nick = ""
    while not nickname_valido(nick, otro_nick):
        nick = input("Nickname del Jugador " + str(numero) + ": ")
        if nick == otro_nick and otro_nick != "":
            print("El nickname debe ser distinto al del Jugador 1.")
        elif not (len(nick) >= 1 and len(nick) <= 12):
            print("Nickname no válido: usa de 1 a 12 caracteres.")
    return nick


# ------------------------- PANTALLA
def mostrar_ayuda(estado):
    print()
    print("Cada paso escribes una acción (o su letra) y después se mueve el juego.")
    print(
        "  d avanzar | a retroceder | w saltar | e subir escalera | s bajar escalera"
        " | p abrir puerta | x esperar"
    )
    print(
        "Mapa: # bloque | H escalera | D puerta | ^ trampa (quita una vida) | C moneda"
        " | G meta | 1 y 2 jugadores"
    )
    if estado["modo"] == "cooperativo":
        print(
            "Objetivo: que los DOS jugadores estén en la meta (G) antes de que se acabe el tiempo."
        )
    else:
        print(
            "Objetivo: llegar a la meta (G) antes de que se acabe el tiempo y sin quedarte sin vidas."
        )


def dibujar_mapa(estado):
    """Imprime el mapa tal como está ahora (puertas abiertas y monedas recogidas ya no aparecen)."""
    columnas, filas = medidas_del_mapa(estado)
    posiciones = {}
    for jugador in lista_de_jugadores(estado):
        datos = estado["jugadores"][clave(jugador)]
        sitio = (datos["col"], datos["fila"])
        posiciones[sitio] = (
            "*" if sitio in posiciones else str(jugador)
        )  # * = los dos en la misma casilla
    for fila in range(filas):
        linea = ""
        for col in range(columnas):
            linea = linea + posiciones.get((col, fila), celda(estado, col, fila))
        print(linea)


def mostrar_marcador(estado):
    """Vidas, monedas y tiempo (RF-03)."""
    for jugador in lista_de_jugadores(estado):
        datos = estado["jugadores"][clave(jugador)]
        linea = (
            "J"
            + str(jugador)
            + " "
            + datos["nick"]
            + " | Vidas: "
            + str(datos["vidas"])
            + " | Monedas: "
            + str(datos["monedas"])
        )
        if datos["en_meta"]:
            linea = linea + " | EN LA META"
        print(linea)
    print(
        "Monedas del nivel: "
        + str(len(estado["monedas_recogidas"]))
        + "/"
        + str(total_monedas(estado))
        + " | Tiempo restante: "
        + str(int(estado["tiempo"]))
        + " s"
    )


def mostrar_pantalla(estado):
    dibujar_mapa(estado)
    mostrar_marcador(estado)


def mostrar_eventos(estado):
    """Cuenta lo que pasó en el último paso (moneda, trampa, puerta...)."""
    for evento in estado["eventos"]:
        nick = estado["jugadores"][clave(evento["jugador"])]["nick"]
        print(nick + " " + TEXTO_EVENTO.get(evento["tipo"], evento["tipo"]))


# ------------------------- PARTIDA
def pedir_accion(estado, jugador):
    """Pide la acción del jugador hasta que sea válida (formato y reglas).
    Devuelve la acción, o None si decide esperar."""
    nick = estado["jugadores"][clave(jugador)]["nick"]
    while True:
        texto = normalizar_jugada(input(nick + " (J" + str(jugador) + "), acción: "))
        texto = ATAJOS.get(texto, texto)
        if texto == "esperar":
            return None
        es_valida, mensaje = validar_accion(estado, jugador, texto)
        if es_valida:
            return texto
        print(mensaje)


def jugar_partida(modo, nick_j1, nick_j2=None):
    """Una partida completa. Devuelve el estado final."""
    estado = crear_estado(modo, nick_j1, nick_j2)
    mostrar_ayuda(estado)

    while estado["resultado"] == "continua":
        print()
        mostrar_pantalla(estado)

        # Todos los jugadores eligen su acción y luego el juego avanza un paso para todos a la vez
        acciones = {}
        for jugador in lista_de_jugadores(estado):
            accion = pedir_accion(estado, jugador)
            acciones[jugador] = [] if accion is None else [accion]
        procesar_tick(estado, acciones, SEGUNDOS_POR_TURNO)
        mostrar_eventos(estado)

    print()
    mostrar_pantalla(estado)
    print(describir_resultado(estado["resultado"], estado))
    return estado


def preguntar_reinicio():
    """Pregunta si jugar de nuevo (1) o volver al menú (2) (RF-15)."""
    reinicio = ""
    while not (reinicio == "1" or reinicio == "2"):
        reinicio = input("1 = jugar de nuevo, 2 = menú: ")
        if not (reinicio == "1" or reinicio == "2"):
            print("Opción no válida. Elige 1 o 2.")
    return reinicio


# ------------------------- PROGRAMA PRINCIPAL
def main():
    salir = False
    while not salir:
        opcion = pedir_opcion_menu()
        if opcion == "3":
            salir = True
        else:
            _, modo = validar_modo(opcion)
            nick_j1 = pedir_nickname(1)
            nick_j2 = None
            if modo == "cooperativo":
                nick_j2 = pedir_nickname(2, nick_j1)

            reinicio = "1"
            while reinicio == "1":
                jugar_partida(modo, nick_j1, nick_j2)
                reinicio = preguntar_reinicio()


if __name__ == "__main__":
    main()

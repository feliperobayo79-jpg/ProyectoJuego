# game_logic.py / Lógica del juego / The Last Platform (equipo ROR)
# Lógica en funciones, sin input() ni print() ni pygame.
# Juego LIBRE (sin turnos y sin roles): los dos jugadores actúan a la vez.
# Cada "tick" (TICK segundos) el front llama a procesar_tick() con las acciones
# que cada jugador tiene pulsadas, y la lógica aplica movimiento, gravedad,
# trampas, monedas, puertas, tiempo y resultado.
# El estado solo tiene números, textos, listas y diccionarios, así que se puede
# enviar por JSON (server.py).

# ------------------------- CONSTANTES
ACCIONES = ("avanzar", "retroceder", "saltar", "subir", "bajar", "abrir puerta")
MODOS = ("solitario", "cooperativo")

TICK = 0.125  # segundos por paso de la lógica (8 pasos por segundo)
ALTURA_SALTO = 2  # casillas que sube un salto
VIDAS_INICIALES = 3
TIEMPO_INICIAL = 300  # segundos para completar el nivel

SOLIDOS = ("#", "D")  # no se pueden atravesar (D = puerta cerrada)
APOYOS = ("#", "D", "H")  # sobre esto se puede estar de pie (H = escalera)

# Los 4 resultados (el equipo gana o pierde junto):
#   victoria       -> todos los jugadores están en la meta
#   derrota_vidas  -> alguien se quedó sin vidas
#   derrota_tiempo -> se acabó el tiempo
#   continua       -> la partida sigue
RESULTADOS = ("victoria", "derrota_vidas", "derrota_tiempo", "continua")

# ------------------------- NIVELES
# Leyenda del mapa (posiciones = (columna, fila); la fila 0 es la de arriba):
#   #  bloque sólido (suelo / pared)      .  vacío
#   H  escalera                           D  puerta (se abre con "abrir puerta")
#   ^  trampa (quita una vida)            C  moneda
#   G  meta (todos los jugadores deben estar en ella)
NIVEL_1 = {
    "nombre": "Nivel 1",
    "mapa": [
        "#........#.........#",
        "#........#.........#",
        "#........#.........#",
        "#........#.........#",
        "#........#.....CCGG#",
        "#..C.C.C.#......####",
        "#.##H###.#...C^....#",
        "#...H....#.#H###...#",
        "#...H..C.#..H......#",
        "#...H...CD..H......#",
        "#...H.^^.D..H......#",
        "####################",
    ],
    "inicios": {1: (2, 10), 2: (3, 10)},
}
NIVELES = {1: NIVEL_1}


# ------------------------- ESTADO
def clave(jugador):
    """Devuelve la clave del diccionario para el jugador 1 o 2 ('j1' / 'j2')."""
    return "j" + str(jugador)


def crear_jugador(jugador, nick, nivel=1):
    """Crea los datos iniciales de un jugador (diccionario)."""
    col, fila = NIVELES[nivel]["inicios"][jugador]
    return {
        "nick": nick,
        "col": col,
        "fila": fila,
        "mira": "derecha",
        "salto": 0,  # casillas que le quedan por subir en el salto actual
        "en_suelo": True,
        "en_escalera": False,
        "en_meta": False,
        "vidas": VIDAS_INICIALES,
        "monedas": 0,
    }


def crear_estado(modo, nick_j1, nick_j2=None, nivel=1):
    """Crea el estado inicial. modo: 'solitario' (solo J1) o 'cooperativo' (J1 y J2)."""
    estado = {
        "modo": modo,
        "nivel": nivel,
        "jugadores": {"j1": crear_jugador(1, nick_j1, nivel)},
        "tiempo": float(TIEMPO_INICIAL),
        "puertas_abiertas": [],  # lista de [columna, fila]
        "monedas_recogidas": [],  # lista de [columna, fila]
        "eventos": [],  # lo ocurrido en el último tick (para sonidos o efectos)
        "resultado": "continua",
    }
    if modo == "cooperativo":
        estado["jugadores"]["j2"] = crear_jugador(2, nick_j2, nivel)
    return estado


def validar_modo(texto):
    """Convierte la elección del menú ('1' o '2') en el modo.
    Devuelve (es_valido, modo_o_mensaje)."""
    eleccion = str(texto).strip()
    if eleccion == "1":
        return True, "solitario"
    if eleccion == "2":
        return True, "cooperativo"
    return False, "Modo de juego inválido"


def lista_de_jugadores(estado):
    """Devuelve los números de jugador que participan: [1] o [1, 2]."""
    if estado["modo"] == "cooperativo":
        return [1, 2]
    return [1]


# ------------------------- MAPA
def mapa_del_nivel(estado):
    """Devuelve la lista de filas (textos) del mapa del nivel actual."""
    return NIVELES[estado["nivel"]]["mapa"]


def medidas_del_mapa(estado):
    """Devuelve (columnas, filas) del mapa."""
    mapa = mapa_del_nivel(estado)
    return len(mapa[0]), len(mapa)


def celda(estado, col, fila):
    """Carácter que hay ahora mismo en (col, fila).
    Fuera del mapa: los lados y el techo son sólidos; por abajo es vacío (se cae)."""
    columnas, filas = medidas_del_mapa(estado)
    if col < 0 or col >= columnas or fila < 0:
        return "#"
    if fila >= filas:
        return "."
    caracter = mapa_del_nivel(estado)[fila][col]
    if caracter == "D" and [col, fila] in estado["puertas_abiertas"]:
        return "."
    if caracter == "C" and [col, fila] in estado["monedas_recogidas"]:
        return "."
    return caracter


def es_libre(estado, col, fila):
    """True si un jugador puede ocupar esa casilla."""
    return celda(estado, col, fila) not in SOLIDOS


def hay_apoyo(estado, col, fila):
    """True si bajo (col, fila) hay algo sobre lo que apoyarse."""
    return celda(estado, col, fila + 1) in APOYOS


def total_monedas(estado):
    """Cantidad de monedas que tiene el nivel."""
    return sum(fila.count("C") for fila in mapa_del_nivel(estado))


def puertas_cercanas(estado, col, fila):
    """Puertas cerradas pegadas a la casilla (y las que están apiladas con ellas).
    Devuelve una lista de [columna, fila]."""
    encontradas = []
    for dc, df in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        if celda(estado, col + dc, fila + df) == "D":
            c, f = col + dc, fila + df
            # una puerta puede ser más alta que una casilla: se abre completa
            while celda(estado, c, f - 1) == "D":
                f -= 1
            while celda(estado, c, f) == "D":
                if [c, f] not in encontradas:
                    encontradas.append([c, f])
                f += 1
    return encontradas


# ------------------------- VALIDACIÓN
def normalizar_jugada(texto):
    """Quita espacios sobrantes y pasa a minúsculas."""
    return " ".join(str(texto).strip().lower().split())


def validar_formato(texto):
    """Valida el formato: texto no vacío y acción que existe en el juego.
    Devuelve (es_valida, mensaje)."""
    accion = normalizar_jugada(texto)
    if accion == "":
        return False, "La jugada no puede estar vacía."
    if accion not in ACCIONES:
        return False, "Jugada inválida, intenta de nuevo."
    return True, "Formato correcto."


def validar_accion(estado, jugador, texto):
    """Valida formato y reglas para el jugador 1 o 2 en el momento actual.
    Devuelve (es_valida, mensaje)."""
    es_valida, mensaje = validar_formato(texto)
    if not es_valida:
        return False, mensaje

    if jugador not in lista_de_jugadores(estado):
        return False, "Ese jugador no participa en este modo."

    accion = normalizar_jugada(texto)
    datos = estado["jugadores"][clave(jugador)]
    col, fila = datos["col"], datos["fila"]
    en_escalera = celda(estado, col, fila) == "H"

    if accion == "avanzar" and not es_libre(estado, col + 1, fila):
        return False, "No puedes atravesar paredes."
    if accion == "retroceder" and not es_libre(estado, col - 1, fila):
        return False, "No puedes atravesar paredes."
    if accion == "saltar":
        if datos["salto"] > 0 or not (hay_apoyo(estado, col, fila) or en_escalera):
            return False, "No puedes saltar en el aire."
        if not es_libre(estado, col, fila - 1):
            return False, "Hay un techo encima."
    if accion == "subir":
        if not en_escalera:
            return False, "No hay una escalera para subir."
        if not es_libre(estado, col, fila - 1):
            return False, "No puedes subir más."
    if accion == "bajar":
        if not (en_escalera or celda(estado, col, fila + 1) == "H"):
            return False, "No hay una escalera para bajar."
        if not es_libre(estado, col, fila + 1):
            return False, "No puedes bajar más."
    if accion == "abrir puerta" and not puertas_cercanas(estado, col, fila):
        return False, "No hay ninguna puerta cerca."
    return True, "Jugada aceptada: " + accion


# ------------------------- APLICAR ACCIÓN
def aplicar_accion(estado, jugador, texto):
    """Aplica UNA acción ya validada al jugador (mueve, salta, sube, abre...).
    La gravedad y los efectos se aplican después, en procesar_tick()."""
    accion = normalizar_jugada(texto)
    datos = estado["jugadores"][clave(jugador)]

    if accion == "avanzar":
        datos["col"] += 1
        datos["mira"] = "derecha"
    elif accion == "retroceder":
        datos["col"] -= 1
        datos["mira"] = "izquierda"
    elif accion == "saltar":
        datos["salto"] = ALTURA_SALTO
    elif accion == "subir":
        datos["fila"] -= 1
        datos["salto"] = 0
    elif accion == "bajar":
        datos["fila"] += 1
        datos["salto"] = 0
    elif accion == "abrir puerta":
        for puerta in puertas_cercanas(estado, datos["col"], datos["fila"]):
            estado["puertas_abiertas"].append(puerta)
        estado["eventos"].append({"jugador": jugador, "tipo": "puerta"})
    return estado


# ------------------------- FÍSICA Y EFECTOS (un paso por tick)
def aplicar_fisica(estado, jugador):
    """Sube durante el salto, o cae si no hay apoyo (en una escalera no se cae)."""
    datos = estado["jugadores"][clave(jugador)]
    col, fila = datos["col"], datos["fila"]

    if datos["salto"] > 0:
        datos["salto"] -= 1
        if es_libre(estado, col, fila - 1):
            datos["fila"] = fila - 1
        else:
            datos["salto"] = 0  # se golpea con el techo
    elif celda(estado, col, fila) != "H" and not hay_apoyo(estado, col, fila):
        datos["fila"] = fila + 1  # cae una casilla por tick

    col, fila = datos["col"], datos["fila"]
    datos["en_escalera"] = celda(estado, col, fila) == "H"
    datos["en_suelo"] = datos["salto"] == 0 and hay_apoyo(estado, col, fila)


def perder_vida(estado, jugador, motivo):
    """Quita una vida y devuelve al jugador a su casilla de inicio."""
    datos = estado["jugadores"][clave(jugador)]
    datos["vidas"] = max(0, datos["vidas"] - 1)
    datos["col"], datos["fila"] = NIVELES[estado["nivel"]]["inicios"][jugador]
    datos["salto"] = 0
    datos["en_suelo"] = True
    datos["en_escalera"] = False
    estado["eventos"].append({"jugador": jugador, "tipo": motivo})


def aplicar_efectos(estado, jugador):
    """Trampas, vacío, monedas y meta en la casilla donde quedó el jugador."""
    datos = estado["jugadores"][clave(jugador)]
    col, fila = datos["col"], datos["fila"]
    _, filas = medidas_del_mapa(estado)

    if fila >= filas:
        perder_vida(estado, jugador, "vacio")
        return
    caracter = celda(estado, col, fila)
    if caracter == "^":
        perder_vida(estado, jugador, "trampa")
        return
    if caracter == "C":
        estado["monedas_recogidas"].append([col, fila])
        datos["monedas"] += 1
        estado["eventos"].append({"jugador": jugador, "tipo": "moneda"})
    datos["en_meta"] = caracter == "G"


# ------------------------- RESULTADO
def decidir_resultado(estado):
    """Decide: 'victoria', 'derrota_vidas', 'derrota_tiempo' o 'continua'.
    El equipo gana si todos los jugadores están en la meta y pierde junto
    si alguien se queda sin vidas o se acaba el tiempo."""
    jugadores = [estado["jugadores"][clave(n)] for n in lista_de_jugadores(estado)]

    if any(d["vidas"] <= 0 for d in jugadores):
        return "derrota_vidas"
    if all(d["en_meta"] for d in jugadores):
        return "victoria"
    if estado["tiempo"] <= 0:
        return "derrota_tiempo"
    return "continua"


# ------------------------- TICK (lo llama el front a ritmo fijo)
def procesar_tick(estado, acciones=None, dt=TICK):
    """Avanza el juego un paso. acciones = {1: ["avanzar", "saltar"], 2: [...]}
    (las teclas que cada jugador tiene pulsadas en este momento).
    Las acciones inválidas se ignoran. Devuelve el estado."""
    if estado["resultado"] != "continua":
        return estado

    acciones = acciones or {}
    estado["eventos"] = []
    jugadores = lista_de_jugadores(estado)

    for jugador in jugadores:
        pedidas = acciones.get(jugador, acciones.get(str(jugador), []))
        for accion in pedidas:
            es_valida, _ = validar_accion(estado, jugador, accion)
            if es_valida:
                aplicar_accion(estado, jugador, accion)

    for jugador in jugadores:
        aplicar_fisica(estado, jugador)
        aplicar_efectos(estado, jugador)

    estado["tiempo"] = max(0.0, estado["tiempo"] - dt)
    estado["resultado"] = decidir_resultado(estado)
    return estado


def describir_resultado(resultado, estado):
    """Devuelve el texto del resultado (para que quien llame lo muestre)."""
    cooperativo = estado["modo"] == "cooperativo"
    if resultado == "victoria":
        if cooperativo:
            return "Victoria cooperativa: ambos jugadores han ganado la partida."
        return "Victoria! nivel finalizado."
    if resultado in ("derrota_vidas", "derrota_tiempo"):
        causa = (
            "Vidas insuficientes"
            if resultado == "derrota_vidas"
            else "Se acabó el tiempo"
        )
        if cooperativo:
            return "Derrota cooperativa: el equipo perdió la partida. " + causa + "."
        return "Derrota: la partida ha finalizado. " + causa + "."
    return "La partida continúa."
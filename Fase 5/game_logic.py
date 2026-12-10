# game_logic.py / Lógica del juego / The Last Platform (equipo ROR)
# Lógica en funciones, sin input() ni print() ni pygame.
# Juego LIBRE (sin turnos y sin roles): los dos jugadores actúan a la vez.
# Cada "tick" (TICK segundos) el front llama a procesar_tick() con las acciones
# que cada jugador tiene pulsadas, y la lógica aplica movimiento, gravedad,
# trampas, monedas, puertas, palancas, jefe, tiempo, cambio de nivel y resultado.
# El estado solo tiene números, textos, listas, diccionarios y None, así que se
# puede enviar por JSON (server.py).
#
# Partida = 3 niveles seguidos (1 tutorial, 2 intermedio, 3 jefe final).
# Al completar un nivel se pasa solo al siguiente DENTRO de procesar_tick():
# estado["resultado"] sigue en "continua" y estado["nivel"] cambia.
# "victoria" solo llega al terminar el último nivel con el jefe derrotado.

# ------------------------- CONSTANTES
ACCIONES = ("avanzar", "retroceder", "saltar", "subir", "bajar", "abrir puerta", "atacar")
MODOS = ("solitario", "cooperativo")

TICK = 0.125  # segundos por paso de la lógica (8 pasos por segundo)
ALTURA_SALTO = 2  # casillas que sube un salto
VIDAS_INICIALES = 3  # también es el máximo de vidas
TIEMPO_INICIAL = 300  # segundos para completar CADA nivel (no se acumulan)

SOLIDOS = ("#", "D", "R")  # no se pueden atravesar (D puerta y R reja, cerradas)
APOYOS = ("#", "D", "R", "H")  # sobre esto se puede estar de pie (H = escalera)

# Jefe final (nivel 3)
JEFE_VIDA = 24  # golpes que aguanta
JEFE_PASO_NORMAL = 3  # ticks entre cada paso del jefe
JEFE_PASO_FURIA = 2  # más rápido cuando le queda la mitad de vida o menos
ALCANCE_ATAQUE = 2  # casillas hacia donde mira el jugador
ESPERA_ATAQUE = 4  # ticks que hay que esperar entre un ataque y el siguiente

# Los 4 resultados (el equipo gana o pierde junto):
#   victoria       -> último nivel completado (jefe derrotado y todos en la meta)
#   derrota_vidas  -> alguien se quedó sin vidas
#   derrota_tiempo -> se acabó el tiempo del nivel actual
#   continua       -> la partida sigue (también al pasar de un nivel a otro)
RESULTADOS = ("victoria", "derrota_vidas", "derrota_tiempo", "continua")

# ------------------------- NIVELES
# Leyenda del mapa (posiciones = (columna, fila); la fila 0 es la de arriba):
#   #  bloque sólido (suelo / pared)      .  vacío
#   H  escalera                           D  puerta (se abre con "abrir puerta")
#   ^  trampa (quita una vida)            C  moneda
#   L  palanca (se activa con "abrir puerta" estando encima o al lado)
#   R  reja: sólida hasta que TODAS las palancas del nivel están activadas
#   B  posición inicial del jefe (en el mapa es vacío)
#   G  meta (todos los jugadores deben estar en ella)
#   Un hueco en la última fila es un vacío: caer por él quita una vida.
NIVEL_1 = {
    "nombre": "Nivel 1: Tutorial",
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

NIVEL_2 = {
    "nombre": "Nivel 2: Las palancas",
    "mapa": [
        "######################",
        "#................R...#",
        "#L...^.C..^..C...R.GG#",
        "##H###################",
        "#.H............D.....#",
        "#.H............D.....#",
        "#.H..C...^^..C.D.....#",
        "####################H#",
        "#...................H#",
        "#...................H#",
        "#...C......^.....C.LH#",
        "#######..#####..######",
    ],
    "inicios": {1: (1, 10), 2: (2, 10)},
}

NIVEL_3 = {
    "nombre": "Nivel 3: Jefe final",
    "mapa": [
        "####################",
        "#..................#",
        "#GG...........C....#",
        "####H.........######",
        "#...H..............#",
        "#...H..............#",
        "#...H..............#",
        "#...H..............#",
        "#...H...C....C.....#",
        "#...H..............#",
        "#.^.H....B.......^.#",
        "####################",
    ],
    "inicios": {1: (16, 2), 2: (17, 2)},
    "jefe": True,
}

NIVELES = {1: NIVEL_1, 2: NIVEL_2, 3: NIVEL_3}
NIVEL_FINAL = len(NIVELES)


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
        "monedas": 0,  # monedas de toda la partida
        "ataque_espera": 0,  # ticks que faltan para poder volver a atacar
    }


def buscar_en_mapa(nivel, caracter):
    """Lista de [columna, fila] donde aparece ese carácter en el mapa del nivel."""
    encontradas = []
    for fila, texto in enumerate(NIVELES[nivel]["mapa"]):
        for col, letra in enumerate(texto):
            if letra == caracter:
                encontradas.append([col, fila])
    return encontradas


def crear_jefe(nivel):
    """Crea el jefe del nivel (diccionario) o None si el nivel no tiene jefe."""
    if not NIVELES[nivel].get("jefe"):
        return None
    col, fila = buscar_en_mapa(nivel, "B")[0]
    return {
        "nombre": "Jefe final",
        "vida": JEFE_VIDA,
        "vida_max": JEFE_VIDA,
        "col": col,
        "fila": fila,
        "direccion": "izquierda",
        "espera": JEFE_PASO_NORMAL,  # ticks que faltan para su próximo paso
        "furia": False,  # True con la mitad de vida o menos (se mueve más rápido)
        "derrotado": False,
    }


def iniciar_nivel(estado, nivel):
    """Prepara el nivel: cronómetro a TIEMPO_INICIAL, jugadores en su inicio,
    puertas, monedas y palancas del nivel sin usar, y el jefe si lo hay.
    Las vidas y las monedas de cada jugador se conservan."""
    estado["nivel"] = nivel
    estado["tiempo"] = float(TIEMPO_INICIAL)
    estado["puertas_abiertas"] = []  # lista de [columna, fila]
    estado["monedas_recogidas"] = []  # lista de [columna, fila]
    estado["palancas_activadas"] = []  # lista de [columna, fila]
    estado["rejas_abiertas"] = not buscar_en_mapa(nivel, "R")
    estado["jefe"] = crear_jefe(nivel)
    for numero in lista_de_jugadores(estado):
        datos = estado["jugadores"][clave(numero)]
        datos["col"], datos["fila"] = NIVELES[nivel]["inicios"][numero]
        datos["mira"] = "derecha"
        datos["salto"] = 0
        datos["en_suelo"] = True
        datos["en_escalera"] = False
        datos["en_meta"] = False
        datos["ataque_espera"] = 0
    return estado


def crear_estado(modo, nick_j1, nick_j2=None, nivel=1):
    """Crea el estado inicial. modo: 'solitario' (solo J1) o 'cooperativo' (J1 y J2)."""
    estado = {
        "modo": modo,
        "nivel": nivel,
        "jugadores": {"j1": crear_jugador(1, nick_j1, nivel)},
        "eventos": [],  # lo ocurrido en el último tick (para sonidos o efectos)
        "resultado": "continua",
    }
    if modo == "cooperativo":
        estado["jugadores"]["j2"] = crear_jugador(2, nick_j2, nivel)
    return iniciar_nivel(estado, nivel)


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


def progreso_del_nivel(estado):
    """Resumen del avance (para el HUD): nivel, monedas, palancas y vida del jefe."""
    jefe = estado["jefe"]
    return {
        "nivel": estado["nivel"],
        "niveles": NIVEL_FINAL,
        "nombre": NIVELES[estado["nivel"]]["nombre"],
        "tiempo": estado["tiempo"],
        "monedas": len(estado["monedas_recogidas"]),
        "total_monedas": total_monedas(estado),
        "palancas": len(estado["palancas_activadas"]),
        "total_palancas": len(buscar_en_mapa(estado["nivel"], "L")),
        "rejas_abiertas": estado["rejas_abiertas"],
        "jefe_vida": jefe["vida"] if jefe else None,
        "jefe_vida_max": jefe["vida_max"] if jefe else None,
    }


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
    if caracter == "R" and estado["rejas_abiertas"]:
        return "."
    if caracter == "B":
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


def palancas_cercanas(estado, col, fila):
    """Palancas sin activar en la casilla del jugador o a su lado (izquierda/derecha)."""
    encontradas = []
    for dc in (0, 1, -1):
        posicion = [col + dc, fila]
        if celda(estado, col + dc, fila) == "L" and posicion not in estado["palancas_activadas"]:
            encontradas.append(posicion)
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
    if accion == "abrir puerta":
        if not puertas_cercanas(estado, col, fila) and not palancas_cercanas(estado, col, fila):
            return False, "No hay ninguna puerta ni palanca cerca."
    if accion == "atacar":
        jefe = estado["jefe"]
        if jefe is None or jefe["derrotado"]:
            return False, "No hay ningún enemigo que atacar."
        if datos["ataque_espera"] > 0:
            return False, "Espera un momento antes de volver a atacar."
    return True, "Jugada aceptada: " + accion


# ------------------------- APLICAR ACCIÓN
def activar_palancas(estado, jugador, palancas):
    """Activa las palancas indicadas; si ya están todas, abre las rejas."""
    for palanca in palancas:
        estado["palancas_activadas"].append(palanca)
        estado["eventos"].append({"jugador": jugador, "tipo": "palanca"})
    total = len(buscar_en_mapa(estado["nivel"], "L"))
    if not estado["rejas_abiertas"] and len(estado["palancas_activadas"]) >= total:
        estado["rejas_abiertas"] = True
        estado["eventos"].append({"jugador": jugador, "tipo": "rejas"})


def aplicar_accion(estado, jugador, texto):
    """Aplica UNA acción ya validada al jugador (mueve, salta, sube, abre, ataca...).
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
        puertas = puertas_cercanas(estado, datos["col"], datos["fila"])
        for puerta in puertas:
            estado["puertas_abiertas"].append(puerta)
        if puertas:
            estado["eventos"].append({"jugador": jugador, "tipo": "puerta"})
        activar_palancas(estado, jugador, palancas_cercanas(estado, datos["col"], datos["fila"]))
    elif accion == "atacar":
        datos["ataque_espera"] = ESPERA_ATAQUE
        estado["eventos"].append({"jugador": jugador, "tipo": "ataque"})
        if jefe_en_alcance(estado, jugador):
            golpear_jefe(estado, jugador)
    return estado


# ------------------------- JEFE FINAL
def jefe_en_alcance(estado, jugador):
    """True si el jefe está hacia donde mira el jugador, a ALCANCE_ATAQUE casillas
    o menos, en la misma fila o una fila por debajo (golpe desde un salto)."""
    jefe = estado["jefe"]
    if jefe is None or jefe["derrotado"]:
        return False
    datos = estado["jugadores"][clave(jugador)]
    distancia = jefe["col"] - datos["col"]
    if datos["mira"] == "izquierda":
        distancia = -distancia
    return 0 <= distancia <= ALCANCE_ATAQUE and jefe["fila"] - datos["fila"] in (0, 1)


def jefe_puede_pisar(estado, col, fila):
    """El jefe camina solo por suelo firme: sin paredes, sin huecos y sin trampas."""
    return es_libre(estado, col, fila) and hay_apoyo(estado, col, fila) and celda(estado, col, fila) != "^"


def golpear_jefe(estado, jugador):
    """Quita una vida al jefe, lo empuja una casilla y revisa furia y derrota."""
    jefe = estado["jefe"]
    jefe["vida"] = max(0, jefe["vida"] - 1)
    estado["eventos"].append({"jugador": jugador, "tipo": "golpe_jefe"})
    empuje = 1 if jefe["col"] >= estado["jugadores"][clave(jugador)]["col"] else -1
    if jefe_puede_pisar(estado, jefe["col"] + empuje, jefe["fila"]):
        jefe["col"] += empuje
    if not jefe["furia"] and jefe["vida"] <= jefe["vida_max"] // 2:
        jefe["furia"] = True
        estado["eventos"].append({"jugador": jugador, "tipo": "furia_jefe"})
    if jefe["vida"] == 0:
        jefe["derrotado"] = True
        estado["eventos"].append({"jugador": jugador, "tipo": "jefe_derrotado"})


def mover_jefe(estado):
    """Patrulla de lado a lado: da un paso cada JEFE_PASO_NORMAL ticks
    (JEFE_PASO_FURIA en furia) y se da la vuelta al llegar a un borde o trampa."""
    jefe = estado["jefe"]
    if jefe is None or jefe["derrotado"]:
        return
    jefe["espera"] -= 1
    if jefe["espera"] > 0:
        return
    jefe["espera"] = JEFE_PASO_FURIA if jefe["furia"] else JEFE_PASO_NORMAL
    paso = 1 if jefe["direccion"] == "derecha" else -1
    if not jefe_puede_pisar(estado, jefe["col"] + paso, jefe["fila"]):
        jefe["direccion"] = "izquierda" if paso == 1 else "derecha"
        paso = -paso
    if jefe_puede_pisar(estado, jefe["col"] + paso, jefe["fila"]):
        jefe["col"] += paso


def revisar_contacto_jefe(estado):
    """El jugador que comparte casilla con el jefe pierde una vida."""
    jefe = estado["jefe"]
    if jefe is None or jefe["derrotado"]:
        return
    for jugador in lista_de_jugadores(estado):
        datos = estado["jugadores"][clave(jugador)]
        if datos["vidas"] > 0 and datos["col"] == jefe["col"] and datos["fila"] == jefe["fila"]:
            perder_vida(estado, jugador, "jefe")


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
    datos["en_meta"] = False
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


# ------------------------- RESULTADO Y PROGRESIÓN
def nivel_completado(estado):
    """True si todos los jugadores están en la meta (y el jefe, si hay, derrotado)."""
    jefe = estado["jefe"]
    if jefe is not None and not jefe["derrotado"]:
        return False
    return all(
        estado["jugadores"][clave(n)]["en_meta"] for n in lista_de_jugadores(estado)
    )


def avanzar_nivel(estado):
    """Pasa al siguiente nivel: cada jugador recupera 1 vida (máximo VIDAS_INICIALES)
    y el cronómetro vuelve a TIEMPO_INICIAL."""
    for numero in lista_de_jugadores(estado):
        datos = estado["jugadores"][clave(numero)]
        datos["vidas"] = min(VIDAS_INICIALES, datos["vidas"] + 1)
    iniciar_nivel(estado, estado["nivel"] + 1)
    estado["eventos"].append({"jugador": 1, "tipo": "nivel", "nivel": estado["nivel"]})


def decidir_resultado(estado):
    """Decide: 'victoria', 'derrota_vidas', 'derrota_tiempo' o 'continua'.
    El equipo gana al completar el último nivel y pierde junto si alguien se
    queda sin vidas o se acaba el tiempo del nivel."""
    jugadores = [estado["jugadores"][clave(n)] for n in lista_de_jugadores(estado)]

    if any(d["vidas"] <= 0 for d in jugadores):
        return "derrota_vidas"
    if estado["nivel"] >= NIVEL_FINAL and nivel_completado(estado):
        return "victoria"
    if estado["tiempo"] <= 0:
        return "derrota_tiempo"
    return "continua"


# ------------------------- TICK (lo llama el front a ritmo fijo)
def limpiar_acciones(pedidas):
    """Deja solo textos, normalizados y sin repetir (así nadie avanza varias
    casillas en un mismo tick mandando la misma acción muchas veces)."""
    if not isinstance(pedidas, (list, tuple)):
        return []
    limpias = []
    for accion in pedidas:
        if isinstance(accion, str):
            accion = normalizar_jugada(accion)
            if accion not in limpias:
                limpias.append(accion)
    return limpias


def procesar_tick(estado, acciones=None, dt=TICK):
    """Avanza el juego un paso. acciones = {1: ["avanzar", "saltar"], 2: [...]}
    (las teclas que cada jugador tiene pulsadas en este momento).
    Las acciones inválidas se ignoran. Si el nivel se completa, pasa solo al
    siguiente (el resultado sigue en 'continua'). Devuelve el estado."""
    if estado["resultado"] != "continua":
        return estado

    if not isinstance(acciones, dict):
        acciones = {}
    estado["eventos"] = []
    jugadores = lista_de_jugadores(estado)

    for jugador in jugadores:
        datos = estado["jugadores"][clave(jugador)]
        datos["ataque_espera"] = max(0, datos["ataque_espera"] - 1)
        pedidas = acciones.get(jugador, acciones.get(str(jugador), []))
        for accion in limpiar_acciones(pedidas):
            es_valida, _ = validar_accion(estado, jugador, accion)
            if es_valida:
                aplicar_accion(estado, jugador, accion)

    for jugador in jugadores:
        aplicar_fisica(estado, jugador)
        aplicar_efectos(estado, jugador)

    revisar_contacto_jefe(estado)
    mover_jefe(estado)
    revisar_contacto_jefe(estado)

    estado["tiempo"] = max(0.0, estado["tiempo"] - dt)
    vivos = all(estado["jugadores"][clave(n)]["vidas"] > 0 for n in jugadores)
    if vivos and estado["nivel"] < NIVEL_FINAL and nivel_completado(estado):
        avanzar_nivel(estado)  # el cronómetro vuelve a TIEMPO_INICIAL
    estado["resultado"] = decidir_resultado(estado)
    return estado


def describir_resultado(resultado, estado):
    """Devuelve el texto del resultado (para que quien llame lo muestre)."""
    cooperativo = estado["modo"] == "cooperativo"
    if resultado == "victoria":
        if cooperativo:
            return ("Victoria cooperativa: derrotaron al jefe y completaron los "
                    + str(NIVEL_FINAL) + " niveles.")
        return "¡Victoria! Derrotaste al jefe y completaste los " + str(NIVEL_FINAL) + " niveles."
    if resultado in ("derrota_vidas", "derrota_tiempo"):
        causa = (
            "Vidas insuficientes"
            if resultado == "derrota_vidas"
            else "Se acabó el tiempo"
        )
        lugar = " en el " + NIVELES[estado["nivel"]]["nombre"]
        if cooperativo:
            return "Derrota cooperativa: el equipo perdió la partida" + lugar + ". " + causa + "."
        return "Derrota: la partida ha finalizado" + lugar + ". " + causa + "."
    return "La partida continúa."

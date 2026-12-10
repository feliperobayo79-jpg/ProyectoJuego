# client.py / Cliente (Jugador 2) / The Last Platform (equipo ROR)
# Modo multijugador en la red local (LAN): se une a la sala de server.py con el código
# de 4 caracteres y un nickname (RF-01, RF-02), y juega en tiempo real: manda sus acciones
# al servidor y muestra el mapa y el marcador de ambos jugadores (RF-03) cada vez que algo cambia.
# El cliente no tiene reglas propias: valida con game_logic.validar_accion y reutiliza
# las funciones de pantalla de juego.py para no repetir código.
#
# Protocolo (mensajes JSON, uno por línea) — es el de server.py:
#   cliente -> servidor: {"tipo": "unirse", "codigo": "AB12", "nick": "Luis"}
#                        {"tipo": "acciones", "acciones": ["avanzar", "saltar"]}
#                        {"tipo": "salir"}
#   servidor -> cliente: {"tipo": "error", "campo": "codigo"|"nick", "mensaje": ...}
#                        {"tipo": "ok", "nick_j1": ..., "nick_j2": ...}
#                        {"tipo": "inicio" | "estado" | "fin", "estado": {...}, "mensaje": ...}
# Los tipos de mensaje que no conoce los ignora.

import json
import socket
import threading
import time

import game_logic
from juego import ATAJOS, mostrar_eventos, mostrar_pantalla, pedir_nickname

PORT = 5000
MI_NUMERO = 2  # el cliente es siempre el Jugador 2
# El servidor mantiene la última acción recibida hasta que llegue otra, así que cada paso
# se "suelta" a los 0,13 s (un poco más que un tick de 0,125 s): dura un tick, a veces dos.
SEGUNDOS_POR_PASO = game_logic.TICK + 0.005


# ------------------------- RED
def enviar(conexion, mensaje):
    """Envía un diccionario como una línea JSON. Devuelve False si falló."""
    try:
        conexion.sendall((json.dumps(mensaje) + "\n").encode("utf-8"))
        return True
    except OSError:
        return False


def recibir(archivo):
    """Recibe una línea JSON. Devuelve None si el servidor cerró la conexión
    y {} si llegó algo que no es un objeto JSON (se ignora)."""
    try:
        linea = archivo.readline()
    except (OSError, ValueError):
        return None
    if linea == "":
        return None
    try:
        datos = json.loads(linea)
    except ValueError:
        return {}
    return datos if isinstance(datos, dict) else {}


def conectar():
    """Pide la IP del servidor hasta lograr conectarse."""
    while True:
        ip = input("IP del servidor (Enter = esta misma computadora): ").strip() or "127.0.0.1"
        try:
            conexion = socket.create_connection((ip, PORT), timeout=5)
            conexion.settimeout(None)  # después de conectar se espera sin límite
            return conexion
        except OSError:
            print("No se pudo conectar a " + ip + ":" + str(PORT)
                  + ". Revisa que el servidor esté abierto y que la IP sea la correcta.")


# ------------------------- UNIRSE A LA SALA (RF-01 y RF-02)
def pedir_codigo():
    """Pide el código de sala de 4 caracteres."""
    codigo = ""
    while len(codigo) != 4:
        codigo = input("Código de la sala (4 caracteres): ").strip().upper()
        if len(codigo) != 4:
            print("El código tiene 4 caracteres.")
    return codigo


def unirse(conexion, archivo):
    """Envía código y nickname hasta que el servidor los acepte.
    Devuelve True si quedó dentro de la sala."""
    codigo = pedir_codigo()
    nick = pedir_nickname(MI_NUMERO)
    while True:
        if not enviar(conexion, {"tipo": "unirse", "codigo": codigo, "nick": nick}):
            print("Se perdió la conexión con el servidor.")
            return False
        while True:  # esperar la respuesta (se ignora lo que no sea ok o error)
            respuesta = recibir(archivo)
            if respuesta is None:
                print("El servidor cerró la conexión (demasiados intentos o se cayó).")
                return False
            tipo = respuesta.get("tipo")
            if tipo == "ok":
                print("Te uniste a la sala de " + str(respuesta.get("nick_j1", "Jugador 1")) + ".")
                return True
            if tipo == "error":
                print(respuesta.get("mensaje", "Error al unirse."))
                if respuesta.get("campo") == "nick":
                    nick = pedir_nickname(MI_NUMERO)
                else:
                    codigo = pedir_codigo()
                break


# ------------------------- PARTIDA
class Partida:
    """Lo que comparten el hilo que recibe y el hilo del teclado."""

    def __init__(self):
        self.estado = None
        self.firma = None
        self.terminada = threading.Event()
        self.bloqueo = threading.Lock()


def firma_de(estado):
    """Resumen de lo que se ve (sin el tiempo), para imprimir solo cuando algo cambia."""
    jugadores = tuple(
        (d["col"], d["fila"], d["vidas"], d["monedas"], d["en_meta"])
        for d in estado["jugadores"].values()
    )
    jefe = estado.get("jefe")
    datos_jefe = (jefe["col"], jefe["fila"], jefe["vida"]) if jefe else None
    return (jugadores, len(estado["puertas_abiertas"]), len(estado["palancas_activadas"]),
            estado["nivel"], datos_jefe, estado["resultado"])


def mostrar_ayuda():
    print()
    print("Controles: escribe uno o varios pasos separados por espacio y pulsa Enter.")
    print("Cada paso son letras que se hacen a la vez:")
    print("  d avanzar | a retroceder | w saltar | e subir | s bajar | p abrir puerta o palanca"
          " | x atacar | z esperar")
    print("Ejemplo:  d d dw d   (avanza, avanza, avanza y salta, avanza).  'salir' para irte.")
    print("Mapa: # bloque | H escalera | D puerta | ^ trampa | C moneda | L palanca (l activada)"
          " | R reja | B jefe | G meta | 1 y 2 jugadores")
    print("Son 3 niveles. En el nivel 3 ataca al jefe con x (a 2 casillas o menos, mirando hacia él).")
    print("Objetivo: que los DOS jugadores estén en la meta (G) antes de que se acabe el tiempo.")


def mostrar_vista(estado):
    print()
    mostrar_pantalla(estado)
    mostrar_eventos(estado)


def recibir_partida(archivo, partida):
    """Hilo principal: muestra lo que manda el servidor hasta que termine la partida."""
    while True:
        mensaje = recibir(archivo)
        if mensaje is None:
            print("El servidor cerró la conexión.")
            partida.terminada.set()
            return
        tipo = mensaje.get("tipo")
        if tipo not in ("inicio", "estado", "fin") or "estado" not in mensaje:
            continue  # cualquier otro mensaje se ignora

        estado = mensaje["estado"]
        with partida.bloqueo:
            partida.estado = estado
        if tipo == "inicio":
            mostrar_ayuda()
            mostrar_vista(estado)
            partida.firma = firma_de(estado)
        elif tipo == "estado":
            firma = firma_de(estado)
            if firma != partida.firma or estado["eventos"]:
                mostrar_vista(estado)
                partida.firma = firma
        else:  # fin
            mostrar_vista(estado)
            print("FIN: " + mensaje.get("mensaje", ""))
            partida.terminada.set()
            return


def leer_pasos(linea):
    """Convierte 'd d dw' en [['avanzar'], ['avanzar'], ['avanzar', 'saltar']].
    Devuelve (pasos, mensaje_de_error)."""
    pasos = []
    for paso in linea.replace(",", " ").lower().split():
        acciones = []
        for letra in paso:
            if letra not in ATAJOS:
                return None, "La letra '" + letra + "' no es una acción. Usa d, a, w, e, s, p, x o z."
            if ATAJOS[letra] != "esperar":
                acciones.append(ATAJOS[letra])
        pasos.append(acciones)
    return pasos, ""


def teclado(conexion, partida):
    """Hilo del teclado: lee lo que escribes y lo manda al servidor."""
    while not partida.terminada.is_set():
        try:
            linea = input()
        except EOFError:
            return
        if linea.strip().lower() == "salir":
            enviar(conexion, {"tipo": "salir"})
            partida.terminada.set()
            return
        pasos, error = leer_pasos(linea)
        if pasos is None:
            print(error)
            continue
        if not pasos:
            continue

        # La primera acción se comprueba con game_logic contra el estado actual; las siguientes
        # dependen de cómo quede el personaje, así que las valida el servidor.
        with partida.bloqueo:
            estado = partida.estado
        if estado is not None:
            validas = []
            for accion in pasos[0]:
                es_valida, mensaje = game_logic.validar_accion(estado, MI_NUMERO, accion)
                if es_valida:
                    validas.append(accion)
                else:
                    print(mensaje)
            pasos[0] = validas

        for acciones in pasos:
            if not enviar(conexion, {"tipo": "acciones", "acciones": acciones}):
                partida.terminada.set()
                return
            time.sleep(SEGUNDOS_POR_PASO)
        enviar(conexion, {"tipo": "acciones", "acciones": []})  # soltar las teclas


def main():
    conexion = conectar()
    archivo = conexion.makefile("r", encoding="utf-8", newline="\n")
    try:
        if not unirse(conexion, archivo):
            return
        partida = Partida()
        threading.Thread(target=teclado, args=(conexion, partida), daemon=True).start()
        recibir_partida(archivo, partida)
    except KeyboardInterrupt:
        print("\nSaliste de la partida.")
        enviar(conexion, {"tipo": "salir"})
    finally:
        for recurso in (archivo, conexion):
            try:
                recurso.close()
            except OSError:
                pass


if __name__ == "__main__":
    main()

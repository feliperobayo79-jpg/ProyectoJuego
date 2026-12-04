# server.py / Servidor (Jugador 1) / The Last Platform (equipo ROR)
# Servidor del modo cooperativo en LAN. Crea el socket y genera un código de sala
# de 4 caracteres (RF-01); espera al Jugador 2 (client.py), valida el código y el
# nickname (RF-02) y corre el juego a ritmo fijo con game_logic.procesar_tick().
# En cada tick recibe las acciones pulsadas por el cliente, las procesa con las
# mismas funciones de game_logic.py y envía el estado a la pantalla del cliente,
# así ambas pantallas muestran el marcador (RF-03).
# Protocolo: mensajes JSON, uno por línea (terminados en "\n").
#   cliente -> servidor: {"tipo": "unirse", "codigo": "AB12", "nick": "Ana"}
#                        {"tipo": "acciones", "acciones": ["avanzar", "saltar"]}
#                        {"tipo": "salir"}
#   servidor -> cliente: {"tipo": "error", "campo": "codigo"|"nick", "mensaje": "..."}
#                        {"tipo": "ok", "nick_j1": "...", "nick_j2": "..."}
#                        {"tipo": "inicio" | "estado" | "fin", "estado": {...}, "mensaje": "..."}

import json
import secrets
import socket
import threading
import time

import game_logic

HOST = "0.0.0.0"  # escucha en toda la red local
PORT = 5000

LARGO_CODIGO = 4
ALFABETO_CODIGO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sin 0/O ni 1/I para no confundir
NICK_MIN = 1
NICK_MAX = 12

MAX_INTENTOS_CODIGO = 3  # después de esto se cierra la conexión
MAX_INTENTOS_TOTALES = 10  # contando mensajes mal formados y nicks inválidos
MAX_LINEA = 4096  # tamaño máximo de un mensaje
SEGUNDOS_PARA_UNIRSE = 30  # tiempo que tiene el cliente para completar su registro
SEGUNDOS_ACCIONES_J1 = 0.25  # cuánto dura una acción del J1 si no se renueva


# ------------------------- VALIDACIONES (RF-01 y RF-02)
def generar_codigo():
    """Genera el código de sala de 4 caracteres."""
    return "".join(secrets.choice(ALFABETO_CODIGO) for _ in range(LARGO_CODIGO))


def validar_nick(nick, nick_otro=None):
    """Valida un nickname: de 1 a 12 caracteres y distinto al del otro jugador.
    Devuelve (es_valido, mensaje)."""
    if not isinstance(nick, str):
        return False, "El nickname debe ser un texto."
    nick = nick.strip()
    if not (NICK_MIN <= len(nick) <= NICK_MAX):
        return False, "Nickname no válido: usa de 1 a 12 caracteres."
    if nick_otro is not None and nick.casefold() == nick_otro.strip().casefold():
        return False, "El nickname debe ser distinto al del Jugador 1."
    return True, "Nickname correcto."


def validar_codigo(recibido, esperado):
    """Valida el código de sala que escribió el cliente.
    Devuelve (es_valido, mensaje)."""
    if not isinstance(recibido, str):
        return False, "Escribe el código de sala."
    if recibido.strip().upper() != esperado:
        return False, "Código de sala incorrecto."
    return True, "Código correcto."


# ------------------------- ENVIAR / RECIBIR
def recibir(archivo):
    """Lee una línea JSON. Devuelve el diccionario, None si se cerró la conexión,
    o {} si el mensaje es inválido (no es JSON, no es un objeto o es muy largo).
    Puede lanzar OSError (conexión caída o tiempo agotado)."""
    linea = archivo.readline(MAX_LINEA)
    if linea == "":
        return None
    if not linea.endswith("\n"):
        return {}
    try:
        datos = json.loads(linea)
    except ValueError:
        return {}
    return datos if isinstance(datos, dict) else {}


# ------------------------- SERVIDOR
class Servidor:
    """Servidor del juego. El Jugador 1 juega en este mismo programa."""

    def __init__(self, nick_j1, host=HOST, port=PORT):
        self.nick_j1 = nick_j1.strip()
        self.nick_j2 = None
        self.host = host
        self.port = port
        self.codigo = generar_codigo()
        self.estado = None

        self.escucha = None
        self.conexion = None
        self.archivo = None
        self.cliente_conectado = False

        self.detener = threading.Event()
        self.bloqueo = threading.Lock()  # protege las acciones y el envío
        self.acciones_j1 = ([], 0.0)  # (acciones, hora en que vencen)
        self.acciones_j2 = []

    # ---- conexión
    def abrir(self):
        """Crea el socket y empieza a escuchar. Devuelve el código de sala."""
        self.escucha = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.escucha.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.escucha.bind((self.host, self.port))
        self.escucha.listen(1)
        self.escucha.settimeout(1.0)  # para poder interrumpir con Ctrl+C
        return self.codigo

    def esperar_jugador_2(self):
        """Espera hasta que un cliente se registre con el código y un nick válidos.
        Devuelve True cuando el Jugador 2 queda conectado."""
        while not self.detener.is_set():
            try:
                conexion, direccion = self.escucha.accept()
            except socket.timeout:
                continue
            except OSError:
                return False

            print("Conexión recibida de", direccion[0])
            archivo = conexion.makefile("r", encoding="utf-8", errors="replace", newline="\n")
            nick = self._registrar(conexion, archivo)
            if nick is None:
                print("Conexión rechazada.")
                self._cerrar_conexion(conexion, archivo)
                continue

            conexion.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            conexion.settimeout(None)
            self.conexion, self.archivo, self.nick_j2 = conexion, archivo, nick
            self.cliente_conectado = True
            self.escucha.close()  # ya no entra nadie más
            self._enviar({"tipo": "ok", "nick_j1": self.nick_j1, "nick_j2": self.nick_j2})
            return True
        return False

    def _registrar(self, conexion, archivo):
        """Pide código y nick hasta que sean válidos. Devuelve el nick o None."""
        conexion.settimeout(SEGUNDOS_PARA_UNIRSE)
        fallos_codigo = 0
        intentos = 0
        while intentos < MAX_INTENTOS_TOTALES:
            intentos += 1
            try:
                mensaje = recibir(archivo)
            except OSError:  # se cayó o se acabó el tiempo
                return None
            if mensaje is None:
                return None

            if mensaje.get("tipo") != "unirse":
                self._enviar_a(conexion, {"tipo": "error", "campo": "codigo",
                                          "mensaje": "Mensaje inválido: falta unirse."})
                continue

            es_valido, texto = validar_codigo(mensaje.get("codigo"), self.codigo)
            if not es_valido:
                fallos_codigo += 1
                self._enviar_a(conexion, {"tipo": "error", "campo": "codigo", "mensaje": texto})
                if fallos_codigo >= MAX_INTENTOS_CODIGO:
                    return None
                continue

            es_valido, texto = validar_nick(mensaje.get("nick"), self.nick_j1)
            if not es_valido:
                self._enviar_a(conexion, {"tipo": "error", "campo": "nick", "mensaje": texto})
                continue
            return mensaje["nick"].strip()
        return None

    def _enviar_a(self, conexion, mensaje):
        """Envía un mensaje por una conexión. Devuelve False si falló."""
        try:
            conexion.sendall((json.dumps(mensaje) + "\n").encode("utf-8"))
            return True
        except OSError:
            return False

    def _enviar(self, mensaje):
        """Envía un mensaje al Jugador 2. Si falla, lo marca como desconectado."""
        with self.bloqueo:
            ok = self.conexion is not None and self._enviar_a(self.conexion, mensaje)
        if not ok:
            self.cliente_conectado = False
        return ok

    def _cerrar_conexion(self, conexion, archivo):
        for recurso in (archivo, conexion):
            try:
                recurso.close()
            except OSError:
                pass

    # ---- acciones de los jugadores
    def poner_acciones_j1(self, acciones, duracion=SEGUNDOS_ACCIONES_J1):
        """El front del Jugador 1 llama a esto con sus teclas pulsadas."""
        if not isinstance(acciones, (list, tuple)):
            return
        limpias = [a for a in acciones if isinstance(a, str)][: len(game_logic.ACCIONES)]
        with self.bloqueo:
            self.acciones_j1 = (limpias, time.monotonic() + duracion)

    def _leer_acciones_j1(self):
        with self.bloqueo:
            acciones, vence = self.acciones_j1
        return acciones if time.monotonic() < vence else []

    def _leer_acciones_j2(self):
        with self.bloqueo:
            return list(self.acciones_j2)

    def _escuchar_cliente(self):
        """Hilo que recibe lo que manda el Jugador 2 mientras se juega."""
        while not self.detener.is_set():
            try:
                mensaje = recibir(self.archivo)
            except (OSError, ValueError):  # incluye ConnectionResetError
                mensaje = None
            if mensaje is None:
                self.cliente_conectado = False
                return

            tipo = mensaje.get("tipo")
            if tipo == "salir":
                self.cliente_conectado = False
                return
            if tipo == "acciones":
                acciones = mensaje.get("acciones")  # sin la clave: se ignora, no falla
                if isinstance(acciones, list):
                    limpias = [a for a in acciones if isinstance(a, str)]
                    with self.bloqueo:
                        self.acciones_j2 = limpias[: len(game_logic.ACCIONES)]
            # cualquier otro mensaje se ignora

    # ---- partida
    def jugar(self, obtener_acciones_j1=None, al_actualizar=None):
        """Corre la partida hasta que termine o se desconecte el Jugador 2.
        obtener_acciones_j1: función opcional que devuelve las acciones del J1
            (si no se da, se usan las que se pongan con poner_acciones_j1()).
        al_actualizar: función opcional que recibe el estado después de cada tick.
        Devuelve el resultado ('victoria', 'derrota_vidas', 'derrota_tiempo')
        o None si la partida se cortó."""
        self.estado = game_logic.crear_estado("cooperativo", self.nick_j1, self.nick_j2)
        self._enviar({"tipo": "inicio", "estado": self.estado})
        threading.Thread(target=self._escuchar_cliente, daemon=True).start()

        siguiente = time.monotonic()
        while self.estado["resultado"] == "continua":
            if self.detener.is_set() or not self.cliente_conectado:
                break

            if obtener_acciones_j1 is not None:
                acciones_j1 = obtener_acciones_j1()
            else:
                acciones_j1 = self._leer_acciones_j1()
            acciones = {1: acciones_j1, 2: self._leer_acciones_j2()}
            game_logic.procesar_tick(self.estado, acciones)

            if al_actualizar is not None:
                al_actualizar(self.estado)
            if not self._enviar({"tipo": "estado", "estado": self.estado}):
                break

            siguiente += game_logic.TICK
            espera = siguiente - time.monotonic()
            if espera > 0:
                time.sleep(espera)
            else:
                siguiente = time.monotonic()  # se atrasó: no acumular retraso

        resultado = self.estado["resultado"]
        if resultado == "continua":
            return None
        texto = game_logic.describir_resultado(resultado, self.estado)
        self._enviar({"tipo": "fin", "estado": self.estado, "mensaje": texto})
        return resultado

    def cerrar(self):
        """Cierra todo."""
        self.detener.set()
        for recurso in (self.archivo, self.conexion, self.escucha):
            if recurso is not None:
                try:
                    recurso.close()
                except OSError:
                    pass


# ------------------------- PROGRAMA PRINCIPAL (prueba por consola)
def pedir_nick_j1():
    """Pide el nick del Jugador 1 hasta que sea válido (RF-02)."""
    while True:
        nick = input("Nickname del Jugador 1: ")
        es_valido, mensaje = validar_nick(nick)
        if es_valido:
            return nick.strip()
        print(mensaje)


def controles_por_consola(servidor):
    """Para probar sin pantalla: escribe acciones separadas por coma
    (ej: avanzar,saltar) y se aplican al Jugador 1 durante medio segundo."""
    while not servidor.detener.is_set():
        try:
            linea = input()
        except EOFError:
            return
        acciones = [a.strip() for a in linea.split(",") if a.strip()]
        servidor.poner_acciones_j1(acciones, duracion=0.5)


def main():
    servidor = Servidor(pedir_nick_j1())
    try:
        codigo = servidor.abrir()
        print(f"Código de sala: {codigo}  (puerto {servidor.port})")
        print("Esperando al Jugador 2...")
        if not servidor.esperar_jugador_2():
            return
        print(f"{servidor.nick_j2} (Jugador 2) conectado. ¡Empieza la partida!")

        threading.Thread(target=controles_por_consola, args=(servidor,), daemon=True).start()
        resultado = servidor.jugar()
        if resultado is None:
            print("El Jugador 2 se desconectó. Partida terminada.")
        else:
            print("FIN:", game_logic.describir_resultado(resultado, servidor.estado))
    except KeyboardInterrupt:
        print("\nServidor detenido.")
    finally:
        servidor.cerrar()


if __name__ == "__main__":
    main()

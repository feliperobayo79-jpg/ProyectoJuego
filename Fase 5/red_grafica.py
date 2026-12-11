# red_grafica.py · Conexión LAN para juego_grafico.py · The Last Platform (equipo ROR)
# Une el juego gráfico con server.py y client.py SIN bloquear la ventana de pygame:
# toda la red corre en hilos y la ventana solo lee "estado", "eventos" y "fase".
#   SesionHost    -> Jugador 1: crea la sala (server.Servidor) y espera al Jugador 2.
#   SesionCliente -> Jugador 2: se une con IP + código + nickname (client.py).
# No tiene reglas del juego: el servidor es quien corre game_logic.procesar_tick().

import copy
import socket
import threading
import time

import client
from server import Servidor

# Un toque corto de tecla se mantiene un poco más que un tick (igual que client.py)
SEGUNDOS_PASO = client.SEGUNDOS_POR_PASO


def ip_local():
    """IP de esta computadora en la red local (la que debe escribir el Jugador 2)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))  # no envía nada: solo elige la interfaz de red
        return s.getsockname()[0]
    except OSError:
        pass
    finally:
        s.close()
    try:  # sin internet (red local sin salida): se prueba con el nombre del equipo
        return socket.gethostbyname(socket.gethostname())
    except OSError:
        return "127.0.0.1"


class Sesion:
    """Lo que comparten el hilo de red y la ventana.
    fase: 'conectando' | 'esperando' | 'jugando' | 'fin' | 'error'"""

    def __init__(self):
        self.estado = None
        self.eventos = []
        self.fase = "esperando"
        self.mensaje = ""
        self.campo = ""  # si hubo error al unirse: 'ip', 'codigo' o 'nick'
        self.bloqueo = threading.Lock()

    def _guardar(self, estado):
        with self.bloqueo:
            self.estado = estado
            self.eventos.extend(estado.get("eventos", []))

    def tomar_eventos(self):
        """Eventos (moneda, trampa, puerta...) llegados desde la última vez."""
        with self.bloqueo:
            eventos, self.eventos = self.eventos, []
        return eventos


# ------------------------- JUGADOR 1 (servidor)
class SesionHost(Sesion):
    def __init__(self, nick):
        super().__init__()
        self.servidor = Servidor(nick)
        self.codigo = ""
        self.ip = ip_local()
        self.nick_j2 = ""

    def iniciar(self):
        try:
            self.codigo = self.servidor.abrir()
        except OSError:
            self.mensaje = (
                "No se pudo abrir el puerto "
                + str(self.servidor.port)
                + ". ¿Ya hay otro servidor abierto?"
            )
            self.fase = "error"
            return
        threading.Thread(target=self._correr, daemon=True).start()

    def _correr(self):
        if not self.servidor.esperar_jugador_2():
            return
        self.nick_j2 = self.servidor.nick_j2
        self.fase = "jugando"
        resultado = self.servidor.jugar(
            al_actualizar=lambda estado: self._guardar(copy.deepcopy(estado))
        )
        if resultado is None and not self.servidor.detener.is_set():
            self.mensaje = "El Jugador 2 se desconectó."
            self.fase = "error"
        else:
            self.fase = "fin"

    def poner_acciones(self, acciones):
        """Teclas del Jugador 1. Si dejan de llegar, el servidor las suelta solo."""
        if acciones:
            self.servidor.poner_acciones_j1(acciones, SEGUNDOS_PASO)

    def cerrar(self):
        servidor = self.servidor
        servidor.detener.set()
        if servidor.conexion is not None:
            try:  # despierta al hilo que lee, para que cerrar no se quede esperando
                servidor.conexion.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        servidor.cerrar()


# ------------------------- JUGADOR 2 (cliente)
class SesionCliente(Sesion):
    def __init__(self, ip, codigo, nick):
        super().__init__()
        self.ip, self.codigo, self.nick = ip, codigo, nick
        self.nick_j1 = ""
        self.fase = "conectando"
        self.conexion = None
        self.archivo = None
        self.cancelado = False
        self._ultimas = []
        self._desde = 0.0

    def iniciar(self):
        threading.Thread(target=self._correr, daemon=True).start()

    def _fallar(self, campo, mensaje):
        if self.cancelado:
            return
        self.campo, self.mensaje = campo, mensaje
        self.fase = "error"

    def _correr(self):
        try:
            self.conexion = socket.create_connection((self.ip, client.PORT), timeout=5)
        except OSError:
            self._fallar(
                "ip",
                "No se pudo conectar a " + self.ip + ". Revisa la IP y que el servidor esté abierto.",
            )
            return
        self.conexion.settimeout(None)
        self.conexion.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.archivo = self.conexion.makefile("r", encoding="utf-8", newline="\n")

        mensaje = {"tipo": "unirse", "codigo": self.codigo, "nick": self.nick}
        if not client.enviar(self.conexion, mensaje):
            self._fallar("ip", "Se perdió la conexión con el servidor.")
            return
        while True:  # esperar ok o error (lo demás se ignora)
            respuesta = client.recibir(self.archivo)
            if respuesta is None:
                self._fallar("ip", "El servidor cerró la conexión.")
                return
            tipo = respuesta.get("tipo")
            if tipo == "ok":
                self.nick_j1 = str(respuesta.get("nick_j1", "Jugador 1"))
                break
            if tipo == "error":
                campo = "nick" if respuesta.get("campo") == "nick" else "codigo"
                self._fallar(campo, respuesta.get("mensaje", "Error al unirse."))
                return
        self.fase = "esperando"
        self._recibir_partida()

    def _recibir_partida(self):
        while True:
            mensaje = client.recibir(self.archivo)
            if mensaje is None:
                if not self.cancelado:
                    self._fallar("", "Se perdió la conexión con el servidor.")
                return
            tipo = mensaje.get("tipo")
            if tipo not in ("inicio", "estado", "fin") or "estado" not in mensaje:
                continue
            self._guardar(mensaje["estado"])
            if tipo == "inicio":
                self.fase = "jugando"
            elif tipo == "fin":
                self.fase = "fin"
                return

    def poner_acciones(self, acciones):
        """Manda las teclas al servidor solo cuando cambian (el servidor recuerda la última)."""
        if self.conexion is None or acciones == self._ultimas:
            return
        ahora = time.monotonic()
        if not acciones and ahora - self._desde < SEGUNDOS_PASO:
            return  # un toque corto dura al menos un tick
        if client.enviar(self.conexion, {"tipo": "acciones", "acciones": acciones}):
            self._ultimas, self._desde = list(acciones), ahora

    def cerrar(self):
        self.cancelado = True
        if self.conexion is not None:
            client.enviar(self.conexion, {"tipo": "salir"})
            try:
                self.conexion.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        for recurso in (self.archivo, self.conexion):
            if recurso is not None:
                try:
                    recurso.close()
                except OSError:
                    pass

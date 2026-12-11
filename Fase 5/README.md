# The Last Platform · Fase 5

Juego de plataformas en tiempo real con modo solitario, cooperativo en el mismo teclado y cooperativo en red LAN con arquitectura cliente-servidor (Jugador 1 = servidor, Jugador 2 = cliente). En esta fase el juego tiene ventana gráfica con pygame, 3 niveles y un jefe final.

**Proyecto integrador · Lógica de Programación · UIDE**  
**Equipo:** ROR · **Paralelo:** B

> Esta carpeta guarda los códigos de la Fase 5. Los archivos de la raíz del repositorio quedan como estaban en la Fase 4.

## Integrantes

| Integrante | Aporte |
|---|---|
| Adrián Reyes | Menú y nicknames (`juego.py`), Lógica del juego (`game_logic.py`) |
| Samantha Mendez | Lógica del juego (`game_logic.py`), Repositorio, Actualizaciones |
| Felipe Robayo | Repositorio, documentación, Lógica del juego (`game_logic.py`) |

## Novedades de la Fase 5

- **Ventana gráfica** (`juego_grafico.py`) con pygame: mapa, sprites, HUD con vidas, monedas y tiempo, y barra de vida del jefe.
- **3 niveles seguidos:** 1 Tutorial, 2 Las palancas, 3 Jefe final. Al completar un nivel se pasa solo al siguiente y cada jugador recupera 1 vida (máximo 3).
- **Palancas (`L`) y rejas (`R`):** las rejas se abren cuando se activan todas las palancas del nivel.
- **Jefe final:** patrulla el nivel 3, quita una vida al tocarlo y se mueve más rápido con la mitad de vida o menos. Se le ataca con la acción «atacar».
- **Juego en red LAN real:** `server.py` crea la sala con un código de 4 caracteres y `client.py` se une con el código y un nickname; ambas pantallas muestran el mismo estado.
- **Juego libre (sin turnos):** los dos jugadores actúan a la vez; la lógica avanza a ritmo fijo (8 pasos por segundo) con `procesar_tick()`.

## Características

- Menú: 1 Solitario, 2 Cooperativo en el mismo teclado, 3 Crear sala en red, 4 Unirse a una sala, 5 Salir.
- Nicknames de 1 a 12 caracteres; en cooperativo deben ser distintos.
- Código de sala de 4 caracteres (sin `0`, `O`, `1` ni `I` para no confundirse); 3 intentos para escribirlo bien.
- Marcador de vidas, monedas, tiempo y nivel en ambas pantallas.
- Acciones: avanzar, retroceder, saltar, subir o bajar escaleras, abrir puertas y palancas, atacar y esperar.
- 300 segundos por nivel; el equipo gana o pierde junto.
- Opción para volver al menú o iniciar otra partida.

## Requisitos

- Python 3.10 o superior.
- pygame (solo para la ventana gráfica): `pip install pygame`
- La carpeta `assets` (imágenes), que ya viene incluida junto a `juego_grafico.py`.
- Para jugar en red: las dos computadoras en la misma red local y el puerto **5000** permitido en el firewall.

## Instalación y ejecución

```bash
git clone https://github.com/feliperobayo79-jpg/ProyectoJuego.git
cd "ProyectoJuego/Fase 5"
pip install pygame
```

Ventana gráfica (todos los modos):

```bash
python juego_grafico.py
```

Versión en consola para la red (sin pygame):

```bash
python server.py    # Jugador 1: crea la sala y muestra el código
```

```bash
python client.py    # Jugador 2: escribe la IP del servidor, el código y su nickname
```

En algunos equipos con Windows, puede ser necesario usar `py` en lugar de `python`.

## Controles

Ventana gráfica:

| Acción | Jugador 1 | Jugador 2 |
|---|---|---|
| Avanzar / retroceder | `→` / `←` | `D` / `A` |
| Saltar (o subir escalera) | `↑` | `W` |
| Bajar escalera | `↓` | `S` |
| Abrir puerta o palanca | `M` | `E` |
| Atacar | `N` | `X` |
| Esperar | no pulsar nada | no pulsar nada |
| Volver al menú | `ESC` | `ESC` |

En solitario y en red valen los dos juegos de teclas.

Cliente en consola (`client.py`): se escriben pasos separados por espacio y se pulsa Enter (ejemplo: `d d dw d`).

| Tecla | Acción |
|---|---|
| `d` | Avanzar |
| `a` | Retroceder |
| `w` | Saltar |
| `e` | Subir escalera |
| `s` | Bajar escalera |
| `p` | Abrir puerta o palanca |
| `x` | Atacar |
| `z` | Esperar |

El mapa usa `#` para bloques, `H` para escaleras, `D` para puertas, `^` para trampas, `C` para monedas, `L` para palancas (`l` activada), `R` para rejas, `B` para el jefe y `G` para la meta.

## Fase 5: Trazabilidad de funciones

Tabla que une cada función del código con el diagrama que la explica:
**DF1_partida**, **DF2_validacion** y **DF3_fin**.

| Función | Archivo | Recibe | Devuelve | Diagrama |
|---|---|---|---|---|
| `validar_modo(texto)` | game_logic.py | `'1'` o `'2'` del menú | `(bool, modo o mensaje de error)` | DF1 |
| `crear_estado(modo, nick_j1, nick_j2, nivel)` | game_logic.py | modo, nicks, nivel | dict `estado` | DF1 |
| `iniciar_nivel(estado, nivel)` | game_logic.py | estado, nº de nivel | estado (jugadores en su inicio, cronómetro a 300 s) | DF1 |
| `avanzar_nivel(estado)` | game_logic.py | estado | nada (pasa al siguiente nivel y da 1 vida) | DF1 |
| `procesar_tick(estado, acciones)` | game_logic.py | estado, acciones de J1 y J2 | estado actualizado | DF1 |
| `aplicar_accion(estado, jugador, texto)` | game_logic.py | estado, nº de jugador, acción | estado (mueve, salta, abre, ataca) | DF1 |
| `aplicar_fisica(estado, jugador)` | game_logic.py | estado, nº de jugador | nada (modifica el estado: salto y gravedad) | DF1 |
| `mover_jefe(estado)` | game_logic.py | estado | nada (el jefe patrulla el nivel 3) | DF1 |
| `Servidor.abrir()` | server.py | nada | código de sala (str) | DF1 |
| `Servidor.jugar(obtener_acciones_j1, al_actualizar)` | server.py | dos funciones opcionales | resultado (`'victoria'`, `'derrota_vidas'`, `'derrota_tiempo'`) o `None` | DF1 |
| `recibir_partida(archivo, partida)` | client.py | archivo del socket, `Partida` | nada (muestra los estados hasta el fin) | DF1 |
| `teclado(conexion, partida)` | client.py | socket, `Partida` | nada (envía las acciones del J2) | DF1 |
| `SesionHost.iniciar()` | red_grafica.py | nada | nada (abre la sala y espera al J2 en un hilo) | DF1 |
| `SesionCliente.poner_acciones(acciones)` | red_grafica.py | teclas del J2 | nada (las envía al servidor solo si cambian) | DF1 |
| `acciones_de_jugador(estado, jugador, activas)` | juego_grafico.py | estado, nº de jugador, teclas pulsadas | lista de acciones | DF1 |
| `generar_codigo()` | server.py | nada | código de sala de 4 caracteres | DF2 |
| `validar_codigo(recibido, esperado)` | server.py | código escrito, código real | `(bool, mensaje)` | DF2 |
| `validar_nick(nick, nick_otro)` | server.py | nick, nick del otro jugador | `(bool, mensaje)` | DF2 |
| `Servidor.esperar_jugador_2()` | server.py | nada | `True` si el J2 quedó registrado, si no `False` | DF2 |
| `unirse(conexion, archivo)` | client.py | socket, archivo | `bool` (`True` si entró a la sala) | DF2 |
| `ip_local()` | red_grafica.py | nada | IP de la computadora en la red local (str) | DF2 |
| `leer_pasos(linea)` | client.py | texto escrito (ej. `d d dw`) | `(lista de pasos, mensaje de error)` | DF2 |
| `validar_formato(texto)` | game_logic.py | acción escrita | `(bool, mensaje)` | DF2 |
| `validar_accion(estado, jugador, texto)` | game_logic.py | estado, nº de jugador, acción | `(bool, mensaje)` | DF2 |
| `es_libre(estado, col, fila)` | game_logic.py | estado, columna, fila | `bool` (si la casilla se puede ocupar) | DF2 |
| `hay_apoyo(estado, col, fila)` | game_logic.py | estado, columna, fila | `bool` (si hay algo debajo para pisar) | DF2 |
| `jefe_en_alcance(estado, jugador)` | game_logic.py | estado, nº de jugador | `bool` (si el ataque llega al jefe) | DF2 |
| `perder_vida(estado, jugador, motivo)` | game_logic.py | estado, nº de jugador, motivo | nada (resta una vida y vuelve al inicio) | DF3 |
| `golpear_jefe(estado, jugador)` | game_logic.py | estado, nº de jugador | nada (resta vida al jefe; furia y derrota) | DF3 |
| `nivel_completado(estado)` | game_logic.py | estado | `bool` (todos en la meta y jefe derrotado) | DF3 |
| `decidir_resultado(estado)` | game_logic.py | estado | `'victoria'`, `'derrota_vidas'`, `'derrota_tiempo'` o `'continua'` | DF3 |
| `describir_resultado(resultado, estado)` | game_logic.py | resultado, estado | texto del resultado (str) | DF3 |
| `Servidor.cerrar()` | server.py | nada | nada | DF3 |

## Archivos principales

- `juego_grafico.py`: ventana con pygame (front): menú, nicknames, dibujo del mapa, HUD y lectura del teclado; para jugar en red usa el módulo `red_grafica.py`.
- `game_logic.py`: estado del juego, niveles, validación de acciones, jefe final y procesamiento de cada tick (sin `input()`, `print()` ni pygame).
- `server.py`: servidor (Jugador 1): crea la sala, valida código y nickname, corre la partida y envía el estado al cliente.
- `client.py`: cliente (Jugador 2): se une a la sala, envía sus acciones y muestra el estado.
- `red_grafica.py`: une la ventana de pygame con `server.py` y `client.py`; la red corre en hilos para que la ventana no se congele.
- `assets/`: imágenes del juego (bloques, monedas, trampas, meta, personaje y fondos).
- `juego.py`: versión en consola (menú, partida paso a paso, 3 niveles y jefe); `client.py` reutiliza sus funciones de pantalla.

## Historial de cambios

El historial de cambios del proyecto se consulta en la pestaña **Commits** del repositorio. El commit de esta fase es **“Actualizacion Fase 5”**.

## Video explicativo

[Ver video (máx. 5 min)](PEGAR-ENLACE-AQUI)

## Licencia

Este proyecto se distribuye bajo la licencia MIT. Consulta el archivo LICENSE de la rama `main`.

## Créditos

- Código de terceros: ninguno.
- Librerías: biblioteca estándar de Python (socket, threading, json, secrets, time, os, math, random, queue, colorsys) y pygame.
- Recursos visuales: bloques, monedas, trampas, meta y personaje del paquete *Sokoban* de Kenney (www.kenney.nl), licencia CC0 (ver `assets/Kenney_License.txt`).
- Diagramas: elaborados por el equipo en RAPTOR.
- Herramientas de IA: ChatGPT y Claude apoyaron la organización, comprensión de conceptos y documentación. El equipo revisó y adaptó el contenido al proyecto.

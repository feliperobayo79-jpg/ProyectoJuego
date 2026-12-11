# The Last Platform

Juego de plataformas por turnos para la terminal, con modo solitario y cooperativo local para dos jugadores en una misma computadora.

**Proyecto integrador · Lógica de Programación · UIDE**  
**Equipo:** ROR · **Paralelo:** B

## Integrantes

| Integrante | Aporte |
|---|---|
| Adrián Reyes | Menú y nicknames (`juego.py`), Lógica del juego (`game_logic.py`)  |
| Samantha Mendez | Lógica del juego (`game_logic.py`),  Repositorio, Actualizaciones |
| Felipe Robayo | Repositorio, documentación, Lógica del juego (`game_logic.py`) |

## Características

- Menú para elegir modo solitario, cooperativo o salir.
- Nicknames de 1 a 12 caracteres; en cooperativo deben ser distintos.
- Partida por turnos en la terminal.
- Marcador de vidas, monedas y tiempo.
- Acciones: avanzar, retroceder, saltar, subir o bajar escaleras, abrir puertas y esperar.
- En cooperativo, ambos jugadores comparten el nivel y deben llegar a la meta.
- Opción para volver al menú o iniciar otra partida.

## Requisitos

- Python 3.10 o superior.
- No requiere instalar paquetes externos.

## Instalación y ejecución

Clona el repositorio y entra en su carpeta:

```bash
git clone https://github.com/feliperobayo79-jpg/ProyectoJuego.git
cd ProyectoJuego
```

Ejecuta el juego:

```bash
python juego.py
```

En algunos equipos con Windows, puede ser necesario usar `py juego.py`.

## Controles

| Tecla | Acción |
|---|---|
| `d` | Avanzar |
| `a` | Retroceder |
| `w` | Saltar |
| `e` | Subir escalera |
| `s` | Bajar escalera |
| `p` | Abrir puerta |
| `x` | Esperar |

También se puede escribir el nombre completo de la acción. El mapa usa `#` para bloques, `H` para escaleras, `D` para puertas, `^` para trampas, `C` para monedas y `G` para la meta.

# Fase 2: Trazabilidad de funciones

Tabla que une cada función del código con el diagrama que la explica:
**DF1_partida**, **DF2_validacion** y **DF3_fin**.

| Función | Archivo | Recibe | Devuelve | Diagrama |
|---|---|---|---|---|
| `validar_modo(texto)` | game_logic.py | `'1'` o `'2'` del menú | `(bool, modo o mensaje de error)` | DF1 |
| `crear_estado(modo, nick_j1, nick_j2, nivel)` | game_logic.py | modo, nicks, nivel | dict `estado` | DF1 |
| `Servidor.jugar(obtener_acciones_j1, al_actualizar)` | server.py | dos funciones opcionales | resultado (`'victoria'`, `'derrota_vidas'`, `'derrota_tiempo'`) o `None` | DF1 |
| `procesar_tick(estado, acciones)` | game_logic.py | estado, acciones de J1 y J2 | estado actualizado | DF1 |
| `aplicar_accion(estado, jugador, texto)` | game_logic.py | estado, nº de jugador, acción | nada (modifica el estado) | DF1 |
| `aplicar_fisica(estado, jugador)` | game_logic.py | estado, nº de jugador | nada (modifica el estado: salto y gravedad) | DF1 |
| `recibir_partida(archivo, partida)` | client.py | archivo del socket, `Partida` | nada (muestra los estados hasta el fin) | DF1 |
| `teclado(conexion, partida)` | client.py | socket, `Partida` | nada (envía las acciones del J2) | DF1 |
| `validar_codigo(recibido, esperado)` | server.py | código escrito, código real | `(bool, mensaje)` | DF2 |
| `validar_nick(nick, nick_otro)` | server.py | nick, nick del otro jugador | `(bool, mensaje)` | DF2 |
| `Servidor.esperar_jugador_2()` | server.py | nada | `True` si el J2 quedó registrado, si no `False` | DF2 |
| `unirse(conexion, archivo)` | client.py | socket, archivo | `bool` (`True` si entró a la sala) | DF2 |
| `validar_accion(estado, jugador, texto)` | game_logic.py | estado, nº de jugador, acción | `(bool, mensaje)` | DF2 |
| `es_libre(estado, col, fila)` | game_logic.py | estado, columna, fila | `bool` (si la casilla se puede ocupar) | DF2 |
| `hay_apoyo(estado, col, fila)` | game_logic.py | estado, columna, fila | `bool` (si hay algo debajo para pisar) | DF2 |
| `perder_vida(estado, jugador, motivo)` | game_logic.py | estado, nº de jugador, motivo | nada (resta una vida y vuelve al inicio) | DF3 |
| `decidir_resultado(estado)` | game_logic.py | estado | `'victoria'`, `'derrota_vidas'`, `'derrota_tiempo'` o `'continua'` | DF3 |
| `describir_resultado(resultado, estado)` | game_logic.py | resultado, estado | texto del resultado (str) | DF3 |
| `preguntar_reinicio()` | juego.py | `1` o `2` por consola | `'1'` (jugar de nuevo) o `'2'` (menú) | DF3 |
| `Servidor.cerrar()` | server.py | nada | nada | DF3 |

# Fase 5

Los códigos actualizados de la Fase 5 (ventana gráfica con pygame, 3 niveles, palancas, jefe final y juego en red LAN con `server.py` y `client.py`) están en la carpeta [`Fase 5/`](Fase%205/). Su README explica cómo ejecutarlos, los controles y la tabla de trazabilidad de funciones.

## Archivos principales

- `juego.py`: menú, entrada de nicknames, controles y presentación del mapa y marcador.
- `game_logic.py`: estado del juego, validación de acciones y procesamiento de turnos.
- `server.py` y `client.py`: componentes de red, si están incluidos en la versión actual del repositorio.
- `diseno/`: diagramas del proyecto, si están incluidos.

> La versión descrita en este README se juega localmente en la terminal. No se debe presentar como juego en red LAN hasta que el cliente y el servidor estén implementados y probados.

## Historial de cambios

El historial de cambios del proyecto se consulta en la pestaña **Commits** del repositorio. El commit de actualización mencionado por el equipo es **“Actualizacion Fase 4”**.

## Video explicativo

[Ver video (máx. 5 min)](https://drive.google.com/file/d/1BuPpQtFVeo8yTj6GvpO8FhGxJsraAjVa/view?usp=sharing)
Reemplaza el enlace anterior por la URL del video cuando esté publicado.

## Licencia

Este proyecto se distribuye bajo la licencia MIT. Consulta el archivo [LICENSE](LICENSE).

## Créditos

- Código de terceros: ninguno.
- Librerías: biblioteca estándar de Python, pygame, os, math y ramdom
- Diagramas: elaborados por el equipo en RAPTOR.
- Herramientas de IA: ChatGPT y Claude apoyaron la organización, comprensión de conceptos y documentación. El equipo revisó y adaptó el contenido al proyecto.

- Diagramas: elaborados por el equipo en RAPTOR.
- Herramientas de IA: ChatGPT y Claude apoyaron la organización, comprensión de conceptos y documentación. El equipo revisó y adaptó el contenido al proyecto.

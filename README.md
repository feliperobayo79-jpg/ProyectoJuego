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

## Archivos principales

- `juego.py`: menú, entrada de nicknames, controles y presentación del mapa y marcador.
- `game_logic.py`: estado del juego, validación de acciones y procesamiento de turnos.
- `server.py` y `client.py`: componentes de red, si están incluidos en la versión actual del repositorio.
- `diseno/`: diagramas del proyecto, si están incluidos.

> La versión descrita en este README se juega localmente en la terminal. No se debe presentar como juego en red LAN hasta que el cliente y el servidor estén implementados y probados.

## Historial de cambios

El historial de cambios del proyecto se consulta en la pestaña **Commits** del repositorio. El commit de actualización mencionado por el equipo es **“Actualizacion Fase 4”**.

## Video explicativo

[Ver video explicativo](https://drive.google.com/file/d/1WOQP0rOALb9Jrgjky9W7Lhd1xEhLBw_3/view?usp=sharing)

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

# Arc

App personal de entrenos: <https://jmvega-code.github.io/arc/>

- `sitio/`: la web. No se edita a mano: `index.html` se genera desde su propio código y `datos.js` lo actualiza `scripts/actualizar_arc.py`.
- `scripts/assemble_site.py`: prepara lo que se publica. Solo salen los archivos y campos previstos.
- La pestaña Tiro lee los datos de [AceXR](https://jmvega-code.github.io/ACEXR/).

Pruebas: `python3 -m unittest discover -s tests`.

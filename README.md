# Arc

App personal de entrenos y tiro: <https://jmvega-code.github.io/arc/>

- `sitio/`: la web. No se edita a mano: `index.html` se genera desde su propio código, `datos.js` lo actualiza `scripts/actualizar_arc.py` y `tiro.json` sale de `tiro/`.
- `tiro/`: los datos de la pestaña Tiro. Resultados (`daily-results.jsonl`), lo anterior a ellos (`history-baseline.json`) y, por stage, ficha, tipo, plano y consejos (`stage-*.json`). Las fotos están en `sitio/tiro/`.
- `scripts/apuntar_tiro.py CSV --publicar`: apunta los resultados nuevos del portal de AceXR y los sube. Con `--fichas` añade stages nuevos.
- `scripts/construir_tiro.py`: rehace `sitio/tiro.json`. Hay que ejecutarlo si se edita algo de `tiro/` a mano.
- `scripts/assemble_site.py`: prepara lo que se publica. Solo salen los archivos y campos previstos.

Pruebas: `python3 -B -m unittest discover -s tests`.

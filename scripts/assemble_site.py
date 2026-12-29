"""Prepara _site para Pages. Solo copia los archivos y los campos previstos."""

import hashlib
import json
from pathlib import Path
import re
import shutil

ROOT = Path(__file__).resolve().parents[1]
ARC = {"index.html", "datos.js", "manifest.webmanifest", "icono-180.png", "icono-512.png"}


def arc_files(root):
    """Lista de archivos públicos.

    Solo salen los campos previstos: ni pulso, ni notas, ni motivos de los descansos.
    """
    from actualizar_arc import CAMPOS, leer

    datos = leer(root / "sitio/datos.js")
    if set(datos) != set(CAMPOS):
        raise ValueError("sitio/datos.js no tiene los apartados previstos.")
    for name, fields in CAMPOS.items():
        if any(set(row) - fields for row in datos[name]):
            raise ValueError(f"sitio/datos.js lleva campos no previstos en {name}.")
    html = (root / "sitio/index.html").read_text(encoding="utf-8")
    belt = re.search(r'^const beltPhotoWeights = new Set\((\[[0-9, ]+\])\);$', html, re.M)
    if "beltPhotoWeights" in html and not belt:
        raise ValueError("No se pudo leer el registro de fotos de lastre de Arc.")
    weights = json.loads(belt[1]) if belt else []
    if len(set(weights)) != len(weights) or any(not 0 < lb <= 150 or lb % 5 for lb in weights):
        raise ValueError("Pesos de lastre no válidos.")
    # La ficha Peso usa la misma foto recortada.
    kinds = ["lastre"] + (["recorte"] if "./recorte-" in html else [])
    free = {"free.webp"} if "./free.webp" in html else set()
    return ARC | free | widget_files(root) | tiro_files(root) | {f"{kind}-{lb:03d}.webp" for lb in weights for kind in kinds}


TIRO = {"updated_at", "latest_date", "days", "stages", "stage_maps", "stage_tips", "stage_types_loaded", "photos"}
TIRO_NO = {"status", "status_days", "session", "rpe", "pain", "weekly", "sources", "source_url", "image_ref", "image_url", "local_file", "scored_at", "recorded_by"}


def check_public(value):
    """Rechaza campos privados o de origen en cualquier nivel."""
    if isinstance(value, dict):
        if TIRO_NO.intersection(k.lower() for k in value):
            raise ValueError("sitio/tiro.json lleva campos privados o de origen.")
        for child in value.values():
            check_public(child)
    elif isinstance(value, list):
        for child in value:
            check_public(child)
    elif isinstance(value, str) and re.search(r"(?:file://|\b[A-Za-z]:[\\/]|^/|^\\\\|/workspace/)", value):
        raise ValueError("sitio/tiro.json lleva una ruta interna.")


def tiro_files(root):
    """Lo que lee la pestaña Tiro: los resultados y la foto de cada stage."""
    datos = json.loads((root / "sitio/tiro.json").read_text(encoding="utf-8"))
    if set(datos) != TIRO:
        raise ValueError("sitio/tiro.json no tiene los apartados previstos.")
    check_public(datos)
    # Los nombres respetan mayúsculas incluso al validar en un Mac.
    folder = root / "sitio/tiro"
    fotos = {f.name for f in folder.iterdir()} if folder.is_dir() else set()
    for name in datos["photos"].values():
        if not isinstance(name, str) or not re.fullmatch(r"[\w-][\w. -]*\.(?:jpe?g|png|webp)", name, re.I) or name not in fotos:
            raise ValueError(f"No se encuentra la foto de tiro {name!r}.")
    return {"tiro.json"} | {"tiro/" + name for name in datos["photos"].values()}


DIA = {"fecha", "titulo", "descanso", "ejercicios", "carrera", "minutos"}
EJERCICIO = {"nombre", "series", "reps", "lb", "auto"}


def widget_files(root):
    """Lo que lee el widget «Today»: el plan de cada día (sin motivos de los descansos) y la foto de Echo."""
    out = set()
    if (root / "sitio/dias.json").exists():
        dias = json.loads((root / "sitio/dias.json").read_text(encoding="utf-8"))
        if set(dias) != {"creado", "dias"}:
            raise ValueError("sitio/dias.json no tiene los apartados previstos.")
        for d in dias["dias"]:
            if not set(d) <= DIA or any(not set(e) <= EJERCICIO for e in d.get("ejercicios", [])):
                raise ValueError("sitio/dias.json lleva campos no previstos.")
            if "descanso" in d and (d["titulo"] != "Descanso" or d["descanso"] not in ("Sin entreno", "Descanso total")):
                raise ValueError("sitio/dias.json no debe llevar el motivo de un descanso.")
        out.add("dias.json")
    if (root / "sitio/echo.jpg").exists():
        out.add("echo.jpg")
    return out


def versioned_arc(root):
    html = (root / "sitio/index.html").read_bytes().decode("utf-8")
    ref = 'src="./datos.js"'
    if html.count(ref) != 1:
        raise ValueError("sitio/index.html debe enlazar datos.js una sola vez.")
    digest = hashlib.sha256((root / "sitio/datos.js").read_bytes()).hexdigest()[:12]
    return html.replace(ref, f'src="./datos.js?v={digest}"').encode("utf-8")


def assemble(root=ROOT):
    source, target = root / "sitio", root / "_site"
    if source.is_symlink() or target.is_symlink() or (source / "tiro").is_symlink():
        raise ValueError("No se publican enlaces simbólicos.")
    files = arc_files(root)
    # Una ejecución local previa nunca debe añadir ficheros extra al artefacto.
    for path in target.rglob("*"):
        rel = path.relative_to(target).as_posix()
        if path.is_symlink() or rel not in ({"tiro"} if path.is_dir() else files):
            raise ValueError("Hay archivos ajenos al sitio. Utiliza un directorio _site limpio.")
    for name in sorted(files):
        src = source / name
        if src.is_symlink() or not src.is_file() or not src.stat().st_size:
            raise ValueError(f"Recurso inválido o vacío: {name}")
    (target / "tiro").mkdir(parents=True, exist_ok=True)
    for name in sorted(files):
        if name == "index.html":
            (target / name).write_bytes(versioned_arc(root))
        else:
            shutil.copyfile(source / name, target / name)
    return len(files)


if __name__ == "__main__":
    print(f"_site listo con {assemble()} archivos públicos.")

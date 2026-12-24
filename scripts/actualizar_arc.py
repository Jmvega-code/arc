#!/usr/bin/env python3
"""Pone en sitio/datos.js los entrenos nuevos, ajusta los pesos de sitio/dias.json y los publica.

  python3 scripts/actualizar_arc.py EXPORTADOR            publica en main si hay cambios
  python3 scripts/actualizar_arc.py EXPORTADOR --local    solo escribe sitio/datos.js aquí

EXPORTADOR comprueba los datos y escribe la copia limpia en la carpeta que recibe.
Solo salen los campos de CAMPOS. Si algo no cuadra, no publica nada.
"""
import datetime, json, pathlib, subprocess, sys, tempfile

RAIZ = pathlib.Path(__file__).resolve().parents[1]
INICIO = "Object.assign(globalThis.ARC_DATA, "
CAMPOS = {
    "sesiones": {"fecha", "ejercicios", "rpe", "dolor", "bici_min", "plan_mezclado"},
    "carreras": {"fecha", "km", "tiempo", "ritmo_min_km"},
    "peso": {"fecha", "lb", "kg", "exacta"},
    "vo2max": {"fecha", "vo2max"},
}


def orden(*a):
    r = subprocess.run(a, capture_output=True, text=True)
    if r.returncode:
        sys.exit("NO SE PUBLICA: " + (r.stdout + r.stderr).strip()[:1500])
    return r.stdout


def leer(archivo):
    texto = archivo.read_text(encoding="utf-8").strip()
    return json.loads(texto[len(INICIO):-2])


def ultimo(sesiones, nombre, fecha):
    """La serie de trabajo más alta de la última vez, en los 60 días anteriores. Igual que en build.cjs."""
    desde = (datetime.date.fromisoformat(fecha) - datetime.timedelta(days=60)).isoformat()
    for s in reversed(sesiones):
        if not desde <= s["fecha"] < fecha:
            continue
        ex = next((e for e in s["ejercicios"] if e["nombre"] == nombre), None)
        lbs = [x["lb"] for x in ex["series"] if not x.get("calentamiento") and isinstance(x.get("lb"), (int, float))] if ex else []
        if lbs:
            return max(lbs)
    return None


def ajustar_dias(archivo, sesiones):
    """Pone al día los pesos que el plan deja sin fijar (auto). Los fijados no se tocan."""
    if not archivo.exists():
        return False
    antes = archivo.read_text(encoding="utf-8")
    dias = json.loads(antes)
    for d in dias["dias"]:
        for e in d.get("ejercicios", []):
            if e.get("auto"):
                e["lb"] = ultimo(sesiones, e["nombre"], d["fecha"])
    ahora = json.dumps(dias, ensure_ascii=False, separators=(",", ":")) + "\n"
    if ahora == antes:
        return False
    archivo.write_text(ahora, encoding="utf-8")
    return True


def escribir(exportador, raiz):
    with tempfile.TemporaryDirectory() as t:
        copia = pathlib.Path(t, "copia")
        orden(sys.executable, "-B", exportador, str(copia))
        datos = {}
        for k, campos in CAMPOS.items():
            f = copia / f"{k}.json"
            filas = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
            datos[k] = [{c: v for c, v in fila.items() if c in campos} for fila in filas]
    destino = raiz / "sitio" / "datos.js"
    cambia = ajustar_dias(raiz / "sitio" / "dias.json", datos["sesiones"])
    if destino.exists():
        antes = leer(destino)
        if antes == datos:
            return cambia
        for k in CAMPOS:
            if len(datos[k]) < len(antes[k]):
                sys.exit(f"NO SE PUBLICA: {k} tendría menos entradas que antes. Que lo revise Juan.")
    destino.write_text(INICIO + json.dumps(datos, ensure_ascii=False, separators=(",", ":")) + ");\n", encoding="utf-8")
    return True


def main():
    exportador = sys.argv[1]
    if "--local" in sys.argv:
        print("Datos escritos." if escribir(exportador, RAIZ) else "Sin cambios."); return
    git = ("git", "-C", str(RAIZ))
    orden(*git, "fetch", "-q", "origin", "main")
    with tempfile.TemporaryDirectory() as t:
        arbol = pathlib.Path(t, "arbol")
        orden(*git, "worktree", "add", "-q", "--detach", str(arbol), "origin/main")
        try:
            if not escribir(exportador, arbol):
                print("Arc pública ya está al día."); return
            en = ("git", "-C", str(arbol))
            orden(*en, "add", "sitio/datos.js", "sitio/dias.json")
            orden(*en, "commit", "-q", "-m", "Actualiza los entrenos de Arc\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")
            orden(*en, "push", "-q", "origin", "HEAD:refs/heads/main")
            print("Entrenos publicados en Arc.")
        finally:
            subprocess.run([*git, "worktree", "remove", "--force", str(arbol)], capture_output=True)


if __name__ == "__main__":
    main()

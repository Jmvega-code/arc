#!/usr/bin/env python3
"""Apunta en Arc los resultados del portal de AceXR.

  python3 -B scripts/apuntar_tiro.py resultados.csv --probar      enseña lo que haría, sin escribir
  python3 -B scripts/apuntar_tiro.py resultados.csv --publicar    lo apunta y lo sube a la web de Arc
  python3 -B scripts/apuntar_tiro.py resultados.csv               solo escribe aquí

El CSV lleva la cabecera del portal (Stage, Series, Ace Score, Hit Factor, Time (s),
Points, Shots, Scored At). Sirve el CSV descargado o las filas copiadas de la tabla
de portal.acexr.com/profile/scores (con dos decimales). Lo que ya está apuntado no se
repite. Numera los intentos del día por stage, marca los récords y rehace sitio/tiro.json.

--fichas fichas.json añade stages nuevos: {"Nombre exacto": {"tipo": "speed", "foto": "/ruta/foto.png", …ficha}}.
La foto se reduce y se guarda en sitio/tiro/. --publicar trabaja sobre lo último de main,
pasa las pruebas y no sube nada si algo falla.
"""
import csv
import datetime as dt
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "tiro", "daily-results.jsonl")
BASELINE = os.path.join(ROOT, "tiro", "history-baseline.json")
TYPES = os.path.join(ROOT, "tiro", "stage-types.json")
METADATA = os.path.join(ROOT, "tiro", "stage-metadata.json")
PT = ZoneInfo("America/Los_Angeles")
URL = "https://portal.acexr.com/profile/scores"


def orden(*a, **k):
    r = subprocess.run(a, capture_output=True, text=True, **k)
    if r.returncode:
        sys.exit("NO SE PUBLICA: " + (r.stdout + r.stderr).strip()[-1500:])
    return r.stdout


def publicar(args):
    """Repite la orden en una copia limpia de main, la prueba y la sube."""
    git = ("git", "-C", ROOT)
    orden(*git, "fetch", "-q", "origin", "main")
    with tempfile.TemporaryDirectory() as t:
        copia = os.path.join(t, "copia")
        orden(*git, "worktree", "add", "-q", "--detach", copia, "origin/main")
        try:
            print(orden(sys.executable, "-B", os.path.join(copia, "scripts", "apuntar_tiro.py"), *args).strip())
            en = ("git", "-C", copia)
            if not orden(*en, "status", "--porcelain"):
                return
            orden(sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", cwd=copia)
            orden(*en, "add", "tiro", "sitio/tiro.json", "sitio/tiro")
            orden(*en, "commit", "-q", "-m", "Actualiza los resultados de tiro\n\nCo-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>")
            orden(*en, "push", "-q", "origin", "HEAD:refs/heads/main")
            print("Tiro publicado en Arc.")
        finally:
            subprocess.run([*git, "worktree", "remove", "--force", copia], capture_output=True)


def poner_fichas(archivo):
    """Añade la ficha, el tipo y la foto de los stages nuevos."""
    nuevas = json.loads(Path(archivo).read_text(encoding="utf-8"))
    fichas = json.loads(Path(METADATA).read_text(encoding="utf-8"))
    tipos = json.loads(Path(TYPES).read_text(encoding="utf-8"))
    for nombre, ficha in nuevas.items():
        ficha = dict(ficha)
        tipos["stages"][nombre] = ficha.pop("tipo", "speed")
        foto = ficha.pop("foto", None)
        if foto:
            limpio = re.sub(r"[^\w-]+", "-", Path(foto).stem) + ".jpg"
            orden("sips", "-s", "format", "jpeg", "-s", "formatOptions", "72", "--resampleHeightWidthMax", "1280",
                  foto, "--out", os.path.join(ROOT, "sitio", "tiro", limpio))
            ficha["local_file"] = limpio
        fichas["stages"][nombre] = ficha
    fichas["count"] = len(fichas["stages"])
    fichas["extracted_at"] = dt.datetime.now(PT).date().isoformat()
    for ruta, datos in ((METADATA, fichas), (TYPES, tipos)):
        Path(ruta).write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("Fichas nuevas: " + ", ".join(nuevas))


def num(text):
    text = (text or "").strip().rstrip("s").replace(",", "")
    return float(text) if text not in ("", "—", "-") else None


def parse(row):
    when = dt.datetime.strptime(row["Scored At"].strip(), "%m/%d/%Y, %I:%M %p").replace(tzinfo=PT)
    # El nombre del stage se guarda tal cual: alguno lleva un espacio final que forma parte de la clave.
    stage = row.get("Stage") or ""
    series = (row.get("Series") or "").strip()
    stage = "" if stage.strip() in ("", "—", "-") else stage
    series = "" if series in ("—", "-") else series
    if not stage.strip() and not series:
        sys.exit("NO SE APUNTA: una fila sin stage ni serie: " + json.dumps(row, ensure_ascii=False))
    return {
        "date": when.date().isoformat(), "challenge": stage, "series": series, "platform": "acexr",
        "metric": "ace_score", "value": num(row["Ace Score"]), "unit": "pts",
        "hit_factor": num(row["Hit Factor"]), "time_s": num(row["Time (s)"]),
        "points": int(num(row["Points"]) or 0), "shots": int(num(row["Shots"]) or 0),
        "scored_at": when.isoformat(), "attempt": None, "attempts": None, "rank": None, "pb": False,
        "daily_challenge_identified": False, "notes": "", "source_url": URL, "recorded_by": "claude",
    }


def construir():
    print(orden(sys.executable, "-B", os.path.join(ROOT, "scripts", "construir_tiro.py")).strip())


def key(r):
    return (r["challenge"], r["series"], r["scored_at"], round(r["value"] or 0, 2), round(r["time_s"] or 0, 2))


def main():
    argv = sys.argv[1:]
    if "--publicar" in argv:
        # Rutas completas: la orden se repite en otra carpeta.
        return publicar([a if a.startswith("--") else os.path.abspath(a) for a in argv if a != "--publicar"])
    fichas = argv.pop(argv.index("--fichas") + 1) if "--fichas" in argv[:-1] else None
    args = [a for a in argv if not a.startswith("--")]
    probar = "--probar" in argv
    if len(args) != 1:
        sys.exit(__doc__)
    if fichas and not probar:
        poner_fichas(fichas)
    with open(RESULTS) as f:
        old = [json.loads(line) for line in f if line.strip()]
    with open(args[0], newline="") as f:
        reader = csv.DictReader(f)
        missing = {"Stage", "Series", "Ace Score", "Hit Factor", "Time (s)", "Points", "Shots", "Scored At"} - set(reader.fieldnames or [])
        if missing:
            sys.exit("NO SE APUNTA: faltan columnas " + ", ".join(sorted(missing)))
        incoming = [parse(r) for r in reader]
    # Lo anterior al registro diario ya está resumido en history-baseline.json.
    with open(BASELINE) as f:
        start = json.load(f).get("before", "0000")
    incoming = [r for r in incoming if r["date"] >= start]
    seen = {key(r) for r in old}
    new = []
    for r in incoming:
        if key(r) not in seen:
            seen.add(key(r))
            new.append(r)
    if not new:
        print("Nada nuevo: todo lo del portal ya estaba apuntado.")
        if fichas and not probar:
            construir()
        return
    new.sort(key=lambda r: r["scored_at"])
    rows = old + new
    # Intentos del día por stage (o serie), en orden de hora.
    groups = {}
    for r in rows:
        groups.setdefault((r["date"], r["challenge"], r["series"]), []).append(r)
    for g in groups.values():
        if any(r in new for r in g):
            g.sort(key=lambda r: r["scored_at"])
            for i, r in enumerate(g, 1):
                r["attempt"], r["attempts"] = i, len(g)
    # Récord: supera lo mejor anterior del stage, histórico incluido.
    with open(BASELINE) as f:
        base = json.load(f).get("stages", {})
    best = {}
    for r in sorted(old, key=lambda r: r["scored_at"]):
        if r["challenge"] and r["value"] is not None:
            best[r["challenge"]] = max(best.get(r["challenge"], 0), r["value"])
    for r in new:
        if r["challenge"] and r["value"] is not None:
            prev = max(best.get(r["challenge"], 0), (base.get(r["challenge"]) or {}).get("best_ace") or 0)
            r["pb"] = r["value"] > prev
            best[r["challenge"]] = max(prev, r["value"])
    with open(TYPES) as f:
        known = json.load(f).get("stages", {})
    unknown = sorted({r["challenge"] for r in new if r["challenge"] and r["challenge"] not in known and r["challenge"].strip() not in known})
    days = sorted({r["date"] for r in new})
    print(f"{len(new)} resultados nuevos de {', '.join(days)}; récords: {sum(r['pb'] for r in new)}.")
    for r in new:
        print(f"  {r['scored_at'][11:16]} {r['challenge'] or r['series']}: {r['value']}{' (récord)' if r['pb'] else ''}")
    if unknown:
        print("Stages sin tipo en stage-types.json (cuentan como speed): " + ", ".join(unknown))
    if probar:
        print("Prueba: no se ha escrito nada.")
        return
    with open(RESULTS, "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    construir()


if __name__ == "__main__":
    main()

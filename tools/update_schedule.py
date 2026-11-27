"""Actualiza SOLO el horario, los grupos, los destacados y los turnos de casteo de web/data.json
a partir de un WCIF nuevo, sin volver a descargar los perfiles de los competidores (tarda segundos).

Uso:  python -I tools/update_schedule.py tools/data/wcif.json web/data.json
"""
import importlib.util, json, os, sys

WCIF, DATA = sys.argv[1], sys.argv[2]
spec = importlib.util.spec_from_file_location("schedule", os.path.join(os.path.dirname(os.path.abspath(__file__)), "schedule.py"))
schedule = importlib.util.module_from_spec(spec); spec.loader.exec_module(schedule)

d = json.load(open(DATA, encoding="utf-8"))
w = json.load(open(WCIF, encoding="utf-8"))
d["schedule"], d["tz"] = schedule.build_schedule(w, d["persons"])
json.dump(d, open(DATA, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
n_comp = sum(len(g["comp"]) for a in d["schedule"] for g in a["groups"])
n_cast = sum(len(v) for a in d["schedule"] for v in a.get("casters", {}).values())
print(f"horario actualizado en {DATA}: {len(d['schedule'])} actividades, {n_comp} asignaciones de competidor, {n_cast} turnos de casteo")

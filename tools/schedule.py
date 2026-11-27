"""Horario, grupos, destacados y turnos de casteo a partir del WCIF público.

Lo usan export.py (exportación completa) y update_schedule.py (solo horario y grupos, sin descargar perfiles).
`persons` son las personas de web/data.json: cada una con `rid` (registrantId) e `id` (WCA ID o NEWn).
"""


def build_schedule(wcif, persons):
    rid2id = {p["rid"]: p["id"] for p in persons}
    accepted = [p for p in wcif["persons"] if (p.get("registration") or {}).get("status") == "accepted"]
    competing = [p for p in accepted if p["registration"].get("isCompeting", True)]

    group_members, caster_members = {}, {}
    for p in accepted:
        pid = rid2id.get(p["registrantId"])
        if not pid: continue
        for a in p.get("assignments", []):
            code = (a.get("assignmentCode") or "").lower()
            if code == "competitor" and p in competing:
                group_members.setdefault(a["activityId"], []).append(pid)
            elif code == "staff-caster":
                caster_members.setdefault(a["activityId"], []).append(pid)
    round_info = {r["id"]: r for e in wcif["events"] for r in e.get("rounds", [])}
    uid2id = {p["wcaUserId"]: rid2id[p["registrantId"]] for p in accepted if p.get("wcaUserId") and p["registrantId"] in rid2id}

    def ext_data(obj, ext_id):
        return next((x.get("data") for x in obj.get("extensions") or [] if x.get("id") == ext_id), None)

    def adv(r):
        c = (r or {}).get("advancementCondition") or {}
        return None if not c else {"type": c.get("type"), "level": c.get("level")}

    def gnum(code):
        return next((int(x[1:]) for x in code.split("-") if x.startswith("g") and x[1:].isdigit()), None)

    sched = []
    for venue in (wcif.get("schedule") or {}).get("venues", []):
        for room in venue.get("rooms", []):
            for a in room.get("activities", []):
                code = a["activityCode"]
                ev = code.split("-")[0]
                rnd_id = "-".join(code.split("-")[:2]) if not code.startswith("other") else None
                ri = round_info.get(rnd_id) or {}
                kids = a.get("childActivities", [])
                # natshelper stages (Araba / Bizkaia / Gipuzkoa...) run groups in parallel; the stage-less
                # "Pabellón N" children are empty containers for competitors when stages exist, so they are dropped
                # from `groups` (they carry the caster duty, kept in `kids` / `casters`).
                has_stages = any(ext_data(g, "org.cubingusa.natshelper.v1.Group") for g in kids)
                groups = []
                for g in kids:
                    stage = ext_data(g, "org.cubingusa.natshelper.v1.Group")
                    if has_stages and not stage and not group_members.get(g["id"]):
                        continue
                    label = g["name"][len(a["name"]):].strip() if g["name"].startswith(a["name"]) else g["name"]
                    stage_name = label.rsplit(" ", 1)[0] if label and label.rsplit(" ", 1)[-1].isdigit() and " " in label else None
                    feat = (ext_data(g, "groupifier.ActivityConfig") or {}).get("featuredCompetitorWcaUserIds") or []
                    groups.append(dict(id=g["id"], n=gnum(g["activityCode"]), stage=stage_name if stage else None, stageId=(stage or {}).get("stageId"),
                                       start=g["startTime"], end=g["endTime"], comp=group_members.get(g["id"], []),
                                       feat=[uid2id[u] for u in feat if u in uid2id]))
                kid_n = [[g["id"], gnum(g["activityCode"])] for g in kids]
                casters = {}
                for gid, n in kid_n:
                    for pid in caster_members.get(gid, []):
                        if pid not in casters.setdefault(str(n), []): casters[str(n)].append(pid)
                sched.append(dict(id=a["id"], code=code, ev=None if code.startswith("other") else ev, name=a["name"],
                                  room=room["name"], color=room.get("color"), start=a["startTime"], end=a["endTime"],
                                  round=int(code.split("-")[1][1:]) if rnd_id and code.split("-")[1].startswith("r") else None,
                                  format=ri.get("format"), adv=adv(ri), groups=groups, kids=kid_n, casters=casters))
    sched.sort(key=lambda x: (x["start"], x["room"]))
    tz = ((wcif.get("schedule") or {}).get("venues") or [{}])[0].get("timezone", "Europe/Madrid")
    return sched, tz

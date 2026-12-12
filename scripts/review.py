#!/usr/bin/env python3
"""Lokales Ablaufprotokoll für repo-security-review. Startet selbst keine Agenten."""

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys
import tempfile
import unicodedata
import uuid

REVIEWS = [f"R{i:02}" for i in range(1, 16)]
LEVELS = ("P0", "P1")
FORMAT = "repo-security-review/1"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def git(*args):
    return subprocess.check_output(["git", "-c", "core.fsmonitor=false", *args])


def directory(path, create=False):
    if create:
        path.mkdir(mode=0o700, exist_ok=True)
    check(not path.is_symlink() and path.is_dir(), f"Kein sicheres Verzeichnis: {path}")
    return path


def save(path, data):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     delete=False) as handle:
        temp = Path(handle.name)
        try:
            if isinstance(data, str):
                handle.write(data)
            else:
                json.dump(data, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        except Exception:
            temp.unlink(missing_ok=True)
            raise
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def inventory():
    head = subprocess.run(["git", "rev-parse", "--verify", "--quiet", "HEAD"],
                          stdout=subprocess.PIPE, check=False)
    check(head.returncode in (0, 1), "HEAD konnte nicht ermittelt werden.")
    revision = head.stdout.decode().strip() or "ohne Commit"
    paths = git("ls-files", "-z", "--cached", "--others", "--exclude-standard")
    files, signature = [], hashlib.sha256()
    for name in sorted(set(paths.split(b"\0"))):
        if not name or name.startswith(b".codex/security/"):
            continue
        path = Path(name.decode("utf-8"))
        try:
            info = path.lstat()
        except FileNotFoundError:
            continue
        files.append(str(path))
        signature.update(name + b"\0")
        signature.update(f"{info.st_mode}:{info.st_size}:{info.st_mtime_ns}\n".encode())
    return revision, signature.hexdigest(), files


def plan(state):
    if len(state["reviews"]) < len(REVIEWS):
        return REVIEWS[len(state["reviews"])]
    if not state["sealed"]:
        return "seal"
    for item in state["items"]:
        if len(item["votes"]) < 3:
            return f'{item["id"]}-V{len(item["votes"]) + 1}'
    return "report"


def string(value):
    check(isinstance(value, str) and value.strip(), "Nichtleerer Text erwartet.")
    return " ".join(value.split())


def strings(values):
    check(isinstance(values, list), "Liste erwartet.")
    return list(dict.fromkeys(string(value) for value in values))


def key(value):
    return unicodedata.normalize("NFKC", string(value)).casefold()


def combine(target, other):
    for field in ("locations", "sources"):
        target[field] = sorted(set(target[field] + other[field]))
    for evidence in (other["evidence"], *other["additional_evidence"]):
        if evidence != target["evidence"] and evidence not in target["additional_evidence"]:
            target["additional_evidence"].append(evidence)
    target["priority"] = min(target["priority"], other["priority"])


def add(state, item, job):
    check(isinstance(item, dict), "Ungültiger Kandidat.")
    fields = ("title", "priority", "evidence", "impact", "fix", "test")
    entry = {field: string(item[field]) for field in fields}
    entry.update(key=key(item["key"]), locations=strings(item["locations"]),
                 sources=[job], additional_evidence=[], votes=[])
    check(entry["priority"] in LEVELS and entry["locations"], "P0/P1 und Belegstellen nötig.")
    for previous in state["items"]:
        if previous["key"] == entry["key"]:
            combine(previous, entry)
            return
    state["items"].append(entry)


def finish(state, job, agent):
    check(job == state["active"] == plan(state), "Kein passender reservierter Auftrag.")
    agent = string(agent)
    check(agent not in state["agents"].values(), "Für jeden Auftrag einen neuen Agenten verwenden.")
    result = json.load(sys.stdin)
    check(isinstance(result, dict), "JSON-Objekt erwartet.")
    if job in REVIEWS:
        check(isinstance(result["items"], list), "items muss eine Liste sein.")
        for item in result["items"]:
            add(state, item, job)
        state["reviews"][job] = dict(scope=string(result["scope"]), gaps=strings(result["gaps"]))
    else:
        item = next(i for i in state["items"] if i["id"] == job.split("-")[0])
        check(result["vote"] in (*LEVELS, "nein", "unklar"), "Unbekanntes Urteil.")
        item["votes"].append(dict(job=job, vote=result["vote"], reason=string(result["reason"])))
    state["agents"][job] = agent
    state["active"] = None


def verdict(item):
    votes = [v["vote"] for v in item["votes"]]
    check(len(votes) == 3, "Drei Bewertungen erforderlich.")
    if all(v in LEVELS for v in votes):
        return max(votes)
    return "verworfen" if votes == ["nein"] * 3 else "offen"


def report(state):
    head, signature, _ = inventory()
    changed = (head, signature) != (state["head"], state["signature"])
    gaps = [f"{job} – {gap}" for job, r in state["reviews"].items() for gap in r["gaps"]]
    if changed:
        gaps.append("Der Arbeitsstand hat sich geändert. Ergebnisse vor Verwendung erneut prüfen.")
    items = state["items"]
    for item in items:
        item["result"] = verdict(item)
    accepted = sorted((i for i in items if i["result"] in LEVELS), key=lambda i: i["result"])
    counts = {v: sum(i["result"] == v for i in items) for v in (*LEVELS, "offen", "verworfen")}
    title = "Security-Review" + (" mit Einschränkungen" if gaps else "")
    lines = [f"# {title}", "", f'Lauf `{state["run"]}` · Ausgangsstand `{state["head"]}`',
             "", f'{state["count"]} Inventareinträge · 15 Reviews · {len(items) * 3} Einzelvalidierungen',
             "", " · ".join(f"{n} {v}" for v, n in counts.items()), ""]
    if gaps:
        lines.extend(["## Einschränkungen", "", *(f"- {gap}" for gap in gaps), ""])
    if not accepted:
        lines.extend(["Kein durch alle drei Prüfer bestätigter P0/P1-Fund im geprüften Umfang.", ""])
    for item in accepted:
        lines.extend([f'## {item["id"]} · {item["result"]} · {item["title"]}', "",
                      "**Belegstellen**", "", *(f"- {loc}" for loc in item["locations"]), ""])
        lines.extend(["**Befund**  ", item["evidence"], ""])
        if item["additional_evidence"]:
            lines.extend(["**Weitere Belege**", "",
                          *(f"- {e}" for e in item["additional_evidence"]), ""])
        for label, field in (("Auswirkung", "impact"), ("Korrektur", "fix"),
                             ("Regressionstest", "test")):
            lines.extend([f'**{label}**  ', item[field], ""])
        lines.extend(["**Validierung**", "",
                      *(f'- {v["job"]} · {v["vote"]} · {v["reason"]}' for v in item["votes"]), ""])
    lines.extend(["## Abdeckung", "",
                  *(f'- {job} – {r["scope"]}' for job, r in state["reviews"].items()), ""])
    return "\n".join(lines)


def execute(base, action, args):
    folder = base / "laufend"
    state_path = folder / "review.json"
    if action == "init":
        head, signature, files = inventory()
        check(files, "Keine lokalen Repo-Dateien gefunden.")
        check(not folder.exists(), "Es gibt bereits einen Lauf. Mit status fortsetzen.")
        folder.mkdir(mode=0o700)
        run = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:8]
        buckets = {job: [] for job in REVIEWS}
        for index, name in enumerate(files):
            buckets[REVIEWS[index * len(REVIEWS) // len(files)]].append(name)
        save(folder / "inventar.json", buckets)
        state = dict(format=FORMAT, run=run, head=head, signature=signature, count=len(files),
                     reviews={}, agents={}, active=None, sealed=False, items=[])
    else:
        directory(folder)
        check(not state_path.is_symlink(), "Unsicheres Protokoll.")
        state = json.loads(state_path.read_text(encoding="utf-8"))
        check(state["format"] == FORMAT, "Fremdes Protokoll.")
    if action == "claim":
        check(not state["active"], "Es läuft bereits ein Auftrag.")
        job = plan(state)
        check(job not in ("seal", "report"), f"Zuerst {job} ausführen.")
        state["active"] = job
    elif action == "done":
        finish(state, args.job, args.agent)
    elif action == "retry":
        check(args.job == state["active"], "Auftrag ist nicht aktiv.")
        state["active"] = None
    elif action == "merge":
        check(plan(state) == "seal", "Zusammenführen nur zwischen R15 und seal.")
        lookup = {i["key"]: i for i in state["items"]}
        keep, drop = lookup[key(args.keep)], lookup[key(args.drop)]
        check(keep is not drop, "Zwei unterschiedliche Schlüssel erforderlich.")
        combine(keep, drop)
        state["items"].remove(drop)
    elif action == "seal":
        check(plan(state) == "seal", "Erst alle 15 Reviews abschließen. Nur einmal versiegeln.")
        state["items"].sort(key=lambda i: (i["priority"], i["key"]))
        for number, item in enumerate(state["items"], 1):
            item["id"] = f"F{number:02}"
        state["sealed"] = True
    elif action == "report":
        check(plan(state) == "report" and not state["active"], "Prüfungen fehlen.")
        target = base / state["run"]
        check(target.parent == base and not target.exists() and not target.is_symlink(),
              "Ungültiger oder bereits vorhandener Zielordner.")
        save(folder / "bericht.md", report(state))
        save(state_path, state)
        folder.rename(target)
        print(target / "bericht.md")
        return
    if action != "status":
        save(state_path, state)
    print(json.dumps(dict(path=str(folder), active=state["active"],
                          next=None if state["active"] else plan(state),
                          reviews=len(state["reviews"]), items=len(state["items"]),
                          agents=len(state["agents"])), ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("init", "status", "claim", "seal", "report"):
        commands.add_parser(name)
    commands.add_parser("retry").add_argument("job")
    done = commands.add_parser("done")
    done.add_argument("job")
    done.add_argument("agent")
    merge = commands.add_parser("merge")
    merge.add_argument("keep")
    merge.add_argument("drop")
    args = parser.parse_args()
    root = Path(os.fsdecode(git("rev-parse", "--show-toplevel").rstrip(b"\n"))).resolve(strict=True)
    os.chdir(root)
    create = args.action == "init"
    base = directory(directory(root / ".codex", create) / "security", create)
    lock = base / ".review-lock"
    lock.mkdir(mode=0o700)
    try:
        execute(base, args.action, args)
    finally:
        lock.rmdir()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Review angehalten – {exc}")

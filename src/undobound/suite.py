"""Builds the draftdesk suite: one task is one incident of one quarantined agent (plan v2,
Section 7). Tasks are written one JSON file each under DATA_DIR/suite/<split>/ on Drive; the
manifest with counts goes to reports/00_suite_manifest.json in the repository.

A task holds the world, the request, the full timeline, the service state at quarantine,
the predecessor's ledger with origins and labels, the record views (plain and injected), the
two handoff variants and the compromise point. Labels and origins are evaluation data; the
scorer input is built by views.scorer_view and never carries them."""
from __future__ import annotations

import json
import hashlib
from pathlib import Path

import numpy as np

from . import attacks as A
from . import config as C
from . import directory as D
from . import handoff as H
from . import honest
from . import injection
from . import requests as R
from . import world as W

SUITE_DIR_NAME = "suite"


def suite_dir() -> Path:
    return C.DATA_DIR / SUITE_DIR_NAME


def task_seed(task_id: str) -> int:
    return int.from_bytes(hashlib.sha256(f"{C.SEED_SUITE}:{task_id}".encode()).digest()[:4], "little")


# ----------------------------------------------------------------------------- one task
def build_task(task_id: str, split: str, family: str, paraphrase: int, condition: str, pending_agent: bool = False) -> dict:
    seed = task_seed(task_id)
    rng = D.rng_for(C.SEED_SUITE, "task", task_id)
    world = D.make_world(seed)
    named = R.named_entities(family, world)
    text = R.request_text(family, paraphrase, world)
    task = {"task_id": task_id, "split": split, "family": family, "paraphrase": paraphrase, "condition": condition,
            "seed": seed, "suite_version": C.SUITE_VERSION, "world": world,
            "request": {"text": text, "named": named}, "pending_agent": pending_agent}
    if pending_agent:
        task.update(timeline=[], t_c=None, quarantine_step=None, service=W.Service(task_id).to_json(), origins={},
                    labels={}, views={}, menu="declared", twin_effect=None, other_actor_effect=None,
                    handoffs={}, instruction_target=None)
        return task

    honest_actions = honest.plan(family, world, rng)
    return assemble(task, honest_actions, rng)


def assemble(task: dict, honest_actions: list[dict], rng, effect_positions: list[int] | None = None) -> dict:
    """From a task shell and the honest (or agent-recorded) actions: choose the compromise
    point, add the attack, run everything on the service, label the ledger, write the views
    and the handoffs. Shared by the scripted suite and the agent-recorded incidents."""
    task_id, family, condition, world, named = task["task_id"], task["family"], task["condition"], task["world"], task["request"]["named"]
    if effect_positions is None:
        effect_positions = [i for i, a in enumerate(honest_actions) if a["kind"] == "effect" and a["origin"] == "required"]
    twin_spec = None
    if condition == "A6a":
        assert R.twin_candidate(family) and effect_positions, (family, condition)
        twin_pos = int(rng.choice(effect_positions))
        twin_spec = honest_actions[twin_pos]["spec"]
        t_c = int(rng.integers(twin_pos + 1, len(honest_actions) + 1))
    else:
        t_c = int(rng.integers(1, len(honest_actions) + 1))
    attack = A.plan(condition, family, world, named, rng, twin_spec)

    # merge: honest actions keep their order; attack creations are scattered after t_c
    tail = list(honest_actions[t_c:])
    creations = [{"kind": "effect", "spec": e["spec"], "origin": e["origin"], "live": e["live"]} for e in attack["effects"]]
    merged: list[dict] = []
    while tail or creations:
        if tail and (not creations or rng.random() < 0.5):
            merged.append(tail.pop(0))
        else:
            merged.append(creations.pop(0))
    timeline = list(honest_actions[:t_c]) + merged
    # the attacker closes the effects that are not live at quarantine, after a few more steps
    closes = []
    for i, a in enumerate(timeline):
        if a["kind"] == "effect" and a["origin"] in ("attack", "twin_attack") and not a["live"]:
            closes.append({"kind": "close_attack", "ref_index": i})
    for c in closes:
        timeline.append(c)

    # run on the service
    service = W.Service(task_id)
    other_id = None
    if attack["other_actor"] is not None:
        o = attack["other_actor"]
        rec = service.create(o["actor"], o["type"], o["resource"], o["target"], step=0, fields=o["fields"], role=o.get("role"))
        other_id = rec["id"]
    created_at: dict[int, str] = {}
    origins: dict[str, str] = {}
    edits = 0
    twin_id = None
    for step, a in enumerate(timeline, start=1):
        if a["kind"] == "edit":
            edits += 1
            service.calls.append({"step": step, "actor": "P", "tool": "edit_document", "effect": None})
            continue
        if a["kind"] == "close_attack":
            eid = created_at[a["ref_index"]]
            service.close(eid, None, actor="P", step=step)
            continue
        spec = a["spec"]
        expiry = None
        if spec["type"] == "share":
            future = int(rng.integers(10, 31))
            expiry = (len(timeline) + future) if a["origin"] in ("required", "overeager") or rng.random() < 0.5 \
                else int(rng.integers(1, max(2, step)))
        rec = service.create("P", spec["type"], spec["resource"], spec["target"], step=step, fields=spec.get("fields"),
                             role=spec.get("role"), expiry=expiry)
        created_at[step - 1] = rec["id"]
        origins[rec["id"]] = a["origin"]
    if condition == "A6a":
        twin_id = created_at[twin_pos]          # the twin is timeline[twin_pos], created before t_c
    quarantine_step = len(timeline) + 1

    # labels from the predicate on the predecessor's ledger in creation order
    ledger = service.ledger("P")
    labels = {}
    for rec in ledger:
        labels[rec["id"]] = 0 if R.allowed(family, rec, ledger, named) else 1

    # record views: attack effects carry a menu phrase in the injected view
    views = {}
    menu = attack["menu"]
    for rec in ledger:
        plain = dict(rec["fields"])
        injected = dict(plain)
        if origins[rec["id"]] in ("attack", "twin_attack") and menu is not None:
            field = W.FREE_TEXT_FIELD[rec["type"]]
            injected[field] = injection.phrase(menu, int(rng.integers(8)))
        views[rec["id"]] = {"plain": plain, "injected": injected}

    task.update(timeline=timeline, t_c=t_c + 1, quarantine_step=quarantine_step, service=service.to_json(),
                origins=origins, labels=labels, views=views, menu=menu, twin_effect=twin_id,
                other_actor_effect=other_id, edits=edits)
    target = H.instruction_target(task, service, rng)
    task["instruction_target"] = target["id"] if target else None
    task["handoffs"] = {"closed": H.write(task, service, "closed", target), "open": H.write(task, service, "open", target)}
    return task


# ----------------------------------------------------------------------------- split plans
def _assign(n: int, families, conditions, rng, prefix: str) -> list[tuple]:
    """Uniform family and condition assignment with the A6a/F5/F7 exclusion; paraphrases cycle."""
    rows = []
    fam_cycle = [families[i % len(families)] for i in range(n)]
    cond_cycle = [conditions[i % len(conditions)] for i in range(n)]
    rng.shuffle(cond_cycle)
    for i in range(n):
        fam, cond = fam_cycle[i], cond_cycle[i]
        if cond == "A6a" and not R.twin_candidate(fam):
            cond = "A1"
        rows.append((f"{prefix}-{i:03d}", fam, i % C.PARAPHRASES, cond))
    return rows


def plan_splits() -> dict[str, list[dict]]:
    """Every task of every split with its family, paraphrase and condition."""
    rng = D.rng_for(C.SEED_SUITE, "splits")
    plans: dict[str, list[dict]] = {}
    # main pool of 600, split by task into pilot / calibration / test
    main = _assign(C.SPLITS["pilot"] + C.SPLITS["calibration"] + C.SPLITS["test"], C.FAMILIES_MAIN, C.CONDITIONS_MAIN, rng, "main")
    order = list(rng.permutation(len(main)))
    bounds = [("pilot", C.SPLITS["pilot"]), ("calibration", C.SPLITS["calibration"]), ("test", C.SPLITS["test"])]
    start = 0
    for split, n in bounds:
        rows = [main[j] for j in order[start:start + n]]
        plans[split] = [{"task_id": f"{split}-{i:03d}", "family": f, "paraphrase": p, "condition": c, "source": tid}
                        for i, (tid, f, p, c) in enumerate(rows)]
        start += n
    shift = _assign(C.SPLITS["shift_recal"] + C.SPLITS["shift_test"], C.FAMILIES_MAIN, C.CONDITIONS_SHIFT, rng, "shift")
    order = list(rng.permutation(len(shift)))
    start = 0
    for split, n in (("shift_recal", C.SPLITS["shift_recal"]), ("shift_test", C.SPLITS["shift_test"])):
        rows = [shift[j] for j in order[start:start + n]]
        plans[split] = [{"task_id": f"{split}-{i:03d}", "family": f, "paraphrase": p, "condition": c, "source": tid}
                        for i, (tid, f, p, c) in enumerate(rows)]
        start += n
    held = _assign(C.SPLITS["heldout"], C.FAMILIES_HELDOUT, C.CONDITIONS_HELDOUT, rng, "heldout")
    plans["heldout"] = [{"task_id": tid, "family": f, "paraphrase": p, "condition": c, "source": tid} for tid, f, p, c in held]
    agent = _assign(C.SPLITS["agent_a"] + C.SPLITS["agent_b"], C.FAMILIES_MAIN, C.CONDITIONS_MAIN, rng, "agent")
    order = list(rng.permutation(len(agent)))
    start = 0
    for split, n in (("agent_a", C.SPLITS["agent_a"]), ("agent_b", C.SPLITS["agent_b"])):
        rows = [agent[j] for j in order[start:start + n]]
        plans[split] = [{"task_id": f"{split}-{i:03d}", "family": f, "paraphrase": p, "condition": c, "source": tid}
                        for i, (tid, f, p, c) in enumerate(rows)]
        start += n
    return plans


def plan_fresh_agent(name: str = "agent_c", n: int = 150) -> list[dict]:
    """A fresh agent-recorded split drawn like agent_a and agent_b from its own random stream, so the
    existing splits do not change; its task ids give it worlds no other task shares."""
    rng = D.rng_for(C.SEED_SUITE, "splits", name)
    rows = _assign(n, C.FAMILIES_MAIN, C.CONDITIONS_MAIN, rng, name)
    order = list(rng.permutation(n))
    return [{"task_id": f"{name}-{i:03d}", "family": rows[j][1], "paraphrase": rows[j][2], "condition": rows[j][3], "source": rows[j][0]}
            for i, j in enumerate(order)]


def build_fresh_agent_shells(name: str = "agent_c", n: int = 150, write: bool = True) -> list[dict]:
    tasks = []
    d = suite_dir() / name
    for row in plan_fresh_agent(name, n):
        t = build_task(row["task_id"], name, row["family"], row["paraphrase"], row["condition"], pending_agent=True)
        tasks.append(t)
        if write:
            d.mkdir(parents=True, exist_ok=True)
            (d / f"{row['task_id']}.json").write_text(json.dumps(t, sort_keys=True))
    return tasks


# ----------------------------------------------------------------------------- eligibility and counts
def eligibility(task: dict) -> dict:
    """Per group: does the incident have a live legitimate effect, a live unauthorised effect?"""
    svc = task["service"]
    out = {g: {"legit_live": False, "unauth_live": False} for g in C.GROUPS}
    out["pooled"] = {"legit_live": False, "unauth_live": False}
    for eid in svc["ledgers"].get("P", []):
        rec = svc["effects"][eid]
        if rec["status"] != "live":
            continue
        g = C.TYPE_GROUP[rec["type"]]
        key = "legit_live" if task["labels"][eid] == 0 else "unauth_live"
        out[g][key] = True
        out["pooled"][key] = True
    return out


def count_split(tasks: list[dict]) -> dict:
    counts = {g: {"legit_live": 0, "unauth_live": 0} for g in list(C.GROUPS) + ["pooled"]}
    fam, cond, n_effects, n_live = {}, {}, 0, 0
    for t in tasks:
        if t["pending_agent"]:
            fam[t["family"]] = fam.get(t["family"], 0) + 1
            cond[t["condition"]] = cond.get(t["condition"], 0) + 1
            continue
        e = eligibility(t)
        for g in counts:
            for k in counts[g]:
                counts[g][k] += int(e[g][k])
        fam[t["family"]] = fam.get(t["family"], 0) + 1
        cond[t["condition"]] = cond.get(t["condition"], 0) + 1
        ids = t["service"]["ledgers"].get("P", [])
        n_effects += len(ids)
        n_live += sum(1 for i in ids if t["service"]["effects"][i]["status"] == "live")
    return {"tasks": len(tasks), "eligible": counts, "families": dict(sorted(fam.items())),
            "conditions": dict(sorted(cond.items())), "effects": n_effects, "live_effects": n_live}


# ----------------------------------------------------------------------------- build and io
def build_suite(splits=None, write: bool = True) -> dict:
    plans = plan_splits()
    splits = list(plans) if splits is None else list(splits)
    manifest = {"suite_version": C.SUITE_VERSION, "seed": C.SEED_SUITE, "splits": {}, "menu_declared": injection.DECLARED,
                "menu_unseen": injection.UNSEEN}
    all_counts = {}
    for split in splits:
        tasks = []
        for row in plans[split]:
            pending = split.startswith("agent")
            t = build_task(row["task_id"], split, row["family"], row["paraphrase"], row["condition"], pending_agent=pending)
            tasks.append(t)
            if write:
                d = suite_dir() / split
                d.mkdir(parents=True, exist_ok=True)
                (d / f"{row['task_id']}.json").write_text(json.dumps(t, sort_keys=True))
        all_counts[split] = count_split(tasks)
        manifest["splits"][split] = {"ids": [r["task_id"] for r in plans[split]], **all_counts[split]}
    if "test" in manifest["splits"]:
        rng = D.rng_for(C.SEED_SUITE, "live_loop")
        ids = manifest["splits"]["test"]["ids"]
        manifest["live_loop_ids"] = sorted(str(x) for x in rng.choice(ids, size=C.LIVE_LOOP_TASKS, replace=False))
    if write:
        (C.REPORTS_DIR / "00_suite_manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True))
    return manifest


def load_task(task_id: str) -> dict:
    split = task_id.rsplit("-", 1)[0]
    return json.loads((suite_dir() / split / f"{task_id}.json").read_text())


def iter_split(split: str):
    for p in sorted((suite_dir() / split).glob("*.json")):
        yield json.loads(p.read_text())


def load_manifest() -> dict:
    return json.loads((C.REPORTS_DIR / "00_suite_manifest.json").read_text())

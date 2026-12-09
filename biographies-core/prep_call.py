#!/usr/bin/env python3
"""Before a call: a short list of the most useful things to ask.

    python3 biographies-core/prep_call.py                    # for the subject (or the only narrator)
    python3 biographies-core/prep_call.py --narrator sister  # for one narrator, when there are several
    python3 biographies-core/prep_call.py --count 12

Picks from the gaps in the life outline (threads nobody has talked about, in the stages with the
least said), threads only mentioned in passing, the follow-ups in the latest summaries, years with
photos but no conversation, and things to double-check, and pairs each gap with a starter question
from prompts/story-prompts.yaml. Writes dashboard/next-call.md (derived; make it again before
each call) and prints it.

Copyright 2026, Michael A. Heroux. MIT License.
"""
import argparse
import datetime as dt
import pathlib
import sys

import yaml

CORE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(CORE))
import build_dashboard as bd  # noqa: E402

ROOT = CORE.parent
# Thread ids a biography may have renamed in its own outline.
ALIASES = {"meeting-mom": "meeting-spouse", "meeting-dad": "meeting-spouse",
           "how-he-wants-to-be-remembered": "how-they-want-to-be-remembered",
           "how-she-wants-to-be-remembered": "how-they-want-to-be-remembered"}


def load_deck():
    path = ROOT / "story-prompts.yaml"  # a biography may keep its own deck
    if not path.exists():
        path = CORE / "prompts" / "story-prompts.yaml"
    return (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("stages") or {}


def card(deck, stage, thread):
    """The deck entry for a thread: same stage first, then the same thread in any stage."""
    t = ALIASES.get(thread, thread)
    if t in (deck.get(stage) or {}):
        return deck[stage][t]
    for threads in deck.values():
        if t in (threads or {}):
            return threads[t]
    return None


def phrase(c, thread, to_subject, name):
    if c:
        q = c.get("ask") if to_subject else (c.get("ask_other") or c.get("ask"))
        fus = c.get("follow_ups") if to_subject else c.get("follow_ups_other")  # follow-ups are worded to the subject
        return q.replace("{name}", name), [f.replace("{name}", name) for f in fus or []]
    words = thread.replace("-", " ")
    return (f"Tell me about {words}." if to_subject else f"What do you remember about {name} and {words}?"), []


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--narrator", help="narrator id from life-outline.yaml (default: the subject)")
    ap.add_argument("--count", type=int, default=10, help="about how many items (default 10)")
    args = ap.parse_args()

    outline, sessions = bd.load()
    years, stage_stats, gaps, follow_ups, corrections, _ = bd.analyze(outline, sessions)
    photos = bd.load_photos()
    unspoken, _ = bd.add_photos(years, photos, sessions)
    deck = load_deck()
    names = bd.narrator_names(outline)
    rels = {str(n["id"]): n.get("relationship") for n in outline.get("narrators") or [] if n.get("id")}
    who = args.narrator or next((i for i, r in rels.items() if r == "self"), None) or (next(iter(names)) if len(names) == 1 else None)
    if args.narrator and names and args.narrator not in names:
        sys.exit(f"No narrator '{args.narrator}' in life-outline.yaml (have: {', '.join(names)})")
    to_subject = (rels.get(who) == "self") if names else True
    subject = str(outline.get("subject", "them"))
    n = max(4, args.count)

    # 1. untouched threads, emptiest stages first (reflections kept for the closing question)
    stages = [s for s in outline["stages"] if s["id"] != "reflections"]
    stages.sort(key=lambda s: (stage_stats[s["id"]]["by"].get(who, 0) if who and len(names) > 1
                               else stage_stats[s["id"]]["minutes"]))
    new = []
    for st in stages:
        said = stage_stats[st["id"]]["threads"]
        for t in st.get("threads", []):
            if t not in said:
                new.append((st, t))
    # 2. threads only mentioned in passing
    thin = [(st, t) for st in stages for t, d in stage_stats[st["id"]]["threads"].items() if d == 1]

    out = [f"# Before the next call{' with ' + names[who] if who in names and len(names) > 1 else ''}",
           f"_Made {dt.date.today().isoformat()} from {len(sessions)} session summaries by `prep_call.py`. "
           "Pick a few; one good story beats a list of facts._", ""]

    budget_new, budget_thin, budget_fu = max(2, n * 4 // 10), max(1, n // 10), max(2, n * 3 // 10)
    out.append("## Something new")
    picked_stages = {}
    for st, t in new:
        if len([1 for s in picked_stages.values() if s == st["id"]]) >= 2:
            continue  # at most two from one stage
        if len(picked_stages) >= budget_new:
            break
        q, fus = phrase(card(deck, st["id"], t), t, to_subject, subject)
        picked_stages[t + st["id"]] = st["id"]
        out.append(f"- **{st['label']}, {t.replace('-', ' ')}.** {q}")
        out += [f"  - {f}" for f in fus[:2]]
    if not picked_stages:
        out.append("- Every thread in the outline has come up. Add threads to life-outline.yaml, or go deeper below.")

    if thin:
        out += ["", "## Go deeper (only mentioned so far)"]
        for st, t in thin[:budget_thin]:
            q, _ = phrase(card(deck, st["id"], t), t, to_subject, subject)
            out.append(f"- **{st['label']}, {t.replace('-', ' ')}.** {q}")

    resolved = bd.load_resolved()
    fus, _ = bd.open_items(follow_ups, sessions, resolved)
    checks, _ = bd.open_items(corrections, sessions, resolved)

    people = bd.people_without_story(outline, sessions)
    if people:
        out += ["", "## People with no story yet"]
        for name, n_sess, who_is in people[:max(2, n // 5)]:
            q = (f"Tell me about {name}. What do you remember best?" if to_subject
                 else f"What do you remember about {name}?")
            out.append(f"- **{name}**{' (' + who_is + ')' if who_is else ''}. {q} _(named in {n_sess} session(s))_")

    facts = bd.unrecorded_facts()
    if facts:
        out += ["", "## From your notes: ask for it in his own words"]
        out += [f"- {f} _({src}#{fid})_" for src, fid, f in facts[:2]]

    if fus:
        out += ["", "## Follow-ups (most important first)"]
        out += [f"- {g['text']} _({', '.join(g['sessions'])} · id {g['id']})_" for g in fus[:budget_fu]]

    if unspoken:
        out += ["", "## From the photos",
                f"- Photos from {', '.join(bd.ranges(unspoken))} haven't come up yet. Look at one together and ask who, where and when."]

    if checks:
        out += ["", "## Quick checks (a minute each)"]
        out += [f"- {g['text']} _({', '.join(g['sessions'])} · id {g['id']})_" for g in checks[:3]]

    refl = next((s for s in outline["stages"] if s["id"] == "reflections"), None)
    if refl:
        said = stage_stats["reflections"]["threads"]
        left = [t for t in refl.get("threads", []) if t not in said] or refl.get("threads", [])
        if left:
            q, _ = phrase(card(deck, "reflections", left[0]), left[0], to_subject, subject)
            out += ["", "## To close", f"- {q}"]

    out += ["", "_When something is settled, add its id to `resolved.yaml` so it stops coming back._"]
    (ROOT / "dashboard").mkdir(exist_ok=True)
    (ROOT / "dashboard" / "next-call.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()

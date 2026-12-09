#!/usr/bin/env python3
"""Build the life-coverage dashboard from summaries/*.md and life-outline.yaml.

    pip3 install pyyaml
    python3 biographies-core/build_dashboard.py

Writes dashboard/index.html (open it in a browser) and dashboard/gaps.md (a plain list to glance
at before the next call). Both are derived; rebuild any time a summary changes.

Copyright 2026, Michael A. Heroux. MIT License.
"""
import datetime as dt
import hashlib
import html
import json
import pathlib
import re
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEPTH = {"mention": 1, "some": 2, "deep": 3}
DEPTH_NAME = {0: "not yet", 1: "mentioned", 2: "some detail", 3: "in depth"}
WIDE_SPAN = 12  # a segment about more years than this counts only as a passing mention of each


def to_sec(ts):
    parts = [int(p) for p in str(ts).split(":")]
    sec = 0
    for p in parts:
        sec = sec * 60 + p
    return sec


def load():
    outline = yaml.safe_load((ROOT / "life-outline.yaml").read_text())
    sessions = []
    for path in sorted((ROOT / "summaries").glob("*.md")):
        if path.name.startswith("_"):
            continue
        text = path.read_text(encoding="utf-8")
        if not text.startswith("---"):
            print(f"warning: {path.name} has no front matter, skipped", file=sys.stderr)
            continue
        _, fm, body = text.split("---", 2)
        data = yaml.safe_load(fm) or {}
        data["_file"] = path.name
        data["_notes"] = body.strip()
        sessions.append(data)
    sessions.sort(key=lambda s: (str(s.get("recorded", "")), str(s.get("session", ""))))
    assign_narrators(outline, sessions)
    return outline, sessions


def narrator_names(outline):
    """{id: name} for the narrators in life-outline.yaml (empty if none are listed)."""
    return {str(n["id"]): str(n.get("name") or n["id"]) for n in (outline.get("narrators") or []) if n.get("id")}


def assign_narrators(outline, sessions):
    """Give every session a `_narrator`: its summary's `narrator`, else audio/SOURCES.yaml, else the
    only narrator in life-outline.yaml. Each segment gets `_told_by`: its `told_by`, else the session's."""
    names = narrator_names(outline)
    by_file = {}
    src = ROOT / "audio" / "SOURCES.yaml"
    if src.exists():
        try:
            for r in (yaml.safe_load(src.read_text()) or {}).get("recordings") or []:
                if r.get("file") and r.get("narrator"):
                    by_file[pathlib.Path(str(r["file"])).stem] = str(r["narrator"])
        except Exception as exc:
            print(f"warning: audio/SOURCES.yaml unreadable ({exc})", file=sys.stderr)
    only = next(iter(names)) if len(names) == 1 else None
    unknown = set()
    for s in sessions:
        stem = pathlib.Path(str(s.get("audio") or "")).stem
        n = s.get("narrator") or by_file.get(str(s.get("session"))) or by_file.get(stem) or only
        s["_narrator"] = str(n) if n else None
        for seg in s.get("segments") or []:
            t = seg.get("told_by") or s["_narrator"]
            seg["_told_by"] = str(t) if t else None
            if names and seg["_told_by"] and seg["_told_by"] not in names:
                unknown.add(seg["_told_by"])
    if unknown:
        print(f"warning: narrators not in life-outline.yaml: {', '.join(sorted(unknown))}", file=sys.stderr)


def load_photos():
    """Imported Photo Stories photos (rebuilds photos/index.yaml first, if there are any)."""
    try:
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
        import photos as photos_tool
        return photos_tool.build_index() or []
    except Exception as exc:  # photos are optional; never block the dashboard
        print(f"note: photos skipped ({exc})", file=sys.stderr)
        return []


def analyze(outline, sessions):
    y0, y1 = outline["birth_year"], outline["through_year"]
    stages = {st["id"]: st for st in outline["stages"]}
    years = {y: {"depth": 0, "minutes": 0.0, "hits": [], "photos": [], "by": {}} for y in range(y0, y1 + 1)}
    stage_stats = {sid: {"minutes": 0.0, "sessions": set(), "threads": {}, "by": {}} for sid in stages}
    unknown_stages = set()

    for s in sessions:
        sid_session = s.get("session", s["_file"])
        for seg in s.get("segments") or []:
            depth = DEPTH.get(seg.get("depth", "mention"), 1)
            try:
                minutes = max(0.0, (to_sec(seg["end"]) - to_sec(seg["start"])) / 60)
            except Exception:
                minutes = 0.0
            hit = {"session": sid_session, "start": seg.get("start", ""), "topic": seg.get("topic", ""),
                   "depth": depth, "audio": s.get("audio", ""), "low": seg.get("years_confidence") == "low",
                   "by": seg.get("_told_by")}
            who = seg.get("_told_by")
            rng = seg.get("years")
            if rng:
                a, b = (rng[0], rng[-1]) if isinstance(rng, list) else (rng, rng)
                span = [y for y in range(int(a), int(b) + 1) if y in years]
                # A remark spanning many years ("the reunions since 1975") says little about any one
                # of them: it counts as a passing mention of each year, and its minutes go to none.
                wide = len(span) > WIDE_SPAN
                ydepth = min(depth, 1) if wide else depth
                hit = {**hit, "wide": wide}
                for y in span:
                    years[y]["depth"] = max(years[y]["depth"], ydepth)
                    if not wide:
                        years[y]["minutes"] += minutes / max(1, len(span))
                    years[y]["hits"].append(hit)
                    if who:
                        years[y]["by"][who] = max(years[y]["by"].get(who, 0), ydepth)
            st = seg.get("stage")
            if st in stage_stats:
                ss = stage_stats[st]
                ss["minutes"] += minutes
                ss["sessions"].add(sid_session)
                if who:
                    ss["by"][who] = ss["by"].get(who, 0) + minutes
                for th in seg.get("threads") or []:
                    ss["threads"][th] = max(ss["threads"].get(th, 0), depth)
            elif st:
                unknown_stages.add(st)

    # contiguous year gaps: years with no real detail yet (nothing, or only passing mentions)
    gaps, start = [], None
    for y in range(y0, y1 + 2):
        empty = y <= y1 and years[y]["depth"] <= 1
        if empty and start is None:
            start = y
        if not empty and start is not None:
            gaps.append((start, y - 1))
            start = None
    gaps.sort(key=lambda g: g[0] - g[1])  # longest first

    follow_ups = [(s.get("session", s["_file"]), as_text(f)) for s in sessions for f in (s.get("follow_ups") or [])]
    corrections = [(s.get("session", s["_file"]), as_text(c)) for s in sessions for c in (s.get("corrections") or [])]
    return years, stage_stats, gaps, follow_ups, corrections, unknown_stages


# ---------------------------------------------------------------- open questions
def as_text(x):
    """A follow-up or correction as plain text (a summary may write one as a {key: value} pair)."""
    if isinstance(x, dict):
        return "; ".join(f"{k}: {v}" for k, v in x.items())
    return str(x)


def item_id(session, text):
    """A short, stable id for one follow-up or correction, for marking it resolved."""
    return hashlib.sha1(f"{session}|{text}".encode("utf-8")).hexdigest()[:6]


STOP = set("""a an and are as at be but by did do does for from had has have he her him his how i if in
is it its me my of on or our she so than that the their them then there they this to was we were what
when where which who whom why will with would you your about after again also any ask been before both
could each into just more most much now only other over said says same some such these those through
very still here""".split())


def _words(text):
    return {w for w in re.findall(r"[a-z0-9']+", text.lower()) if len(w) > 2 and w not in STOP}


def load_resolved():
    """resolved.yaml: follow-ups and corrections already settled, by `id` or by `match` (text it contains)."""
    path = ROOT / "resolved.yaml"
    if not path.exists():
        return []
    try:
        return (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("resolved") or []
    except Exception as exc:
        print(f"warning: resolved.yaml unreadable ({exc})", file=sys.stderr)
        return []


MERGE_AT = 0.33  # share of distinct words two items must have in common to count as the same question


def open_items(raw, sessions, resolved):
    """Drop resolved items, merge near-duplicates across sessions, and rank what is left: items raised
    in more sessions first, then the most recent. Returns ([{id, text, sessions}], number resolved)."""
    ids = {str(r["id"]) for r in resolved if r.get("id")}
    matches = [str(r["match"]).lower() for r in resolved if r.get("match")]
    order = {s.get("session", s["_file"]): i for i, s in enumerate(sessions)}  # oldest first
    groups, n_resolved = [], 0
    for sess, text in raw:
        iid = item_id(sess, text)
        if iid in ids or any(m in text.lower() for m in matches):
            n_resolved += 1
            continue
        w = _words(text)
        for g in groups:
            union = w | g["_w"]
            if union and len(w & g["_w"]) / len(union) >= MERGE_AT:
                if sess not in g["sessions"]:
                    g["sessions"].append(sess)
                g["ids"].append(iid)
                break
        else:
            groups.append({"id": iid, "ids": [iid], "text": text, "sessions": [sess], "_w": w})
    groups.sort(key=lambda g: (-len(g["sessions"]), -max(order.get(s, 0) for s in g["sessions"])))
    for g in groups:
        g.pop("_w")
    return groups, n_resolved


# ---------------------------------------------------------------- people with no story yet
TITLES = {"grandpa", "grandma", "grandmother", "grandfather", "uncle", "aunt", "mom", "dad", "mother", "father",
          "sister", "brother", "cousin", "great", "mr", "mrs", "miss", "dr", "the", "and", "his", "her", "st",
          "sisters", "brothers", "friend", "friends", "wife", "husband", "neighbor", "neighbors", "family",
          "kids", "children", "nuns", "girls", "boys", "people", "parents", "grandparents", "aunts", "uncles",
          "birthday", "one", "some", "other", "their", "man", "woman", "boy", "girl", "nurse", "nurses"}
GENERIC_START = ("a ", "an ", "his ", "her ", "their ", "the ", "one ", "some ", "two ", "several ")


def name_keys(name):
    return [w for w in re.findall(r"[A-Za-z][A-Za-z'’-]+", str(name).replace("[?]", ""))
            if w.lower() not in TITLES and len(w) > 2]


def people_without_story(outline, sessions):
    """People named in the summaries whose name never appears in a segment told in some detail.
    Returns [(name, number of sessions naming them, who they are)], most often named first."""
    skip = {str(outline.get("subject", "")).lower(), str(outline.get("interviewer", "")).lower()}
    skip |= {str(n.get("name", "")).lower() for n in outline.get("narrators") or []}
    told = " ".join(str(seg.get("topic", "")) for s in sessions for seg in (s.get("segments") or [])
                    if DEPTH.get(seg.get("depth", "mention"), 1) >= 2).lower()
    told_words = set(re.findall(r"[a-z'’-]+", told))
    seen = {}
    for s in sessions:
        for p in s.get("people") or []:
            name = str(p.get("name", "")).strip()
            keys = name_keys(name)
            if not name or name.lower() in skip or not keys or name.lower().startswith(GENERIC_START):
                continue
            k = " ".join(keys).lower()
            entry = seen.setdefault(k, {"name": name, "sessions": set(), "who": p.get("who") or ""})
            entry["sessions"].add(s.get("session"))
    out = [(v["name"], len(v["sessions"]), v["who"]) for k, v in seen.items()
           if not any(w.lower() in told_words for w in k.split())]
    out.sort(key=lambda x: (-x[1], x[0]))
    return out


# ---------------------------------------------------------------- facts from the owner's notes
def unrecorded_facts():
    """Facts the owner wrote down (corrections.yaml or notes.yaml, `facts:` with `confirmed:`) that the
    narrator hasn't yet told on a recording: good things to ask about."""
    out = []
    for name in ("corrections.yaml", "notes.yaml"):
        path = ROOT / name
        if not path.exists():
            continue
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        except Exception:
            continue
        for f in data.get("facts") or []:
            if not f.get("confirmed"):
                out.append((name, str(f.get("id", "")), " ".join(str(f.get("fact", "")).split())))
    return out


def add_photos(years, photos, sessions):
    """Put photos on the year map; return (years with photos but no talk, people only in photos)."""
    for ph in photos:
        rng = ph.get("years")
        if not rng:
            continue
        span = [y for y in range(rng[0], rng[1] + 1) if y in years]
        if len(span) > 12:  # "the 1900s" says too little to place it on the map
            continue
        for y in span:
            years[y]["photos"].append({"caption": ph.get("caption") or "untitled", "file": ph.get("file"),
                                       "people": ph.get("people") or []})
    unspoken = sorted(y for y, v in years.items() if v["photos"] and v["depth"] == 0)
    said = " ".join(str(p.get("name", "")) for s in sessions for p in (s.get("people") or [])).lower()
    said += " " + " ".join(str(seg.get("topic", "")) for s in sessions for seg in (s.get("segments") or [])).lower()
    pic_people = {}
    for ph in photos:
        for n in ph.get("people") or []:
            pic_people.setdefault(n, 0)
            pic_people[n] += 1
    not_mentioned = sorted((n for n in pic_people if n != "unnamed person"
                            and n.split()[0].lower() not in said), key=lambda n: -pic_people[n])
    return unspoken, [(n, pic_people[n]) for n in not_mentioned]


def single_narrator_stages(outline, stage_stats):
    """With more than one narrator: (stage label, narrator name) for stages only one of them has told."""
    names = narrator_names(outline)
    if len(names) < 2:
        return []
    out = []
    for st in outline["stages"]:
        by = stage_stats[st["id"]]["by"]
        if len(by) == 1:
            n = next(iter(by))
            out.append((st["label"], names.get(n, n)))
    return out


def told_by_text(outline, by):
    names = narrator_names(outline)
    return ", ".join(f"{names.get(n, n)} {m:.0f} min" for n, m in sorted(by.items(), key=lambda x: -x[1]))


def ranges(ys):
    out, start, prev = [], None, None
    for y in ys:
        if start is None:
            start = prev = y
        elif y == prev + 1:
            prev = y
        else:
            out.append((start, prev)); start = prev = y
    if start is not None:
        out.append((start, prev))
    return [f"{a}" if a == b else f"{a}–{b}" for a, b in out]


def esc(x):
    return html.escape(str(x), quote=True)


def write_gaps_md(outline, sessions, years, stage_stats, gaps, follow_ups, corrections, photo_gaps=((), ()), extra=None):
    lines = [f"# What's left to talk about with {outline['subject']}",
             f"_Built {dt.date.today().isoformat()} from {len(sessions)} session summaries. Derived file — rebuild with `python3 biographies-core/build_dashboard.py`._", ""]
    lines += ["## Years with no real detail yet (longest stretches first)",
              "Nothing said, or only passing mentions (including remarks that span many years)."]
    lines += [f"- {a}–{b} ({b - a + 1} yrs)" if b > a else f"- {a}" for a, b in gaps] or ["- none"]
    lines += ["", "## Life stages and untouched threads"]
    several = len(narrator_names(outline)) > 1
    for st in outline["stages"]:
        ss = stage_stats[st["id"]]
        untouched = [t for t in st.get("threads", []) if t not in ss["threads"]]
        thin = [t for t, d in ss["threads"].items() if d == 1]
        lines.append(f"- **{st['label']}** — {ss['minutes']:.0f} min across {len(ss['sessions'])} session(s)")
        if several and ss["by"]:
            lines.append(f"  - told by: {told_by_text(outline, ss['by'])}")
        if untouched:
            lines.append(f"  - not yet: {', '.join(untouched)}")
        if thin:
            lines.append(f"  - only mentioned: {', '.join(thin)}")
    single = single_narrator_stages(outline, stage_stats)
    if single:
        lines += ["", "## Told by only one narrator so far"]
        lines += [f"- {label}: only {who}" for label, who in single]
    unspoken, pic_people = photo_gaps
    if unspoken or pic_people:
        lines += ["", "## From the photos"]
        if unspoken:
            lines.append(f"- Years with photos but no conversation yet: {', '.join(ranges(unspoken))}")
        for n, c in pic_people[:15]:
            lines.append(f"- {n} is in {c} photo(s) but hasn't come up in the conversations")
    extra = extra or {}
    if extra.get("people"):
        lines += ["", "## People named but no story yet (most often named first)"]
        lines += [f"- {n}{' (' + w + ')' if w else ''}: named in {c} session(s)" for n, c, w in extra["people"]]
    if extra.get("facts"):
        lines += ["", "## From your notes, not yet told on a recording",
                  "Ask him to tell these in his own words; then set `confirmed` to that session."]
        lines += [f"- {fact} _({src}#{fid})_" for src, fid, fact in extra["facts"]]

    def item(g):
        more = f"raised in {len(g['sessions'])} sessions: " if len(g["sessions"]) > 1 else ""
        return f"- {g['text']} _({more}{', '.join(g['sessions'])} · id {g['id']})_"
    lines += ["", "## Follow-ups, most important first",
              "Raised in more sessions first, then the most recent. Settled ones go in `resolved.yaml` (by id)."]
    lines += [item(g) for g in follow_ups] or ["- none"]
    if corrections:
        lines += ["", "## Things to double-check"]
        lines += [item(g) for g in corrections]
    if extra.get("resolved"):
        lines += ["", f"_{extra['resolved']} follow-up(s) and check(s) marked settled in resolved.yaml are not shown._"]
    (ROOT / "dashboard" / "gaps.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_html(outline, sessions, years, stage_stats, gaps, follow_ups, corrections, photos=(), photo_gaps=((), ()),
               extra=None):
    extra = extra or {}
    y0, y1 = outline["birth_year"], outline["through_year"]
    total_min = sum(float(s.get("duration_min") or 0) for s in sessions)
    covered = sum(1 for v in years.values() if v["depth"] >= 2)
    pct = round(100 * covered / len(years)) if years else 0

    # timeline: one row per decade
    rows = []
    for dec in range(y0 - y0 % 10, y1 + 1, 10):
        cells = []
        for y in range(dec, dec + 10):
            if y < y0 or y > y1:
                cells.append('<span class="yr out"></span>')
                continue
            v = years[y]
            age = y - y0
            tip = f"{y} (age {age}): {DEPTH_NAME[v['depth']]}"
            if v["minutes"]:
                tip += f", ~{v['minutes']:.0f} min"
            if v["photos"]:
                tip += f", {len(v['photos'])} photo(s)"
            dot = '<i class="pdot"></i>' if v["photos"] else ""
            cells.append(f'<button class="yr d{v["depth"]}" data-y="{y}" title="{esc(tip)}">'
                         f'<span>{str(y)[2:]}</span>{dot}</button>')
        rows.append(f'<div class="dec"><span class="declab">{dec}s</span><div class="cells">{"".join(cells)}</div></div>')

    names = narrator_names(outline)
    several = len(names) > 1
    stage_rows = []
    max_min = max([ss["minutes"] for ss in stage_stats.values()] + [1])
    for st in outline["stages"]:
        ss = stage_stats[st["id"]]
        chips = "".join(
            f'<span class="chip d{ss["threads"].get(t, 0)}" title="{esc(DEPTH_NAME[ss["threads"].get(t, 0)])}">{esc(t.replace("-", " "))}</span>'
            for t in st.get("threads", []))
        extra_threads = [t for t in ss["threads"] if t not in st.get("threads", [])]
        chips += "".join(f'<span class="chip d{ss["threads"][t]} extra">{esc(t.replace("-", " "))}</span>' for t in extra_threads)
        yrs = f'{st["years"][0]}–{st["years"][1]}' if st.get("years") else "any time"
        w = 100 * ss["minutes"] / max_min
        told = (f'<div class="told">Told by {esc(told_by_text(outline, ss["by"]))}</div>'
                if several and ss["by"] else "")
        stage_rows.append(
            f'<div class="stage"><div class="sthead"><span class="stname">{esc(st["label"])}</span>'
            f'<span class="stmeta">{yrs} · {ss["minutes"]:.0f} min · {len(ss["sessions"])} session(s)</span></div>'
            f'<div class="bar"><i style="width:{w:.1f}%"></i></div><div class="chips">{chips}</div>{told}</div>')

    gap_items = "".join(
        f'<li><b>{a}–{b}</b> <span class="muted">age {a - y0}–{b - y0} · {b - a + 1} years</span></li>' if b > a
        else f'<li><b>{a}</b> <span class="muted">age {a - y0}</span></li>' for a, b in gaps[:8]) or "<li>Every year has come up at least once.</li>"
    def li(g):
        more = f"raised in {len(g['sessions'])} sessions · " if len(g["sessions"]) > 1 else ""
        return (f'<li>{esc(g["text"])} <span class="muted">· {esc(more)}{esc(", ".join(g["sessions"]))}'
                f' · id {esc(g["id"])}</span></li>')
    fu_items = "".join(li(g) for g in follow_ups) or "<li class='muted'>None yet.</li>"
    if extra.get("resolved"):
        fu_items += f"<li class='muted'>{extra['resolved']} settled in resolved.yaml, not shown.</li>"
    corr = ("<h2>Double-check</h2><div class=\"card\"><ul>" + "".join(li(g) for g in corrections) + "</ul></div>") if corrections else ""
    people_card = ""
    if extra.get("people"):
        people_card = ("<h2>Named, no story yet</h2><div class=\"card\"><ul>" + "".join(
            f'<li><b>{esc(n)}</b>{" · " + esc(w) if w else ""} <span class="muted">· named in {c} session(s)</span></li>'
            for n, c, w in extra["people"][:20]) + "</ul></div>")
    if extra.get("facts"):
        people_card += ("<h2>From your notes, not yet recorded</h2><div class=\"card\"><ul>" + "".join(
            f'<li>{esc(f)} <span class="muted">· {esc(src)}#{esc(i)}</span></li>' for src, i, f in extra["facts"]) + "</ul></div>")

    sess_cards = []
    for s in reversed(sessions):
        audio = s.get("audio", "")
        links = []
        if audio:
            links.append(f'<a href="../{esc(audio)}">audio</a>')
        if s.get("transcript"):
            links.append(f'<a href="../{esc(s["transcript"])}">transcript</a>')
        segs = "".join(
            f'<li><code>{esc(g.get("start", ""))}</code> {esc(g.get("topic", ""))} '
            f'<span class="muted">{esc("–".join(str(x) for x in (g.get("years") or [])))}</span></li>'
            for g in s.get("segments") or [])
        teller = f' · told by {esc(names.get(s["_narrator"], s["_narrator"]))}' if several and s.get("_narrator") else ""
        sess_cards.append(
            f'<details class="sess"><summary><b>{esc(s.get("session", s["_file"]))}</b> '
            f'<span class="muted">{esc(s.get("recorded", ""))} · {esc(s.get("duration_min", "?"))} min{teller}</span></summary>'
            f'<p>{esc(s.get("summary", ""))}</p><ul class="segs">{segs}</ul><p class="links">{" · ".join(links)}</p></details>')

    hits = {y: v["hits"] for y, v in years.items() if v["hits"]}
    pics = {y: v["photos"] for y, v in years.items() if v["photos"]}
    unspoken, pic_people = photo_gaps
    photo_card = ""
    if photos:
        items = []
        if unspoken:
            items.append(f"<li><b>Photos, no conversation yet:</b> {esc(', '.join(ranges(unspoken)))}</li>")
        items += [f"<li><b>{esc(n)}</b> is in {c} photo(s) but hasn't come up</li>" for n, c in pic_people[:8]]
        photo_card = ("<h2>From the photos</h2><div class=\"card\"><ul>" + ("".join(items) or "<li class='muted'>Every photo year has been talked about.</li>")
                      + "</ul></div>")
    single = single_narrator_stages(outline, stage_stats)
    if single:
        corr = ("<h2>Told by only one narrator</h2><div class=\"card\"><ul>"
                + "".join(f"<li>{esc(label)}: only {esc(who)}</li>" for label, who in single) + "</ul></div>") + corr
    filt = ""
    if several:
        opts = "".join(f'<option value="{esc(i)}">{esc(n)}</option>' for i, n in names.items())
        filt = (f'<label class="filt">Told by <select id="teller"><option value="">everyone</option>{opts}</select></label>')
    byn = {y: v["by"] for y, v in years.items() if v["by"]}
    year_now = dt.date.today().year
    page = TEMPLATE.format(
        subject=esc(outline["subject"]), built=dt.date.today().isoformat(), n=len(sessions),
        hours=f"{total_min / 60:.1f}", pct=pct, y0=y0, y1=y1, timeline="".join(rows),
        stages="".join(stage_rows), gaps=gap_items, followups=fu_items, corrections=corr,
        sessions="".join(sess_cards) or "<p class='muted'>No session summaries yet.</p>",
        hits=json.dumps(hits).replace("</", "<\\/"), pics=json.dumps(pics).replace("</", "<\\/"),
        nphotos=len(photos), photocard=photo_card, peoplecard=people_card, year=year_now, filter=filt,
        byn=json.dumps(byn).replace("</", "<\\/"))
    (ROOT / "dashboard" / "index.html").write_text(page, encoding="utf-8")


TEMPLATE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{subject}'s Story Map</title>
<style>
:root{{--bg:#faf7f2;--fg:#2b2622;--muted:#8a7f75;--card:#fff;--line:#e8e1d7;
--d0:#ece6dc;--d1:#f3d9a4;--d2:#e2a25c;--d3:#b5612b;--accent:#b5612b}}
@media (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{--bg:#1d1a17;--fg:#eee6dc;--muted:#a3978a;--card:#27231f;--line:#3a342e;
--d0:#332e29;--d1:#6b5532;--d2:#a8703a;--d3:#e09a5b;--accent:#e09a5b}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 Georgia,"Iowan Old Style",serif}}
main{{max-width:980px;margin:0 auto;padding:28px 16px 40px}}
h1{{font-size:30px;margin:0 0 4px;font-weight:600}}h2{{font-size:19px;margin:28px 0 10px;font-weight:600}}
.muted{{color:var(--muted)}}.sub{{color:var(--muted);margin:0 0 18px;font-family:system-ui,sans-serif;font-size:13px}}
.stats{{display:flex;gap:10px;flex-wrap:wrap;font-family:system-ui,sans-serif}}
.stat{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 14px;min-width:120px}}
.stat b{{display:block;font-size:22px}}.stat span{{font-size:12px;color:var(--muted)}}
.grid{{display:grid;grid-template-columns:1fr 300px;gap:24px}}@media (max-width:820px){{.grid{{grid-template-columns:1fr}}}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px}}
.dec{{display:flex;align-items:center;gap:8px;margin:3px 0}}.declab{{width:48px;font:12px system-ui,sans-serif;color:var(--muted)}}
.cells{{display:grid;grid-template-columns:repeat(10,1fr);gap:3px;flex:1}}
.yr{{height:30px;border:0;border-radius:4px;font:11px system-ui,sans-serif;color:var(--fg);cursor:pointer;padding:0}}
.yr{{position:relative}}.yr span{{opacity:.55}}.pdot{{position:absolute;top:3px;right:3px;width:6px;height:6px;border-radius:50%;background:#3b7a8c}}.yr.out{{background:transparent}}.yr:focus-visible{{outline:2px solid var(--accent)}}
.d0{{background:var(--d0)}}.d1{{background:var(--d1)}}.d2{{background:var(--d2)}}.d3{{background:var(--d3);color:#fff}}
.legend{{display:flex;gap:12px;flex-wrap:wrap;font:12px system-ui,sans-serif;color:var(--muted);margin-top:10px}}
.legend i{{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:4px;vertical-align:-2px}}
#detail{{font:13px system-ui,sans-serif;margin-top:10px;min-height:20px}}
.stage{{padding:10px 0;border-top:1px solid var(--line)}}.stage:first-child{{border-top:0}}
.sthead{{display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap}}.stname{{font-weight:600}}
.stmeta{{font:12px system-ui,sans-serif;color:var(--muted)}}
.bar{{height:5px;background:var(--d0);border-radius:3px;margin:6px 0}}.bar i{{display:block;height:100%;background:var(--accent);border-radius:3px}}
.chips{{display:flex;flex-wrap:wrap;gap:4px}}.chip{{font:12px system-ui,sans-serif;padding:2px 8px;border-radius:999px}}
.chip.d0{{background:transparent;border:1px dashed var(--muted);color:var(--muted)}}.chip.extra{{font-style:italic}}
ul{{padding-left:18px;margin:6px 0}}li{{margin:4px 0}}
.sess{{border-top:1px solid var(--line);padding:8px 0}}.sess summary{{cursor:pointer}}.segs{{font:13px system-ui,sans-serif}}
.told{{font:12px system-ui,sans-serif;color:var(--muted);margin-top:4px}}
.filt{{display:block;font:13px system-ui,sans-serif;margin-bottom:8px}}.filt select{{font:inherit;color:inherit;background:var(--card);border:1px solid var(--line);border-radius:6px;padding:2px 6px}}
.links a{{color:var(--accent)}}footer{{margin-top:40px;font:11px system-ui,sans-serif;color:var(--muted)}}footer a{{color:var(--muted)}}
</style></head><body><main>
<h1>{subject}'s Story Map</h1>
<p class="sub">Which parts of this life we've talked about, from the session summaries. Built {built}.</p>
<div class="stats"><div class="stat"><b>{n}</b><span>sessions</span></div><div class="stat"><b>{hours}</b><span>hours recorded</span></div>
<div class="stat"><b>{pct}%</b><span>of years {y0}–{y1} told in some detail</span></div>
<div class="stat"><b>{nphotos}</b><span>photos</span></div></div>
<div class="grid"><div>
<h2>Year by year</h2><div class="card">{filter}{timeline}
<div class="legend"><span><i class="pdot" style="position:static;display:inline-block;margin-right:4px"></i>photos</span><span><i class="d0"></i>not yet</span><span><i class="d1"></i>mentioned</span><span><i class="d2"></i>some detail</span><span><i class="d3"></i>in depth</span></div>
<div id="detail" class="muted">Tap a year to see where it came up.</div></div>
<h2>Life stages</h2><div class="card">{stages}</div>
<p class="muted" style="font:12px system-ui,sans-serif">Dashed threads haven't come up yet. Italic ones came up but aren't in the outline.</p>
</div><aside>
<h2>Biggest gaps</h2><div class="card"><ul>{gaps}</ul><p class="muted" style="font:12px system-ui,sans-serif;margin:6px 0 0">Years with nothing, or only passing mentions.</p></div>
{peoplecard}
{photocard}
<h2>Follow up next time</h2><div class="card"><ul>{followups}</ul></div>
{corrections}
</aside></div>
<h2>Sessions</h2><div class="card">{sessions}</div>
<footer>Copyright, {year}, Michael A. Heroux. Dashboard code under the <a href="https://opensource.org/license/mit">MIT License</a>. Interview recordings, transcripts and summaries are private family material, not licensed for reuse.</footer>
</main>
<script>
const HITS={hits},PICS={pics},BYN={byn};const D={{1:"mentioned",2:"some detail",3:"in depth"}};
const T=document.getElementById('teller');let who='';
if(T)T.addEventListener('change',()=>{{who=T.value;document.querySelectorAll('.yr[data-y]').forEach(b=>{{
 const y=b.dataset.y,all=(HITS[y]||[]).reduce((m,x)=>Math.max(m,x.wide?Math.min(1,x.depth):x.depth),0),d=who?((BYN[y]||{{}})[who]||0):all;
 b.className=b.className.replace(/\\bd\\d\\b/,'d'+d);}});}});
document.querySelectorAll('.yr[data-y]').forEach(b=>b.addEventListener('click',()=>{{
 const y=b.dataset.y,h=(HITS[y]||[]).filter(x=>!who||x.by===who),ph=PICS[y]||[],el=document.getElementById('detail'),c=s=>String(s).replace(/[<&"]/g,'');
 let t='<b>'+y+'</b>: '+(h.length?h.map(x=>c(x.topic)+' ('+x.session+' @ '+x.start+(x.low?', year uncertain':'')+(x.wide?', spans many years':'')+')').join('; '):'not talked about yet.');
 if(ph.length)t+='<br>Photos: '+ph.map(p=>p.file?'<a href="../'+c(p.file)+'">'+c(p.caption)+'</a>':c(p.caption)).join(', ');
 el.innerHTML=t;
}}));
</script></body></html>
"""


def main():
    outline, sessions = load()
    years, stage_stats, gaps, follow_ups, corrections, unknown = analyze(outline, sessions)
    resolved = load_resolved()
    follow_ups, n1 = open_items(follow_ups, sessions, resolved)
    corrections, n2 = open_items(corrections, sessions, resolved)
    extra = {"people": people_without_story(outline, sessions), "facts": unrecorded_facts(), "resolved": n1 + n2}
    photos = load_photos()
    photo_gaps = add_photos(years, photos, sessions)
    (ROOT / "dashboard").mkdir(exist_ok=True)
    write_html(outline, sessions, years, stage_stats, gaps, follow_ups, corrections, photos, photo_gaps, extra)
    write_gaps_md(outline, sessions, years, stage_stats, gaps, follow_ups, corrections, photo_gaps, extra)
    if unknown:
        print(f"warning: summaries use stage ids not in life-outline.yaml: {', '.join(sorted(unknown))}", file=sys.stderr)
    print(f"built dashboard/index.html and dashboard/gaps.md from {len(sessions)} session(s)")


if __name__ == "__main__":
    main()

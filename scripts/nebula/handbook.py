#!/usr/bin/env python3
"""
The Orion handbook: what Nebula knows about Orion-X (#258).

One module builds the index and searches it. The ISO build runs `build`
(hook 0815-nebula-handbook.hook.chroot) over the User Guide baked into the
image; chat.py and toolchat.py call `search` / `excerpts` at question time; the
eval harness in tests/nebula-eval/ imports the same functions. Standard
library only.

  python3 handbook.py build  GUIDE.md INDEX.sqlite
  python3 handbook.py search INDEX.sqlite "question" [-k 3]
  python3 handbook.py check  INDEX.sqlite GUIDE.md     (exit 1 if stale)
  python3 handbook.py recall INDEX.sqlite QUESTIONS.json [-k 3]

Passages come from two sources inside docs/User_Guide.md:
  guide    the prose, cut at ## / ### headings and then near MAX_CHARS
  command  §17 Command Reference, ONE PASSAGE PER COMMAND: every line whose
           first word (after `sudo`) is the same program becomes one passage,
           headed with the reference group and enriched with the headings of
           the guide sections whose prose names that command in backticks.

@decision DEC-PHASE13-214
@title The Orion handbook: an FTS5 index of the User Guide, one passage per
  command, rebuilt by the ISO build, three passages per question
@status accepted
@rationale #258 / DEC-PHASE13-199. Measured 2026-12-07 on a prototype: every
  candidate model answered 0 of 30 User-Guide questions without the guide in
  front of it; Qwen3.5-2B answered 24 of 30 with it. Retrieval is SQLite FTS5
  BM25 (standard library, no embedding model, no extra RAM), heading weighted
  3x. The prototype missed two facts that live only in the Command Reference
  ("analyst toolbox" -> orionx-osint, "Settings drawer from a terminal" ->
  orionx-cockpit --settings), so the reference is indexed one command per
  passage and each command passage carries the headings of the sections that
  describe it. The index is a derived file: hook 0815 rebuilds it from the
  guide baked into the image on every build (journal_mode=DELETE, chmod 0444,
  opened read-only with mode=ro on the squashfs root), and it records the
  guide's SHA-256 in its meta table so tests/integration/test-iso-content-
  presence.sh fails if the shipped guide and the shipped index disagree.
  Passage budget k=3, capped at MAX_EXCERPT_CHARS: on the deck Qwen3.5-2B
  took 9.3 s median to its first word with k=2 (910 prompt tokens) and 14.1 s
  with k=3-4 (1317 tokens); k=3 keeps the fact in front of the model for the
  prototype's 28/30 recall while the char cap bounds the wait near the k=3
  measurement. The `--help` text of the orionx-* tools is NOT indexed yet:
  running every tool inside the chroot at build time was not proven safe
  (some reach for the network or root-only state); the Command Reference is
  the source until it is.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
import sqlite3
import sys
from pathlib import Path
from typing import Optional

try:  # imported as nebula.handbook
    from .helpers.paths import HANDBOOK_DB
except ImportError:  # run as a script (the ISO hook, tests/nebula-eval)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from helpers.paths import HANDBOOK_DB  # type: ignore[no-redef]

LOG = logging.getLogger("nebula.handbook")

SCHEMA_VERSION = "1"
MAX_CHARS = 1400            # target size of one guide passage
DEFAULT_K = 3               # passages put in front of the model (DEC-PHASE13-214)
MAX_EXCERPT_CHARS = 4200    # cap on all excerpt text together (3 x MAX_CHARS)
COMMAND_SECTION = "Command Reference"

STOP = set("""a an and are as at be but by can do does for from how i if in into is it its me my
of on or so that the their then there this to up was what when where which who why will with
you your have has had not no need want use using get should would could about deck orion
orionx orion-x""".split())


class HandbookUnavailable(RuntimeError):
    """The index is missing, unreadable or not an FTS5 handbook."""


# ---------------------------------------------------------------------------
# Building
# ---------------------------------------------------------------------------

def _split_long_lines(lines: list[str]) -> list[tuple[int, str]]:
    """Number the lines; cut single lines longer than MAX_CHARS between
    sentences (the guide has paragraphs of several thousand characters)."""
    numbered: list[tuple[int, str]] = []
    for n, line in enumerate(lines, 1):
        if len(line) > MAX_CHARS and not line.startswith("#"):
            part = ""
            for sent in re.split(r"(?<=[.!?]) +", line):
                if part and len(part) + len(sent) > MAX_CHARS:
                    numbered.append((n, part))
                    numbered.append((n, ""))
                    part = sent
                else:
                    part = (part + " " + sent) if part else sent
            numbered.append((n, part))
        else:
            numbered.append((n, line))
    return numbered


def guide_passages(text: str) -> list[dict]:
    """The prose passages: heading path 'H2 > H3', line span, body. Headings
    inside code fences are not headings. The Command Reference and the Table
    of Contents are left out (the former is indexed per command)."""
    h2 = h3 = ""
    buf: list[str] = []
    start: Optional[int] = None
    fence = False
    out: list[dict] = []
    size = 0

    def flush(end: int) -> None:
        nonlocal buf, start
        body = "\n".join(buf).strip()
        if body:
            out.append({"heading": (h2 + " > " + h3) if h3 else h2, "body": body,
                        "source": "guide", "first": start, "last": end})
        buf, start = [], None

    lines = text.split("\n")
    for n, line in _split_long_lines(lines):
        if line.lstrip().startswith("```"):
            fence = not fence
        m = None if fence else re.match(r"^(#{2,3}) +(.*)", line)
        if m:
            flush(n - 1)
            size = 0
            if len(m.group(1)) == 2:
                h2, h3 = m.group(2).strip(), ""
            else:
                h3 = m.group(2).strip()
            continue
        if start is None:
            if not line.strip():
                continue
            start = n
        buf.append(line)
        size += len(line) + 1
        if (size >= MAX_CHARS and not line.strip()) or size >= 2 * MAX_CHARS:
            flush(n)
            size = 0
    flush(len(lines))
    return [p for p in out if p["heading"] and p["heading"] != "Table of Contents"
            and not p["heading"].endswith("> " + COMMAND_SECTION)]


def _command_key(cmd: str) -> str:
    words = cmd.split()
    if words and words[0] == "sudo":
        words = words[1:]
    return words[0] if words else ""


def command_reference(text: str) -> tuple[str, list[dict]]:
    """Parse the Command Reference fence. Returns (heading, entries) where each
    entry is {key, group, line, cmd, note}."""
    lines = text.split("\n")
    h2 = ""
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("## "):
            h2 = line[3:].strip()
        if line.strip() == "### " + COMMAND_SECTION:
            break
        i += 1
    else:
        return "", []
    heading = h2 + " > " + COMMAND_SECTION
    while i < len(lines) and not lines[i].lstrip().startswith("```"):
        i += 1
    entries: list[dict] = []
    group = ""
    for n in range(i + 1, len(lines)):
        raw = lines[n]
        if raw.lstrip().startswith("```"):
            break
        if not raw.strip():
            continue
        if raw.startswith("#"):
            group = raw.lstrip("# ").strip()
            continue
        cmd, _, note = raw.partition("   #")
        if not _:
            cmd, _, note = raw.partition(" # ")
        cmd, note = cmd.strip(), note.strip()
        key = _command_key(cmd)
        if key:
            entries.append({"key": key, "group": group, "line": n + 1, "cmd": cmd, "note": note})
    return heading, entries


SENTENCE_CHARS = 320        # one guide sentence quoted in a command passage
DESCRIBED_CHARS = 1000      # all quoted sentences of one command passage


def _describing_sentences(prose: list[dict], key: str) -> list[tuple[str, str]]:
    """(heading, sentence) for each guide sentence that names *key* in
    backticks, in guide order, within DESCRIBED_CHARS."""
    pat = re.compile(r"`(?:sudo )?" + re.escape(key) + r"(?:[ `]|$)")
    out: list[tuple[str, str]] = []
    used = 0
    for p in prose:
        for sent in re.split(r"(?<=[.!?])\s+|\n", p["body"]):
            if not pat.search(sent):
                continue
            sent = sent.strip()
            if len(sent) > SENTENCE_CHARS:
                sent = sent[:SENTENCE_CHARS].rsplit(" ", 1)[0] + " ..."
            if used + len(sent) > DESCRIBED_CHARS:
                return out
            out.append((p["heading"], sent))
            used += len(sent)
    return out


def command_passages(text: str, prose: list[dict]) -> list[dict]:
    """ONE PASSAGE PER COMMAND from the Command Reference, each carrying the
    guide sentences that describe the command and the sections they sit in
    (so an operator's wording that only the section heading uses, such as
    "analyst toolbox", still finds the command)."""
    heading, entries = command_reference(text)
    by_key: dict[str, list[dict]] = {}
    for e in entries:
        by_key.setdefault(e["key"], []).append(e)
    out: list[dict] = []
    for key, rows in by_key.items():
        group = rows[0]["group"]
        body_lines = [f"Command: {key}"]
        for r in rows:
            body_lines.append(f"{r['cmd']}    # {r['note']}" if r["note"] else r["cmd"])
        described = _describing_sentences(prose, key)
        sections: list[str] = []
        for sec, _sent in described:
            if sec not in sections:
                sections.append(sec)
        if described:
            body_lines.append("From the guide:")
            body_lines.extend(f"- {sent}" for _sec, sent in described)
        title = f"{heading} > {group} > {key}"
        if sections:
            title += " (see " + "; ".join(s.split(" > ")[-1] for s in sections[:3]) + ")"
        out.append({"heading": title, "body": "\n".join(body_lines),
                    "source": "command", "first": rows[0]["line"], "last": rows[-1]["line"]})
    return out


def passages(text: str) -> list[dict]:
    prose = guide_passages(text)
    return prose + command_passages(text, prose)


def build(guide: str | Path, index: str | Path) -> dict:
    """Build *index* from *guide*, atomically (temp file + rename). Returns the
    meta it recorded."""
    guide, index = Path(guide), Path(index)
    raw = guide.read_bytes()
    text = raw.decode("utf-8")
    rows = passages(text)
    if not rows:
        raise ValueError(f"{guide}: no passages")
    meta = {
        "schema": SCHEMA_VERSION,
        "guide_sha256": hashlib.sha256(raw).hexdigest(),
        "passages": str(len(rows)),
        "command_passages": str(sum(1 for r in rows if r["source"] == "command")),
        "chars": str(sum(len(r["body"]) for r in rows)),
    }
    tmp = index.with_name(index.name + ".tmp")
    if tmp.exists():
        tmp.unlink()
    db = sqlite3.connect(str(tmp))
    try:
        db.execute("PRAGMA journal_mode=DELETE")
        db.execute("CREATE VIRTUAL TABLE passages USING fts5(heading, body, source UNINDEXED, "
                   "first UNINDEXED, last UNINDEXED, tokenize='porter unicode61')")
        db.executemany("INSERT INTO passages VALUES (?,?,?,?,?)",
                       [(r["heading"], r["body"], r["source"], r["first"], r["last"]) for r in rows])
        db.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        db.executemany("INSERT INTO meta VALUES (?,?)", sorted(meta.items()))
        db.commit()
    finally:
        db.close()
    os.replace(tmp, index)
    return meta


# ---------------------------------------------------------------------------
# Reading (on the deck: read-only, the root is squashfs)
# ---------------------------------------------------------------------------

def _open_ro(index: str | Path) -> sqlite3.Connection:
    p = Path(index)
    if not p.is_file():
        raise HandbookUnavailable(f"handbook index not found: {p}")
    try:
        return sqlite3.connect(p.resolve().as_uri() + "?mode=ro", uri=True)
    except sqlite3.Error as exc:
        raise HandbookUnavailable(f"handbook index unreadable: {p}: {exc}") from exc


def read_meta(index: str | Path) -> dict[str, str]:
    db = _open_ro(index)
    try:
        return dict(db.execute("SELECT key, value FROM meta"))
    except sqlite3.Error as exc:
        raise HandbookUnavailable(f"handbook meta unreadable: {index}: {exc}") from exc
    finally:
        db.close()


def is_current(index: str | Path, guide: str | Path) -> bool:
    """True when *index* was built from exactly this *guide*."""
    want = hashlib.sha256(Path(guide).read_bytes()).hexdigest()
    return read_meta(index).get("guide_sha256") == want


def match_expr(question: str) -> str:
    words = [w for w in re.findall(r"[A-Za-z0-9]+", question.lower()) if w not in STOP and len(w) > 1]
    out: list[str] = []
    for w in words:
        if f'"{w}"' not in out:
            out.append(f'"{w}"')
    return " OR ".join(out)


def search(question: str, k: int = DEFAULT_K, index: str | Path = HANDBOOK_DB) -> list[dict]:
    """Top *k* passages for *question* by BM25 (heading weighted 3x).
    Raises HandbookUnavailable when the index cannot be used."""
    expr = match_expr(question)
    if not expr:
        return []
    db = _open_ro(index)
    try:
        cur = db.execute("SELECT heading, body, source, first, last, bm25(passages, 3.0, 1.0) AS score "
                         "FROM passages WHERE passages MATCH ? ORDER BY score LIMIT ?", (expr, k))
        return [{"heading": h, "body": b, "source": s, "first": int(a), "last": int(z), "score": sc}
                for h, b, s, a, z, sc in cur]
    except sqlite3.Error as exc:
        raise HandbookUnavailable(f"handbook search failed: {index}: {exc}") from exc
    finally:
        db.close()


def format_excerpts(hits: list[dict], max_chars: int = MAX_EXCERPT_CHARS) -> str:
    """The excerpt block put before the question; at most *max_chars* of
    passage text (the first passage is cut rather than dropped)."""
    parts: list[str] = []
    used = 0
    for n, hit in enumerate(hits, 1):
        body = hit["body"]
        room = max_chars - used
        if room <= 0:
            break
        if len(body) > room:
            if parts:
                break
            body = body[:room]
        parts.append(f"[{n}] {hit['heading']}\n{body}")
        used += len(body)
    return "\n\n".join(parts)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _recall(index: str, questions: str, k: int) -> int:
    with open(questions, encoding="utf-8") as fh:
        qs = [q for q in json.load(fh)["questions"] if q.get("must")]
    got = 0
    for q in qs:
        text = "\n".join(h["heading"] + "\n" + h["body"] for h in search(q["question"], k, index))
        ok = all(re.search(m, text, re.I | re.S) for m in q["must"])
        got += ok
        if not ok:
            print(f"MISS {q['id']}: {q['question'][:90]}")
    print(f"recall@{k}: fact text retrieved for {got} of {len(qs)}")
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("guide")
    b.add_argument("index")
    s = sub.add_parser("search")
    s.add_argument("index")
    s.add_argument("question")
    s.add_argument("-k", type=int, default=DEFAULT_K)
    c = sub.add_parser("check")
    c.add_argument("index")
    c.add_argument("guide")
    r = sub.add_parser("recall")
    r.add_argument("index")
    r.add_argument("questions")
    r.add_argument("-k", type=int, default=DEFAULT_K)
    a = ap.parse_args(argv)
    if a.cmd == "build":
        meta = build(a.guide, a.index)
        print(f"handbook: {meta['passages']} passages ({meta['command_passages']} commands), "
              f"{meta['chars']} characters, guide sha256 {meta['guide_sha256'][:12]}")
        return 0
    if a.cmd == "search":
        for hit in search(a.question, a.k, a.index):
            print(f"{hit['score']:7.2f}  {hit['source']:7s} lines {hit['first']}-{hit['last']}  {hit['heading']}")
        return 0
    if a.cmd == "check":
        ok = is_current(a.index, a.guide)
        print("handbook: current" if ok else "handbook: STALE (built from a different guide)")
        return 0 if ok else 1
    return _recall(a.index, a.questions, a.k)


if __name__ == "__main__":
    sys.exit(main())

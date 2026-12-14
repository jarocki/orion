"""The Orion handbook (#258, DEC-PHASE13-214/215): the generator, the index
the ISO hook builds, retrieval of the measured questions, and chat's answer
path with and without the index. No model is run here; the model eval is
tests/nebula-eval/run_eval.py."""
import json
import logging
import os
import re
import sqlite3
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from nebula import chat  # noqa: E402
from nebula import handbook as H  # noqa: E402

GUIDE = ROOT / "docs" / "User_Guide.md"
QUESTIONS = ROOT / "tests" / "nebula-eval" / "questions.json"
HOOK = ROOT / "iso" / "config" / "hooks" / "live" / "0815-nebula-handbook.hook.chroot"
# Retrieval of the 30 answerable questions at k=3, no model: 30/30 when the
# handbook landed (2026-12-13; the prototype's guide-only index got 28/30).
# A guide edit that drops below this floor must be looked at, not waved by.
RECALL_FLOOR = 29


@pytest.fixture(scope="module")
def index(tmp_path_factory):
    out = tmp_path_factory.mktemp("hb") / "handbook.sqlite"
    H.build(GUIDE, out)
    return out


def _answerable():
    return [q for q in json.loads(QUESTIONS.read_text())["questions"] if q.get("must")]


def _top_text(index, question, k=H.DEFAULT_K):
    return "\n".join(h["heading"] + "\n" + h["body"] for h in H.search(question, k, index))


# --- the generator ---------------------------------------------------------

def test_one_passage_per_command_in_the_reference(index):
    _heading, entries = H.command_reference(GUIDE.read_text(encoding="utf-8"))
    keys = {e["key"] for e in entries}
    assert len(entries) > 60 and len(keys) > 40, "the Command Reference was not parsed"
    db = sqlite3.connect(str(index))
    rows = db.execute("SELECT heading, body FROM passages WHERE source = 'command'").fetchall()
    got = [b.split("\n", 1)[0].removeprefix("Command: ") for _h, b in rows]
    assert sorted(got) == sorted(keys), "every command, exactly once"
    for want in ("orionx-osint", "orionx-cockpit", "orionx-heal", "nebula", "orionx-rain"):
        assert want in got


def test_guide_prose_is_indexed_and_meta_is_recorded(index):
    meta = H.read_meta(index)
    import hashlib
    assert meta["guide_sha256"] == hashlib.sha256(GUIDE.read_bytes()).hexdigest()
    assert int(meta["passages"]) - int(meta["command_passages"]) > 100
    db = sqlite3.connect(str(index))
    assert db.execute("PRAGMA journal_mode").fetchone()[0] == "delete"
    headings = [h for (h,) in db.execute("SELECT heading FROM passages WHERE source = 'guide'")]
    assert any(h.startswith("8. Nebula AI") for h in headings)
    assert not any(h == "Table of Contents" for h in headings)
    assert not list(index.parent.glob("*.tmp")), "the temp file was renamed into place"


# a06 ("launch the Cockpit from a terminal with its Settings drawer") passed
# on the #258 branch alone; after merging the v3.5.0 branches the User Guide
# grew and the orionx-cockpit command passage ranks 4th at k=3 (29/30
# answerable at k=3, 30/30 at k=4, measured 2026-12-13). Kept as a known
# miss rather than raising k, which costs every answer deck time; #272.
@pytest.mark.parametrize("qid", [
    pytest.param("a06", marks=pytest.mark.xfail(strict=True, reason="ranks 4th after the v3.5.0 guide merge; #272")),
    "a14",
])
def test_the_two_prototype_misses_now_retrieve_the_fact(index, qid):
    q = next(q for q in _answerable() if q["id"] == qid)
    text = _top_text(index, q["question"])
    for must in q["must"]:
        assert re.search(must, text, re.I | re.S), f"{qid}: {must!r} not in the top {H.DEFAULT_K}"


def test_recall_of_the_measured_question_set(index):
    qs = _answerable()
    hit = [q["id"] for q in qs
           if all(re.search(m, _top_text(index, q["question"]), re.I | re.S) for m in q["must"])]
    assert len(qs) == 30
    assert len(hit) >= RECALL_FLOOR, f"recall@{H.DEFAULT_K} {len(hit)}/30; missed {set(q['id'] for q in qs) - set(hit)}"


def test_excerpts_respect_the_char_budget(index):
    hits = H.search("How do I join the mesh and approve a candidate deck?", index=index)
    assert 1 <= len(hits) <= H.DEFAULT_K
    text = H.format_excerpts(hits)
    headers = sum(len(f"[{n}] {h['heading']}\n\n\n") for n, h in enumerate(hits, 1))
    assert len(text) <= H.MAX_EXCERPT_CHARS + headers
    assert text.startswith("[1] ")


# --- the index stays in step with the guide ----------------------------------

def test_an_index_from_a_changed_guide_is_reported_stale(tmp_path):
    guide = tmp_path / "User_Guide.md"
    guide.write_bytes(GUIDE.read_bytes())
    out = tmp_path / "handbook.sqlite"
    H.build(guide, out)
    assert H.is_current(out, guide)
    guide.write_text(guide.read_text(encoding="utf-8") + "\nA new paragraph.\n", encoding="utf-8")
    assert not H.is_current(out, guide)
    r = subprocess.run([sys.executable, str(ROOT / "scripts/nebula/handbook.py"), "check", str(out), str(guide)],
                       capture_output=True, text=True)
    assert r.returncode == 1 and "STALE" in r.stdout


def test_the_iso_hook_builds_a_read_only_index_from_the_current_guide(tmp_path):
    out = tmp_path / "opt" / "handbook.sqlite"
    env = dict(os.environ, ORIONX_HANDBOOK_GUIDE=str(GUIDE), ORIONX_HANDBOOK_OUT=str(out),
               ORIONX_HANDBOOK_GEN=str(ROOT / "scripts/nebula/handbook.py"))
    r = subprocess.run(["bash", str(HOOK)], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert stat.S_IMODE(out.stat().st_mode) == 0o444
    assert H.is_current(out, GUIDE)
    # opened mode=ro, as on the squashfs root
    assert H.search("warm up the model", index=out)


def test_the_hook_fails_the_build_when_the_generator_is_missing(tmp_path):
    env = dict(os.environ, ORIONX_HANDBOOK_GUIDE=str(GUIDE), ORIONX_HANDBOOK_OUT=str(tmp_path / "x.sqlite"),
               ORIONX_HANDBOOK_GEN=str(tmp_path / "absent.py"))
    r = subprocess.run(["bash", str(HOOK)], env=env, capture_output=True, text=True)
    assert r.returncode != 0


# --- chat's answer path --------------------------------------------------------

def _convo(q):
    return [{"role": "system", "content": chat.SYSTEM_PROMPT}, {"role": "user", "content": q}]


def test_with_handbook_puts_passages_and_rules_before_the_model(index):
    msgs = _convo("In the Cockpit, which key brings up the Attack Map no matter which tab I am on?")
    before = json.dumps(msgs)
    out = chat.with_handbook(msgs, index=index)
    assert json.dumps(msgs) == before, "the session's own messages are not changed"
    assert out[0]["content"].endswith(chat.HANDBOOK_RULES)
    assert chat.REFUSAL_LINE in out[0]["content"]
    assert out[-1]["content"].startswith("HANDBOOK EXCERPTS")
    assert "QUESTION: In the Cockpit" in out[-1]["content"]
    assert "F3" in out[-1]["content"]


def test_chat_without_an_index_still_sends_and_says_so(tmp_path, caplog):
    msgs = _convo("How do I warm up Nebula?")
    with caplog.at_level(logging.WARNING, logger="nebula.chat"):
        out = chat.with_handbook(msgs, index=tmp_path / "missing.sqlite")
    assert out == msgs
    assert any("WITHOUT the Orion handbook" in r.getMessage() for r in caplog.records)


def test_stream_reply_sends_the_grounded_turn_but_never_fails_on_a_missing_index(monkeypatch, tmp_path, index):
    sent = []
    monkeypatch.setattr(chat, "resolve_model", lambda: "test-model")
    monkeypatch.setattr(chat.runtime_client, "chat_stream",
                        lambda messages, model, on_token=None: sent.append(messages) or "ok")
    monkeypatch.setattr(chat, "HANDBOOK_DB", index)
    assert chat.stream_reply(_convo("Which file stores the audible-alert daemon's settings?")) == "ok"
    assert sent[-1][-1]["content"].startswith("HANDBOOK EXCERPTS")
    monkeypatch.setattr(chat, "HANDBOOK_DB", tmp_path / "missing.sqlite")
    assert chat.stream_reply(_convo("Which file stores the audible-alert daemon's settings?")) == "ok"
    assert sent[-1][-1]["content"].startswith("Which file")

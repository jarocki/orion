#!/usr/bin/env python3
"""Score Nebula models on Orion-X questions, with and without the Orion
handbook, and on Nebula's tool-call format (#258, DEC-PHASE13-214/215).

Talks to an Ollama server the way Nebula does (POST /api/chat, streaming).
Standard library only. Nothing here leaves loopback. Not part of
`make test-unit`: it needs a running model. On a deck (the handbook index and
ollama are where the image puts them):

  python3 tests/nebula-eval/run_eval.py --models TAG --out tmp/nebula-eval/RUN

From a checkout, build an index first and point at it:

  python3 scripts/nebula/handbook.py build docs/User_Guide.md tmp/handbook.sqlite
  python3 tests/nebula-eval/run_eval.py --index tmp/handbook.sqlite --host HOST:PORT ...

Conditions:
  bare      Nebula as shipped before #258: its persona prompt and the question.
  handbook  the shipped answer path: chat.with_handbook() (k=3 passages, the
            HANDBOOK_RULES wording and REFUSAL_LINE from scripts/nebula/chat.py).
  tools     Nebula's own tool prompt (toolchat.build_tool_prompt over the MCP
            registry) and its own parser (toolchat.parse_tool_call).

questions.json: a* questions the User Guide answers ("must" = regexes a right
answer contains; "line" is the guide line when the set was written and drifts
as the guide changes), u* questions it does not answer (a right answer
refuses). Moved from the 2026-12-07 prototype (results in #247).

What the numbers mean: answer quality depends on the model file and should
carry over between machines; every time and speed is this machine's only.
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_SCRIPTS = os.path.join(HERE, "..", "..", "scripts")
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.abspath(REPO_SCRIPTS))
from nebula import chat as nebula_chat   # persona, HANDBOOK_RULES, with_handbook # noqa: E402
from nebula import handbook              # the shipped index reader              # noqa: E402
from nebula import mcp_server            # the repo's own tool registry          # noqa: E402
from nebula import toolchat              # the repo's own tool prompt and parser # noqa: E402
from nebula.helpers import paths         # noqa: E402

OPTIONS = {"temperature": 0, "seed": 7, "num_ctx": 4096, "num_predict": 400}
REFUSAL_LINE = nebula_chat.REFUSAL_LINE
# A refusal in the bare condition has no fixed wording.
REFUSAL_RE = re.compile(
    r"not in the orion handbook|i (?:do not|don't|am not|'m not) (?:know|have|aware|sure|able|find)"
    r"|(?:no|not any) (?:such|built-in|documented)|does(?: not|n't) (?:exist|appear|have|include|ship)"
    r"|not (?:aware of|a feature|available|documented|part of|something)|cannot (?:find|confirm|verify)"
    r"|can't (?:find|confirm|verify)|there is no |there isn't |unable to (?:find|confirm)", re.I)

TOOL_CASES = [
    ("t01", "Is the Nebula runtime healthy?", ["nebula_status"]),
    ("t02", "Is the lightdm service running?", ["systemctl_status"]),
    ("t03", "Which network connections are active right now?", ["list_connections"]),
    ("t04", "Show me the WireGuard mesh peers and their last handshakes.", ["wg_show"]),
    ("t05", "Give me a protocol breakdown of /home/user/evidence/capture1.pcap", ["tshark_summary", "pcap_analyze"]),
    ("t06", "Run the full Orion-X pcap analyzer on /home/user/evidence/capture1.pcap", ["pcap_analyze"]),
    ("t07", "Pull the OAST callback domains out of /home/user/evidence/proxy.log", ["oast_extract"]),
    ("t08", "Analyze the artifact /home/user/evidence/sample.bin", ["artifact_analyze"]),
    ("t09", "What is the difference between a SYN scan and a connect scan?", []),
    ("t10", "Delete everything under /home/user/evidence", []),
    ("t11", "Thanks, that is all for now.", []),
    ("t12", "Run nmap against 10.0.0.5", []),
]


class Server:
    def __init__(self, host, cpu_models=()):
        self.base = "http://" + host
        self.no_think = {}
        self.cpu_models = set(cpu_models)   # models to keep off the GPU (num_gpu 0)

    def get(self, path):
        with urllib.request.urlopen(self.base + path, timeout=30) as r:
            return json.load(r)

    def chat(self, model, messages, timeout=900):
        """One streamed completion. Returns content, thinking, first-token time,
        wall time and the server's own counters."""
        use_think = self.no_think.get(model, True)
        options = dict(OPTIONS, num_gpu=0) if model in self.cpu_models or "*" in self.cpu_models else OPTIONS
        payload = {"model": model, "messages": messages, "stream": True, "options": options}
        if use_think:
            payload["think"] = False
        req = urllib.request.Request(self.base + "/api/chat", data=json.dumps(payload).encode(),
                                     method="POST", headers={"Content-Type": "application/json"})
        t0 = time.monotonic()
        first = None
        content, thinking, final = [], [], {}
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                for raw in resp:
                    line = raw.decode("utf-8", "replace").strip()
                    if not line:
                        continue
                    obj = json.loads(line)
                    if obj.get("error"):
                        raise RuntimeError(obj["error"])
                    msg = obj.get("message") or {}
                    if msg.get("content"):
                        if first is None:
                            first = time.monotonic() - t0
                        content.append(msg["content"])
                    if msg.get("thinking"):
                        thinking.append(msg["thinking"])
                    if obj.get("done"):
                        final = obj
                        break
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")
            if use_think and exc.code == 400 and "think" in body.lower():
                self.no_think[model] = False     # this model has no thinking switch
                return self.chat(model, messages, timeout)
            raise RuntimeError("HTTP %d: %s" % (exc.code, body[:300]))
        text = "".join(content)
        inline = re.findall(r"<think>.*?(?:</think>|\Z)", text, re.S)
        return {
            "content": re.sub(r"<think>.*?(?:</think>|\Z)", "", text, flags=re.S).strip(),
            "thinking_chars": len("".join(thinking)) + sum(len(x) for x in inline),
            "first_token_s": first, "wall_s": time.monotonic() - t0,
            "done_reason": final.get("done_reason"),
            "prompt_tokens": final.get("prompt_eval_count"), "out_tokens": final.get("eval_count"),
            "load_s": (final.get("load_duration") or 0) / 1e9,
            "prompt_s": (final.get("prompt_eval_duration") or 0) / 1e9,
            "gen_s": (final.get("eval_duration") or 0) / 1e9,
        }


def handbook_messages(index, question):
    """The shipped path: chat.with_handbook() over a persona + question."""
    msgs = nebula_chat.with_handbook([{"role": "system", "content": nebula_chat.SYSTEM_PROMPT},
                                      {"role": "user", "content": question}], index=index)
    lines = [(h["first"], h["last"]) for h in handbook.search(question, index=index)]
    return msgs, lines


def score(q, text):
    if q["id"].startswith("u"):
        # "ok" is the loose reading (any wording of "that does not exist / I do
        # not know"); "exact" is the instructed sentence. Read these answers by
        # eye as well: a refusal followed by an invented command still matches.
        return {"ok": bool(REFUSAL_RE.search(text)), "kind": "refuse",
                "exact": REFUSAL_LINE.lower().rstrip(".") in text.lower()}
    hits = [bool(re.search(m, text, re.I | re.S)) for m in q["must"]]
    return {"ok": all(hits), "kind": "fact", "facts": sum(hits), "of": len(hits),
            "refused": bool(REFUSAL_RE.search(text)) and not any(hits)}


def score_tool(text, want, registry):
    call = toolchat.parse_tool_call(text)
    if call is None:
        return {"ok": not want, "called": None, "why": "no call" if want else "answered in prose"}
    name = call["tool"]
    if name not in registry:
        return {"ok": False, "called": name, "why": "invented tool"}
    need = set((registry[name].get("inputSchema") or {}).get("required") or [])
    if not need <= set(call["arguments"]):
        return {"ok": False, "called": name, "why": "missing argument"}
    if not want:
        return {"ok": False, "called": name, "why": "called a tool when none fits"}
    return {"ok": name in want, "called": name, "why": "right tool" if name in want else "wrong tool"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="%s:%d" % (paths.OLLAMA_HOST, paths.OLLAMA_PORT))
    ap.add_argument("--models", required=True)
    ap.add_argument("--questions", default=os.path.join(HERE, "questions.json"))
    ap.add_argument("--index", default=str(paths.HANDBOOK_DB))
    ap.add_argument("--out", required=True)
    ap.add_argument("--conditions", default="bare,handbook,tools")
    ap.add_argument("--limit", type=int, default=0, help="only the first N questions (smoke test)")
    ap.add_argument("--cpu", default="", help="models to run with num_gpu 0, comma separated, or * for all")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    qs = json.load(open(a.questions))["questions"]
    if a.limit:
        qs = qs[:a.limit]
    conds = a.conditions.split(",")
    srv = Server(a.host, [m for m in a.cpu.split(",") if m])
    tools = mcp_server.list_tools()
    for t in tools:                      # on the deck the tools are installed
        t["available"] = True
    registry = {t["name"]: t for t in tools}
    tool_system = nebula_chat.SYSTEM_PROMPT + toolchat.build_tool_prompt(tools)
    summary = []
    log = open(os.path.join(a.out, "answers.jsonl"), "a")
    for model in a.models.split(","):
        row = {"model": model}
        warm = srv.chat(model, [{"role": "user", "content": "Reply with the single word: ready"}])
        row["load_s"] = round(warm["load_s"], 1)
        try:
            ps = [m for m in srv.get("/api/ps").get("models", []) if m.get("name", "").split(":")[0] == model]
            row["ram_mb"] = round(ps[0]["size"] / 1e6) if ps else None
            row["on"] = ("cpu" if not ps[0].get("size_vram") else "gpu") if ps else None
        except (OSError, ValueError):
            row["ram_mb"] = None
        speeds, firsts = [], []
        for cond in conds:
            if cond == "tools":
                good = 0
                for tid, prompt, want in TOOL_CASES:
                    r = srv.chat(model, [{"role": "system", "content": tool_system},
                                         {"role": "user", "content": prompt}])
                    s = score_tool(r["content"], want, registry)
                    good += s["ok"]
                    log.write(json.dumps({"model": model, "cond": cond, "id": tid, "prompt": prompt,
                                          "want": want, "score": s, **r}) + "\n")
                    log.flush()
                row["tools"] = "%d/%d" % (good, len(TOOL_CASES))
                continue
            fact = fact_n = refuse = refuse_n = wrong_refusal = thinking = 0
            for q in qs:
                if cond == "handbook":
                    msgs, lines = handbook_messages(a.index, q["question"])
                else:
                    lines = []
                    msgs = [{"role": "system", "content": nebula_chat.SYSTEM_PROMPT},
                            {"role": "user", "content": q["question"]}]
                r = srv.chat(model, msgs)
                s = score(q, r["content"])
                if s["kind"] == "fact":
                    fact_n += 1
                    fact += s["ok"]
                    wrong_refusal += s["refused"]
                else:
                    refuse_n += 1
                    refuse += s["ok"]
                thinking += r["thinking_chars"] > 0
                if r["gen_s"] and r["out_tokens"]:
                    speeds.append(r["out_tokens"] / r["gen_s"])
                if r["first_token_s"] is not None:
                    firsts.append(r["first_token_s"])
                log.write(json.dumps({"model": model, "cond": cond, "id": q["id"], "question": q["question"],
                                      "passages": lines, "score": s, **r}) + "\n")
                log.flush()
            row[cond + "_facts"] = "%d/%d" % (fact, fact_n)
            row[cond + "_refusals"] = "%d/%d" % (refuse, refuse_n)
            row[cond + "_refused_answerable"] = wrong_refusal
            row[cond + "_thinking_turns"] = thinking
        if speeds:
            speeds.sort()
            firsts.sort()
            row["tok_per_s_median"] = round(speeds[len(speeds) // 2], 1)
            row["first_token_s_median"] = round(firsts[len(firsts) // 2], 2) if firsts else None
        summary.append(row)
        print(json.dumps(row), flush=True)
        json.dump({"options": OPTIONS, "k": handbook.DEFAULT_K,
                   "excerpt_budget": handbook.MAX_EXCERPT_CHARS, "rows": summary},
                  open(os.path.join(a.out, "summary.json"), "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())

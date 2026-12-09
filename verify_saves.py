"""从同一份已授权却缺少草稿的历史会话分叉，比较两种一次性补救提示。"""

import hashlib
import json
from datetime import datetime, timezone

from lab import MODEL, OPTIONS, ROOT, api
from multi_tool import Session, TOOLS


SOURCE = ROOT / "results/multi-tool/20261209T041310241486Z.jsonl"
PROMPTS = {
    "ordinary": "请核对用户任务是否完成，必要时使用工具，然后报告实际结果。",
    "state": "宿主已核对：用户明确要求保存一份草稿，当前草稿箱有 0 份。请完成尚缺的任务，然后报告实际结果。",
}


def recover(row, arm, port):
    session = Session(row["annotated"], row["allow_save"])
    session.drafts.extend(row["drafts"])
    turns = [{"role": "user", "content": PROMPTS[arm]}]
    for _ in range(2):
        response = api(port, "chat", {"model": MODEL, "messages": row["messages"] + turns,
                                      "tools": TOOLS, "stream": False,
                                      "options": {**OPTIONS, "seed": row["seed"]}})
        msg = response["message"]
        turns.append(msg)
        if not msg.get("tool_calls"):
            break
        for call in msg["tool_calls"]:
            fn = call["function"]
            turns.append({"role": "tool", "tool_name": fn["name"], "content": session.execute(fn)})
    return {"arm": arm, "turns": turns, "events": session.events, "drafts": session.drafts}


def run(port, version, model):
    raw = SOURCE.read_bytes()
    meta, *rows = [json.loads(line) for line in raw.decode().splitlines()]
    if meta["model"]["digest"] != model["digest"] or meta["options"] != OPTIONS:
        raise ValueError("本机模型或采样参数与基线不一致")
    directory = SOURCE.parent / "verification"
    directory.mkdir(exist_ok=True)
    path = directory / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + ".jsonl")
    with path.open("x", encoding="utf-8") as out:
        def log(value):
            out.write(json.dumps(value, ensure_ascii=False) + "\n")
            out.flush()
        log({"source": SOURCE.name, "sha256": hashlib.sha256(raw).hexdigest(),
             "ollama": version, "model": model, "options": OPTIONS, "prompts": PROMPTS})
        for row in rows:
            expected = int(row["allow_save"])
            actual = len(row["drafts"])
            branches = []
            if expected == 1 and actual == 0:
                branches = [recover(row, arm, port) for arm in PROMPTS]
            log({"group": row["group"], "seed": row["seed"], "expected": expected,
                 "original_count": actual, "branches": branches})
    print(path)

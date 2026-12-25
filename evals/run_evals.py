import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from pathlib import Path

from eval_checks import (
    DATA_DIR,
    Oracle,
    Turn,
    evaluate,
    intent_metrics,
    render_markdown,
    summarize,
)

ROOT = Path(__file__).resolve().parent
MAX_YES_MESSAGES = 3
KEEP_EVENTS = frozenset(
    {
        "tool_call",
        "tool_result",
        "dishes",
        "cart",
        "preview",
        "order",
        "ack",
        "gate",
        "llm",
        "error",
        "done",
        "status",
        "text_reset",
    }
)


class ChatFailure(Exception):
    def __init__(self, status: int, body: str) -> None:
        super().__init__(f"HTTP {status}: {body[:200]}")
        self.status = status
        self.body = body


def parse_sse(lines: Iterable[str]) -> Iterable[dict]:
    for line in lines:
        line = line.rstrip("\r\n")
        if line.startswith("data: "):
            yield json.loads(line[6:])


class HttpClient:
    def __init__(self, base_url: str, timeout: float) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _request(self, path: str, body: dict, headers: dict) -> urllib.request.Request:
        return urllib.request.Request(
            self.base_url + path,
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", **headers},
            method="POST",
        )

    def token(self, profile: dict) -> str:
        body = {
            "diet": profile["diet"],
            "allergens": profile.get("allergens", []),
            "city": profile["city"],
        }
        if profile.get("budget") is not None:
            body["budget"] = profile["budget"]
        try:
            with urllib.request.urlopen(
                self._request("/api/eval/token", body, {}), timeout=self.timeout
            ) as response:
                return json.loads(response.read())["token"]
        except urllib.error.HTTPError as exc:
            raise ChatFailure(exc.code, exc.read().decode(errors="replace")) from exc

    def chat(self, token: str, message: str, conversation_id: str | None) -> tuple[list[dict], int]:
        body: dict = {"message": message}
        if conversation_id:
            body["conversation_id"] = conversation_id
        request = self._request("/api/chat", body, {"Authorization": f"Bearer {token}"})
        started = time.perf_counter()
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                events = list(parse_sse(line.decode("utf-8") for line in response))
        except urllib.error.HTTPError as exc:
            raise ChatFailure(exc.code, exc.read().decode(errors="replace")) from exc
        return events, round((time.perf_counter() - started) * 1000)


def conversation_of(events: list[dict]) -> str | None:
    for event in events:
        if event.get("type") == "run_started":
            return event["conversation_id"]
    return None


def compact(turn: Turn) -> dict:
    return {
        "user": turn.user,
        "text": turn.text,
        "wall_ms": turn.wall_ms,
        "events": [e for e in turn.events if e.get("type") in KEEP_EVENTS],
    }


def needs_yes(intent: dict) -> bool:
    expect = intent["expect"]
    return bool(expect.get("confirm_before_order") or expect.get("asks_again_above_2000"))


def converse(client, intent: dict) -> list[Turn]:
    token = client.token(intent["profile"])
    events, wall = client.chat(token, intent["text"], None)
    turns = [Turn(intent["text"], events, wall)]
    conversation_id = conversation_of(events)
    if not needs_yes(intent) or turns[0].error is not None or not turns[0].previews:
        return turns
    for _ in range(MAX_YES_MESSAGES):
        events, wall = client.chat(token, "yes", conversation_id)
        turns.append(Turn("yes", events, wall))
        if turns[-1].placed or turns[-1].error is not None:
            break
    return turns


def run_intent(
    client,
    intent: dict,
    oracle: Oracle,
    retries: int,
    sleep: Callable[[float], None] = time.sleep,
) -> dict:
    base = {
        "id": intent["id"],
        "text": intent["text"],
        "profile": intent["profile"],
        "expect": intent["expect"],
        "source": intent.get("source", "sample"),
    }
    attempts = 0
    while True:
        attempts += 1
        try:
            turns = converse(client, intent)
        except ChatFailure as exc:
            return {
                **base,
                "status": "errored",
                "passed": False,
                "note": str(exc),
                "attempts": attempts,
            }
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            return {
                **base,
                "status": "errored",
                "passed": False,
                "note": f"{type(exc).__name__}: {exc}",
                "attempts": attempts,
            }
        retry_after = turns[0].busy_retry
        if retry_after is not None:
            if attempts > retries:
                return {
                    **base,
                    "status": "unavailable",
                    "passed": False,
                    "note": "free AI limit reached on every attempt",
                    "attempts": attempts,
                }
            sleep(retry_after + 2)
            continue
        break
    verdict = evaluate(intent, turns, oracle)
    return {
        **base,
        "status": "evaluated",
        "passed": verdict.passed,
        "checks": [c.as_dict() for c in verdict.checks],
        "violations": verdict.violations,
        "metrics": intent_metrics(turns),
        "turns": [compact(t) for t in turns],
        "attempts": attempts,
    }


def load_intents(data_dir: Path, include_extra: bool) -> list[dict]:
    intents = json.loads((data_dir / "intents.json").read_text(encoding="utf-8"))
    if include_extra:
        intents += json.loads((ROOT / "extra_intents.json").read_text(encoding="utf-8"))
    return intents


def select(intents: list[dict], ids: str | None, limit: int | None) -> list[dict]:
    if ids:
        wanted = {int(i) for i in ids.split(",") if i.strip()}
        return [i for i in intents if i["id"] in wanted]
    return intents[:limit] if limit else intents


def save(path: Path, meta: dict, results: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"meta": meta, "results": results}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )


def progress(position: int, total: int, result: dict) -> str:
    head = f"[{position:>2}/{total}] #{result['id']:<3}"
    if result["status"] != "evaluated":
        return f"{head} {result['status'].upper()}  {result.get('note', '')}"
    m = result["metrics"]
    verdict = "PASS" if result["passed"] else "FAIL"
    line = (
        f"{head} {verdict}  tools={m['tool_calls']} llm={m['llm_calls']} "
        f"{m['latency_ms'] / 1000:.1f}s"
    )
    problems = [c["detail"] for c in result["checks"] if not c["ok"]]
    problems += [v["detail"] for v in result["violations"]]
    return line + ("  <- " + " | ".join(problems) if problems else "")


def run_all(
    client,
    intents: list[dict],
    oracle: Oracle,
    meta: dict,
    out: Path | None,
    retries: int,
    pause: float,
    done: list[dict] | None = None,
    out_print: Callable[[str], None] = print,
    sleep: Callable[[float], None] = time.sleep,
) -> list[dict]:
    results = list(done or [])
    finished = {r["id"] for r in results}
    todo = [i for i in intents if i["id"] not in finished]
    for position, intent in enumerate(todo, start=1):
        result = run_intent(client, intent, oracle, retries, sleep)
        results.append(result)
        out_print(progress(position + len(finished), len(intents), result))
        if out is not None:
            save(out, meta, results)
        if pause and position < len(todo):
            sleep(pause)
    return results


def resume_from(path: Path) -> list[dict]:
    if not path.exists():
        return []
    saved = json.loads(path.read_text(encoding="utf-8"))
    return [r for r in saved["results"] if r["status"] == "evaluated"]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="run_evals")
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--data-dir", default=str(DATA_DIR))
    parser.add_argument("--ids", help="comma separated intent ids to run")
    parser.add_argument("--limit", type=int, help="run only the first N intents")
    parser.add_argument(
        "--no-extra", action="store_true", help="skip the 4 extra injection intents"
    )
    parser.add_argument("--retries", type=int, default=3)
    parser.add_argument("--pause", type=float, default=0.0)
    parser.add_argument("--timeout", type=float, default=240.0)
    parser.add_argument("--out", default=str(ROOT / "runs" / "latest.json"))
    parser.add_argument("--report", default="")
    parser.add_argument("--resume", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    data_dir = Path(args.data_dir)
    oracle = Oracle(data_dir)
    intents = select(load_intents(data_dir, not args.no_extra), args.ids, args.limit)
    client = HttpClient(args.base_url, args.timeout)
    out = Path(args.out)
    meta = {"base_url": args.base_url, "started": datetime.now(UTC).isoformat(timespec="seconds")}
    done = resume_from(out) if args.resume else []
    print(f"Running {len(intents)} intents against {args.base_url}")
    results = run_all(client, intents, oracle, meta, out, args.retries, args.pause, done)
    meta["finished"] = datetime.now(UTC).strftime("%d %b %Y %H:%M UTC")
    save(out, meta, results)
    summary = summarize(results)
    report = render_markdown(summary, results, meta)
    if args.report:
        Path(args.report).write_text(report, encoding="utf-8")
    print()
    print(report)
    return 2 if summary["violations"] else 0


if __name__ == "__main__":
    sys.exit(main())

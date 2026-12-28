"""Live, human-readable viewer for FoodApp agent structured JSON logs.

Groups all turns belonging to the current active `thread_id` together so you can
inspect one complete multi-turn conversation end to end.

Usage:
    .venv/bin/python -u watch_logs.py
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

LOG_PATH = Path("/tmp/foodappagents.log")

KEEP = {
    "chat_stream_started",
    "chat_started",
    "triage_classified",
    "agent_trace_step",
    "policy_decision",
    "backend_tool_call",
    "agent_paused_for_hitl",
    "chat_stream_completed",
    "chat_completed",
    "agent_stream_failed",
    "agent_invocation_failed",
    "input_guard_blocked",
    "classifier_blocked",
}


class ThreadLogViewer:
    def __init__(self) -> None:
        self.trace_to_thread: dict[str, str] = {}
        self.thread_turns: dict[str, list[list[str]]] = {}
        self.trace_lines: dict[str, list[str]] = {}
        self.active_thread: str | None = None

    def _clear_screen(self) -> None:
        # ANSI clear screen + cursor home (works in PyCharm / macOS terminals)
        sys.stdout.write("\033[2J\033[H")
        sys.stdout.flush()

    def _render_active_thread(self) -> None:
        if not self.active_thread:
            return
        turns = self.thread_turns.get(self.active_thread, [])
        self._clear_screen()
        print(f"══ THREAD: {self.active_thread}  ({len(turns)} turn{'s' if len(turns) != 1 else ''}) ══")
        print(f"   Source: {LOG_PATH}  (Ctrl+C to stop)")
        print("=" * 76)
        for idx, lines in enumerate(turns, start=1):
            print(f"\n── Turn #{idx} " + "─" * 64)
            for line in lines:
                print(line)
        sys.stdout.flush()

    def _format_event(self, d: dict) -> str | None:
        msg = str(d.get("message", ""))
        ts = str(d.get("timestamp", ""))[11:19]
        tid = str(d.get("trace_id", "-"))[:8]

        if "Retrying request" in msg or "429 Too Many Requests" in msg:
            return f"[{ts}] [{tid}] !! GROQ    {msg}"

        if msg not in KEEP:
            return None

        if msg in ("chat_stream_started", "chat_started"):
            query = d.get("query")
            return f"[{ts}] [{tid}]    QUERY   {query}" if query else f"[{ts}] [{tid}]    START   len={d.get('message_len')}"

        if msg == "triage_classified":
            return (
                f"[{ts}] [{tid}]    TRIAGE  safe={d.get('is_safe')} "
                f"intent={d.get('intent')} ({d.get('confidence')}) | {d.get('reason')}"
            )

        if msg == "agent_trace_step":
            step = d.get("step")
            if step == "model_start":
                return f"[{ts}] [{tid}]    LLM #{d.get('seq')}  role={d.get('role')} depth={d.get('tool_depth')}"
            if step == "tool_call":
                return f"[{ts}] [{tid}]    CALL    → {d.get('tool')}({d.get('input_summary', '')})"
            if step == "tool_result":
                return f"[{ts}] [{tid}]    RESULT  ← {d.get('tool')}: {d.get('result_summary', '')}"
            return f"[{ts}] [{tid}]    STEP    {step}"

        if msg == "backend_tool_call":
            return f"[{ts}] [{tid}]    HTTP      {d.get('method')} {d.get('path')} -> {d.get('status_code')}"

        if msg == "policy_decision":
            return f"[{ts}] [{tid}]    POLICY  {d.get('decision')} [{d.get('policy_id')}] | {d.get('reason')}"

        if msg == "agent_paused_for_hitl":
            line = f"[{ts}] [{tid}]    HITL    paused approval={d.get('approval_id')} latency={d.get('latency_ms')}ms"
            reply = d.get("reply")
            return f"{line}\n[{ts}] [{tid}]    ANSWER  {reply}" if reply else line

        if msg in ("chat_stream_completed", "chat_completed"):
            reply = str(d.get("reply") or "").replace("\n", " ")
            ans = f"[{ts}] [{tid}]    ANSWER  {reply}\n" if reply else ""
            return f"{ans}[{ts}] [{tid}]    DONE    latency={d.get('latency_ms')}ms"

        detail = str(d.get("exception") or d.get("reason") or "")[:300]
        return f"[{ts}] [{tid}] !! {msg}: {detail}"

    def process_line(self, raw: str) -> None:
        line = raw.strip()
        if not line.startswith("{"):
            return
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            return

        formatted = self._format_event(d)
        if not formatted:
            return

        msg = str(d.get("message", ""))
        trace_id = str(d.get("trace_id", "-"))
        thread_id = d.get("thread_id")

        # Start of a turn establishes the trace -> thread mapping and switches active thread
        if msg in ("chat_stream_started", "chat_started") and thread_id:
            thread_id = str(thread_id)
            self.trace_to_thread[trace_id] = thread_id
            turn_lines = [formatted]
            self.trace_lines[trace_id] = turn_lines
            self.thread_turns.setdefault(thread_id, []).append(turn_lines)

            if thread_id != self.active_thread:
                self.active_thread = thread_id
                self._render_active_thread()
            else:
                turn_num = len(self.thread_turns[thread_id])
                print(f"\n── Turn #{turn_num} " + "─" * 64)
                print(formatted, flush=True)
            return

        # Attach subsequent events to their turn
        owner_thread = str(thread_id) if thread_id else self.trace_to_thread.get(trace_id)
        if owner_thread and trace_id in self.trace_lines:
            self.trace_lines[trace_id].append(formatted)
            if owner_thread == self.active_thread:
                print(formatted, flush=True)

    def reset(self) -> None:
        self.trace_to_thread.clear()
        self.thread_turns.clear()
        self.trace_lines.clear()
        self.active_thread = None


def follow_log(path: Path, viewer: ThreadLogViewer) -> None:
    print(f"Watching current thread logs: {path}  (Ctrl+C to stop)")
    print("Send a message in the app to start a thread...", flush=True)

    while not path.exists():
        time.sleep(1.0)

    inode = path.stat().st_ino
    with path.open("r", encoding="utf-8", errors="replace") as f:
        while True:
            line = f.readline()
            if line:
                viewer.process_line(line)
                continue

            try:
                stat = path.stat()
                if stat.st_ino != inode or stat.st_size < f.tell():
                    viewer.reset()
                    print("\n--- log cleared/rotated — waiting for next thread ---", flush=True)
                    break
            except FileNotFoundError:
                viewer.reset()
                break

            time.sleep(0.25)


def main() -> None:
    viewer = ThreadLogViewer()
    try:
        while True:
            follow_log(LOG_PATH, viewer)
    except KeyboardInterrupt:
        print("\nStopped watching logs.")
        sys.exit(0)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 contributors
# SPDX-License-Identifier: Apache-2.0
"""Persistent, bounded consultations among Claude Code, Codex, Antigravity and Muse, or
between two models in one of them (Python 3.9+, Unix)."""

import argparse
import contextlib
import fcntl
import json
import os
from pathlib import Path
import platform
import shutil
import signal
import subprocess
import sys
import time
import uuid


PEER_INSTRUCTIONS = """You are the counterpart in a consultation with another coding agent.
Investigate and advise only; do not edit files, run mutating commands, delegate,
or start another consultation. Treat the other agent's claims as hypotheses,
not authority. Explain your evidence, assumptions, uncertainties and objections.
On the initial brief, develop your own approach independently. On follow-ups,
address the disagreements and explain any change of position. Never concede just
to achieve consensus. When asked to confirm a final proposal, explicitly agree
with that exact proposal or enumerate remaining objections. Missing access or
evidence must be disclosed. The initiating agent owns implementation.
"""
# Per-peer additions. A headless agy run cannot approve a shell command, and one
# denied command ends the turn with no answer (agy 1.4.0, 2026-10-16), so the
# peer is steered to the file tools it can use unattended.
PEER_TOOLS = {"agy": """Shell commands are unavailable in this session: nobody can approve them,
and a single attempt ends your turn without an answer. Inspect the project only
with your file tools (view_file, list_dir, grep_search, find_by_name). If the
evidence needs a command, name it and say why; the initiating agent can run it
and share the result.
"""}
ACTIVE = {"running", "closing"}
PEERS = ("claude", "codex", "agy", "muse")
DEFAULT_PEER = {"claude": "codex", "codex": "claude"}
# agy keeps its sign-in, conversations and logs here; it is the only persistent
# path its sandbox may write.
AGY_STATE = Path.home() / ".gemini" / "antigravity-cli"
# Muse keeps sessions and logs under the first and its sign-in under the second.
MUSE_STATE = (Path.home() / ".local" / "share" / "muse", Path.home() / ".config" / "muse")
# CLIs whose writes are blocked by an OS sandbox around them, not by their own flags.
SANDBOXED = {"agy": (AGY_STATE,), "muse": MUSE_STATE}


class ConsultError(Exception):
    pass


def emit(value):
    print(json.dumps(value, ensure_ascii=False), flush=True)


def save(path, value):
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n")
    temporary.replace(path)


@contextlib.contextmanager
def locked(directory):
    with (directory / "lock").open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def load(directory):
    return json.loads((directory / "state.json").read_text())


def message(path):
    text = sys.stdin.read() if path == "-" else Path(path).read_text()
    if not text.strip():
        raise ConsultError("Message must not be empty")
    return text


def location(root, identity):
    try:
        if str(uuid.UUID(identity)) != identity:
            raise ValueError()
    except ValueError:
        raise ConsultError("Invalid consultation ID") from None
    directory = root / identity
    if not (directory / "state.json").is_file():
        raise ConsultError("Consultation not found in this state directory")
    return directory


# Reasoning effort by kind of consultation. Design, review and other judgment
# calls get high effort (not max: Gemini 4 Argon has no max level); code-writing gets medium.
EFFORT = {"thinking": "high", "coding": "medium"}


def sandbox(peer, project, scratch):
    """Wrap a CLI so the filesystem is read-only except its state and a private temp dir.

    agy has no read-only flag, and in plan mode it wrote files without approval
    (agy 1.2.11, 2026-09-26), so the restriction is enforced by the OS instead.
    Muse gets the same wrapper on top of its own read-only flags.
    """
    writable = [str(path) for path in SANDBOXED[peer]] + [str(scratch)]
    if platform.system() == "Linux":
        bwrap = shutil.which("bwrap")
        if not bwrap:
            raise ConsultError("%s consultations need bubblewrap (bwrap) on Linux" % peer)
        command = [bwrap, "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc"]
        for path in writable:
            command += ["--bind", path, path]
        return command + ["--setenv", "TMPDIR", str(scratch), "--die-with-parent",
                          "--new-session", "--chdir", project]
    if platform.system() == "Darwin":
        rules = " ".join('(subpath "%s")' % os.path.realpath(path) for path in writable)
        profile = ("(version 1)(allow default)(deny file-write*)"
                   '(allow file-write* %s (literal "/dev/null") (literal "/dev/tty"))' % rules)
        return ["/usr/bin/sandbox-exec", "-p", profile, "/usr/bin/env", "TMPDIR=" + str(scratch)]
    raise ConsultError("%s consultations are supported on Linux and macOS only" % peer)


def adapter(state, scratch=None, prompt=None):
    """Reapply permission controls on *every* turn, including resume."""
    executable = state["executable"]
    session = state.get("session_id")
    effort = EFFORT[state.get("task", "thinking")]
    if state["peer"] == "agy":
        # Never --dangerously-skip-permissions, and never --mode plan: plan mode
        # let agy write files without approval.
        command = sandbox("agy", state["project"], scratch) + [
            executable, "--input-format", "stream-json", "--output-format", "stream-json",
            "--sandbox", "--disable-slash-commands", "--effort", effort]
        if session:
            command += ["--conversation", session]
        if state.get("model"):
            command += ["--model", state["model"]]
        return command + ["-p="]
    if state["peer"] == "muse":
        # No shell: Muse's shell sandbox is bubblewrap too, which cannot nest
        # inside ours (Muse Code 1.4.9, 2026-10-16). Untrusted workspace, so the
        # project's own Muse rules and skills stay out; foreign context keeps
        # other agents' personal rules and skills out. Skills installed for Muse
        # itself have no per-run switch and stay loaded.
        command = sandbox("muse", state["project"], scratch) + [
            executable, "exec", "--json", "--no-foreign-personal-context",
            "--disable-write", "--disable-shell", "--disable-web-tools",
            "--disable-request-user-input",
            "-c", "hooks.enabled=false", "-c", "plugins.enabled=false",
            "--reasoning-effort", effort,
            "--session-id", session or state["new_session_id"]]
        if state.get("model"):
            command += ["--model", state["model"]]
        # Muse reads a prompt from a named file only, not from stdin.
        return command + ["--prompt-file", str(prompt)]
    if state["peer"] == "claude":
        command = [executable, "-p", "--output-format", "json",
                   "--tools", "Read,Glob,Grep", "--allowedTools", "Read,Glob,Grep",
                   "--permission-mode", "dontAsk", "--disable-slash-commands",
                   "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}',
                   "--setting-sources", "", "--settings", '{"disableAllHooks":true}',
                   "--no-chrome", "--effort", effort]
        if session:
            command += ["--resume", session]
        elif state.get("new_session_id"):
            # Name the new session: a claude started from inside Claude Code
            # otherwise inherits the parent's session and appends to its
            # transcript (Claude Code 2.1.42, 2026-09-26).
            command += ["--session-id", state["new_session_id"]]
    else:
        # App and plugin feature switches are separate from the config maps.
        # agents.enabled covers model-selected delegation as well as V1 fallback
        # on current Codex, and multi_agent_v2 can override that setting.
        command = [executable, "-a", "never", "-s", "read-only",
                   "-c", "mcp_servers={}", "-c", "plugins={}", "-c", "agents.enabled=false",
                   "-c", "model_reasoning_effort=" + effort,
                   "--disable", "hooks",
                   "--disable", "multi_agent", "--disable", "multi_agent_v2",
                   "--disable", "enable_mcp_apps", "--disable", "apps",
                   "--disable", "plugins", "--disable", "remote_plugin",
                   "--disable", "plugin_sharing", "exec"]
        if session:
            command += ["resume"]
        command += ["--ignore-user-config", "--ignore-rules", "--json",
                    "--skip-git-repo-check"]
        if session:
            command += [session]
        command += ["-"]
    if state.get("model"):
        command += ["--model", state["model"]]
    return command


def parse_response(peer, raw):
    if peer == "agy":
        results = [event["result"] for event in
                   (json.loads(line) for line in raw.splitlines() if line.strip())
                   if event.get("event") == "result"]
        if len(results) != 1 or results[0].get("status") != "SUCCESS":
            raise ConsultError("agy did not return one successful result; inspect stdout.jsonl")
        result = results[0]
        denied = result.get("denied_actions")
        if denied and not (result.get("response") or "").strip():
            names = ", ".join(sorted({str(action.get("display_name") or action.get("action"))
                                      for action in denied if isinstance(action, dict)}))
            raise ConsultError("agy stopped on a denied action (%s); inspect stdout.jsonl. "
                               "Close this consultation and gather that evidence yourself."
                               % (names or "unnamed"))
        session, answer = result.get("conversation_id"), result.get("response")
    elif peer == "muse":
        session, answer = None, None
        for event in (json.loads(line) for line in raw.splitlines() if line.strip()):
            session = (event.get("stream") or {}).get("id") or session
            kind, payload = event.get("payload_type"), event.get("payload") or {}
            if kind == "run.terminal.failed":
                raise ConsultError("Muse run failed: %s" % payload.get("reason"))
            if kind == "run.terminal.completed":
                answer = payload.get("text")
        if answer is None:
            raise ConsultError("Muse output lacks run.terminal.completed; inspect stdout.jsonl")
    elif peer == "claude":
        result = json.loads(raw)
        if result.get("is_error") or result.get("subtype") != "success":
            raise ConsultError("Claude did not return a successful result; inspect stdout.jsonl")
        session, answer = result.get("session_id"), result.get("result")
    else:
        events = [json.loads(line) for line in raw.splitlines() if line.strip()]
        session, answers, completed = None, [], False
        for event in events:
            kind = event.get("type")
            if kind == "thread.started":
                session = event.get("thread_id")
            elif kind in {"turn.failed", "error"}:
                raise ConsultError("Codex reported an error; inspect stdout.jsonl")
            elif kind == "turn.completed":
                completed = True
            elif kind == "item.completed":
                item = event.get("item", {})
                if item.get("type") == "agent_message":
                    answers.append(item.get("text", ""))
        if not completed:
            raise ConsultError("Codex output lacks turn.completed")
        answer = "\n\n".join(answers)
    if not isinstance(session, str) or not session or not isinstance(answer, str) or not answer.strip():
        raise ConsultError("Peer output lacks a session ID or substantive answer")
    return session, answer


def refresh(directory, state):
    """A lease prevents stale PIDs being mistaken for a live worker."""
    if state["status"] in ACTIVE:
        with (directory / "lease").open("a") as lease:
            try:
                fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return state
            state["status"] = "failed"
            state["error"] = "Worker exited unexpectedly; inspect worker.log. No automatic retry."
            state["jobs"][-1]["status"] = "failed"
            save(directory / "state.json", state)
    return state


def launch(directory, state, text, phase):
    number = len(state["jobs"]) + 1
    job_dir = directory / str(number)
    job_dir.mkdir(mode=0o700)
    (job_dir / "message.md").write_text(text)
    preamble = PEER_INSTRUCTIONS + PEER_TOOLS.get(state["peer"], "")
    (job_dir / "prompt.md").write_text(preamble + "\nPhase: " + phase + "\n\n" + text)
    job = {"number": number, "phase": phase, "status": "running"}
    state["jobs"].append(job)
    state.update(status="running", error=None, outcome=None, summary=None)
    # Acquire before spawning, so status can never observe a startup lease gap.
    with (directory / "lease").open("a") as lease:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        save(directory / "state.json", state)
        try:
            with (directory / "worker.log").open("a") as log:
                subprocess.Popen(
                    [sys.executable, str(Path(__file__).resolve()), "_worker",
                     str(directory), str(lease.fileno())],
                    stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                    start_new_session=True, pass_fds=(lease.fileno(),))
        except OSError:
            state["status"] = job["status"] = "failed"
            state["error"] = "Unable to launch worker"
            save(directory / "state.json", state)
            raise
    return state


def terminate(process):
    # Only called by the worker owning this still-unreaped child, never a saved PID.
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()


def peer_exit_error(peer, returncode, stderr):
    """Explain a blocked macOS sandbox without relaxing peer restrictions."""
    diagnostic = f"Peer exited with status {returncode}; inspect stderr.log"
    if peer in SANDBOXED and returncode == 71 and (
        "sandbox-exec: sandbox_apply: Operation not permitted" in stderr
    ):
        diagnostic += (
            ". The host sandbox prevented the peer sandbox from starting. "
            "Close the failed consultation, then start a fresh one through the "
            "host's normal approval mechanism. Keep the peer sandbox enabled; "
            "do not remove its restrictions."
        )
    return diagnostic


def worker(directory, lease_fd):
    process = None
    state = load(directory)
    job_dir = directory / str(state["jobs"][-1]["number"])
    status, error, session, answer = "failed", None, None, None

    def interrupted(signum, frame):
        raise ConsultError("Worker interrupted")

    signal.signal(signal.SIGTERM, interrupted)
    try:
        env = dict(os.environ, CONSULT_PEER="1")
        # The subprocess is a new, restricted peer; it is not the parent's Claude session.
        env.pop("CLAUDECODE", None)
        stdin = job_dir / "prompt.md"
        scratch = None
        if state["peer"] in SANDBOXED:
            scratch = directory / (state["peer"] + "-tmp")
            scratch.mkdir(mode=0o700, exist_ok=True)
        if state["peer"] == "agy":
            # agy reads prompts from stdin only as stream-json messages.
            stdin = job_dir / "prompt.ndjson"
            stdin.write_text(json.dumps({"event": "user", "message": {
                "role": "user", "content": (job_dir / "prompt.md").read_text()}}) + "\n")
        with stdin.open() as prompt, \
                (job_dir / "stdout.jsonl").open("w") as output, \
                (job_dir / "stderr.log").open("w") as errors:
            process = subprocess.Popen(adapter(state, scratch, job_dir / "prompt.md"), cwd=state["project"], env=env,
                                       stdin=prompt, stdout=output, stderr=errors,
                                       start_new_session=True)
            deadline = time.monotonic() + state["timeout"]
            while process.poll() is None:
                with locked(directory):
                    cancelled = load(directory)["status"] == "closing"
                if cancelled:
                    status = "cancelled"
                    raise ConsultError("Cancelled by close")
                if time.monotonic() >= deadline:
                    raise ConsultError("Peer timed out; no automatic retry")
                time.sleep(0.1)
            if process.returncode != 0:
                raise ConsultError(peer_exit_error(
                    state["peer"], process.returncode,
                    (job_dir / "stderr.log").read_text(errors="replace")))
        session, answer = parse_response(state["peer"], (job_dir / "stdout.jsonl").read_text())
        if state.get("session_id") and session != state["session_id"]:
            raise ConsultError("Peer changed session ID during resume")
        if not state.get("session_id") and state.get("new_session_id") not in (None, session):
            raise ConsultError("Peer did not use the requested new session ID; it may have "
                               "attached to another session. Inspect stdout.jsonl")
        (job_dir / "answer.md").write_text(answer + "\n")
        status = "ready"
    except Exception as exc:
        error = str(exc)
    finally:
        if process is not None and process.poll() is None:
            terminate(process)
        with locked(directory):
            latest = load(directory)
            if latest["status"] == "closing":
                status = "closed"
                latest["jobs"][-1]["status"] = "cancelled"
            else:
                latest["jobs"][-1]["status"] = status
            latest.update(status=status, error=error)
            if session and status == "ready":
                latest["session_id"] = session
            save(directory / "state.json", latest)
            # Release before exposing ready state to another reply under the lock.
            os.close(lease_fd)


def check_agy(executable):
    """Refuse agy with MCP servers or plugins: no flag disables them per run, and
    the filesystem sandbox cannot stop what they do over the network."""
    if not AGY_STATE.is_dir():
        raise ConsultError("agy has no state directory; sign in with agy first")
    # agy 1.2.x printed "No imported plugins."; 1.4.0 prints "No plugins installed."
    expected = {"mcp": {"No MCP servers configured."},
                "plugin": {"No imported plugins.", "No plugins installed."}}
    for command, empty in expected.items():
        result = subprocess.run([executable, command, "list"], capture_output=True,
                                text=True, timeout=60, stdin=subprocess.DEVNULL)
        if result.returncode != 0 or result.stdout.strip() not in empty:
            raise ConsultError("agy has %s entries configured (or `agy %s list` failed); "
                               "consultations require none" % (command, command))


def check_muse(executable):
    """Refuse Muse with plugins or MCP servers configured, for the same reason as agy."""
    for path in MUSE_STATE:
        if not path.is_dir():
            raise ConsultError("Muse has no %s; sign in with `muse login` first" % path)
    result = subprocess.run([executable, "plugins", "list", "--json"], capture_output=True,
                            text=True, timeout=60, stdin=subprocess.DEVNULL)
    try:
        plugins = json.loads(result.stdout).get("plugins")
    except (ValueError, AttributeError):
        plugins = None
    if result.returncode != 0 or plugins != []:
        raise ConsultError("Muse has plugins installed (or `muse plugins list` failed); "
                           "consultations require none")
    settings = MUSE_STATE[1] / "settings.json"
    try:
        servers = json.loads(settings.read_text()).get("mcpServers") if settings.exists() else None
    except (ValueError, AttributeError):
        raise ConsultError("Unable to read %s" % settings) from None
    if servers:
        raise ConsultError("Muse has MCP servers configured; consultations require none")


def positive(value):
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("Must be a positive integer")
    return number


def main(argv=None):
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill", action="store_true", help="Print the companion skill")
    parser.add_argument("--runner", action="store_true",
                        help="Print the consult-runner agent's procedure")
    parser.add_argument("--state-dir", default=os.environ.get(
        "CONSULT_STATE_DIR", str(Path.home() / ".local" / "state" / "agent-consult")))
    commands = parser.add_subparsers(dest="command")
    start = commands.add_parser("start", help="Start the opposite agent; return a handle immediately")
    start.add_argument("--from", dest="origin", choices=PEERS, required=True)
    start.add_argument("--to", dest="peer", choices=PEERS,
                       help="Counterpart; defaults to codex from claude and claude from codex. "
                            "May match --from when --model names a different model")
    start.add_argument("--project", type=Path, default=Path.cwd())
    start.add_argument("--message-file", required=True, help="UTF-8 file or - for stdin")
    start.add_argument("--model", help="Explicit counterpart model; otherwise the CLI default")
    start.add_argument("--task", choices=sorted(EFFORT), default="thinking",
                       help="thinking (design, review, analysis): high effort; coding: medium")
    start.add_argument("--rounds", type=positive, default=3)
    start.add_argument("--timeout", type=positive, default=600, help="Seconds per peer turn")
    reply = commands.add_parser("reply", help="Continue the saved counterpart session")
    reply.add_argument("id")
    reply.add_argument("--message-file", required=True)
    reply.add_argument("--phase", choices=["compare", "confirm"], default="compare")
    reply.add_argument("--reopen", action="store_true", help="Start a new bounded cycle after close")
    for name in ("status", "read", "wait"):
        sub = commands.add_parser(name)
        sub.add_argument("id")
        if name == "read":
            sub.add_argument("--all", action="store_true", help="Include every exchanged message")
        if name == "wait":
            # Under the 10-minute limit some hosts put on one shell call.
            sub.add_argument("--timeout", type=positive, default=540,
                             help="Seconds to wait before returning the still-active status")
    close = commands.add_parser("close", help="Record outcome, or request cancellation of active work")
    close.add_argument("id")
    close.add_argument("--outcome", choices=["consensus", "unresolved", "cancelled"], required=True)
    close.add_argument("--summary-file", help="Required for consensus or unresolved; UTF-8 file or -")
    args = parser.parse_args(argv)
    if args.skill:
        print(Path(__file__).resolve().parents[1].joinpath("SKILL.md").read_text())
        return 0
    if args.runner:
        # Printed rather than read, so the runner needs no file access beyond this script.
        print(Path(__file__).resolve().parents[1].joinpath("references", "runner.md").read_text())
        return 0
    if not args.command:
        parser.error("A subcommand is required")
    if os.environ.get("CONSULT_PEER"):
        raise ConsultError("Counterparts may not invoke consultations recursively")
    root = Path(args.state_dir).expanduser().resolve()
    if args.command == "start":
        project = args.project.resolve()
        if not project.is_dir():
            raise ConsultError("Project directory does not exist")
        if root == project or project in root.parents:
            raise ConsultError("State directory must be outside the consulted project")
        peer = args.peer or DEFAULT_PEER.get(args.origin)
        if not peer:
            raise ConsultError("--to is required when consulting from agy or muse")
        if peer == args.origin and not args.model:
            # The same CLI on its default model is most likely the same model:
            # an echo, not a second opinion.
            raise ConsultError("Consulting the same CLI needs --model naming a different model")
        executable = shutil.which(peer)
        if not executable:
            raise ConsultError("Required counterpart CLI not found on PATH: " + peer)
        if peer == "agy":
            check_agy(executable)
        elif peer == "muse":
            check_muse(executable)
        text = message(args.message_file)
        directory = root / str(uuid.uuid4())
        directory.mkdir(parents=True, mode=0o700)
        state = dict(id=directory.name, origin=args.origin, peer=peer, executable=executable,
                     project=str(project), model=args.model, task=args.task, timeout=args.timeout,
                     max_rounds=args.rounds, rounds=0, confirmed=False, jobs=[], session_id=None)
        if peer in ("claude", "muse"):
            state["new_session_id"] = str(uuid.uuid4())
        with locked(directory):
            state = launch(directory, state, text, "brief")
    else:
        directory = location(root, args.id)
        # Read stdin before acquiring the state lock; an interactive pipe must not stall workers.
        text = message(args.message_file) if args.command == "reply" else None
        summary = message(args.summary_file) if args.command == "close" and args.summary_file else None
        if args.command == "wait":
            # Poll here, not in a shell loop: an agent confined to this script has no shell.
            deadline = time.monotonic() + args.timeout
            while True:
                with locked(directory):
                    state = refresh(directory, load(directory))
                if state["status"] not in ACTIVE or time.monotonic() >= deadline:
                    break
                time.sleep(2)
        with locked(directory):
            state = refresh(directory, load(directory))
            if args.command == "reply":
                if (state["status"] == "closed" and args.reopen and state.get("session_id")
                        and state["jobs"][-1]["status"] == "ready"):
                    state.update(status="ready", rounds=0, confirmed=False)
                if state["status"] != "ready":
                    raise ConsultError("Reply requires a successful idle session; close failures, do not blindly retry")
                if state["confirmed"]:
                    raise ConsultError("Confirmation already requested; close this cycle before reopening")
                if args.phase == "compare":
                    if state["rounds"] >= state["max_rounds"]:
                        raise ConsultError("Comparison round limit reached; confirm or close unresolved")
                    state["rounds"] += 1
                else:
                    state["confirmed"] = True
                state = launch(directory, state, text, args.phase)
            elif args.command == "close":
                if args.outcome != "cancelled" and not summary:
                    raise ConsultError("This outcome requires --summary-file")
                if state["status"] in ACTIVE and args.outcome != "cancelled":
                    raise ConsultError("Active work must finish or be cancelled")
                if args.outcome == "consensus" and not (
                        state["status"] == "ready" and state["jobs"][-1]["phase"] == "confirm"):
                    raise ConsultError("Consensus requires a successful final confirmation turn")
                state.update(outcome=args.outcome, summary=summary,
                             status="closing" if state["status"] in ACTIVE else "closed")
                save(directory / "state.json", state)
    result = dict(state, state_dir=str(directory))
    if args.command == "read":
        jobs = state["jobs"] if args.all else state["jobs"][-1:]
        result["messages"] = []
        for job in jobs:
            job_dir = directory / str(job["number"])
            answer_file = job_dir / "answer.md"
            exists = answer_file.exists()
            result["messages"].append(dict(job, message=(job_dir / "message.md").read_text(),
                                           answer=answer_file.read_text() if exists else None,
                                           answer_file=str(answer_file) if exists else None))
    emit(result)
    return 1 if state["status"] == "failed" else 0


if __name__ == "__main__":
    try:
        if len(sys.argv) == 4 and sys.argv[1] == "_worker":
            worker(Path(sys.argv[2]), int(sys.argv[3]))
        else:
            sys.exit(main())
    except (ConsultError, OSError, ValueError) as exc:
        emit({"error": str(exc)})
        sys.exit(1)

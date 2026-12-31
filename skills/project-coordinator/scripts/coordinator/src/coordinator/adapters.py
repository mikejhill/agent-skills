"""Inspect local CLI surfaces without starting sessions on Windows, Linux, or macOS."""
import os
import re
import shutil
import subprocess
import sys

from . import briefs, skill

# Without a console of its own, a display's helper would make Windows open one for every program it starts.
HIDDEN = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}


def binary(name):
    exe = shutil.which(name)
    if not exe:
        raise ValueError(f"Install {name} and add it to PATH.")
    return exe


def probe(*cmd):
    result = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=15,
                            encoding="utf-8", errors="replace")
    if result.returncode:
        raise ValueError(f"Cannot run {cmd[1:]}. Check the active CLI configuration.")
    return result.stdout


def quoted(value):
    """Quote one argument for POSIX shells and PowerShell alike, since either may run the command."""
    if re.fullmatch(r"[\w.:/-]+", value):
        return value
    # PowerShell also ends a string at the matching curly quotes.
    if not re.search("['\u2018-\u201b]", value):
        return f"'{value}'"
    if not re.search(r'[$`"!\u201c-\u201e]', value):
        return f'"{value}"'
    raise ValueError("The project directory, model, or effort mixes quotes with $ or ` and cannot be passed safely "
                     "through a shell. Use a managed worker.")


def create(w, project, message):
    """How to start a native worker, so its mode and model never depend on a flag the coordinator must remember."""
    options = {key: w[key] for key in ("model", "effort") if w[key]}
    if w["backend"] != "claude":
        return options if w["backend"] != "managed" else {}
    flags = "".join(f" --{key} {quoted(value)}" for key, value in options.items())
    return {"create": f"claude --bg --name {project}-{w['name']} --permission-mode auto{flags} {quoted(message)}"}


def route(w, project, reply=None):
    """How a native worker reaches the coordinator, or None for a worker whose final message is its report.

    Claude Code delivers by a session's current name, which a rename changes, so its workers look the name up by the
    ID of the session running this command. A board owner ID may be generated, so it is never used for the lookup.
    The text goes into double-quoted shell arguments, so it must stay free of backticks, quotes, and dollar signs.
    """
    session = os.getenv("CLAUDE_CODE_SESSION_ID")
    if w["backend"] == "claude" and session:
        return (f"Report to the coordinator, whose session ID is {session}, and also end each turn with your full "
                "report. This replaces any earlier reporting address. Messages are delivered by session name, and the "
                "name and the ID can change at any time. So look the name up before each report and never reuse one from "
                f"an earlier message. {lookup(session, project)} Then use SendMessage with that name. If the send fails, look the "
                "coordinator up once more and retry. If the lookup gives no name or the retry fails, do not send: say so "
                "in your final message, and the coordinator collects the report from your session.")
    if w["backend"] == "claude":  # A reply name would break or reach another session after a rename.
        return ("Do not message the coordinator. Your final message of each turn is your report, and the coordinator "
                "collects it from your session. This replaces any earlier reporting address.")
    if reply and w["backend"] != "managed":
        return (f"Report to the coordinator at {reply} with the session messaging available to you, and also end "
                "each turn with your report.")
    return None


def lookup(session, project):
    """How a worker finds the coordinator's current name. Only the helper can follow a move to the background."""
    named = f" --project {project}" if project else ""  # Without it, no board is asked: it could be another project's.
    command = f"{sys.executable} -B {skill.SKILL.parent / 'scripts' / 'coordinator'}{named} locate {session}"
    plain = ("run claude agents --json and take the name of the entry whose sessionId is that ID, unless another entry "
             "has the same name.")
    if re.search(r"""[`"'$!]""", command):  # Not safe in a double-quoted argument.
        return plain[0].upper() + plain[1:]
    return (f"Run {command} (quote paths with spaces) and take the name it returns as to. Only if that command cannot "
            f"run at all, {plain}")


def doctor(name, project=None):
    exe = binary(name)
    info = {"cli": name, "version": probe(exe, "--version").strip()[:100], "approval_rules": briefs.renewed()}
    if name == "claude":
        flags = probe(exe, "--help")
        if any(x not in flags for x in ("--bg", "--name", "agents", "stop", "--resume")):
            raise ValueError("Update Claude Code for named background sessions and stop support.")
        info.update(
            session=os.getenv("CLAUDE_CODE_SESSION_ID"),
            required=["ListAgents", "SendMessage"],
            verify="Check /list-agents or /status for a working peer address. Check inbound delivery both ways.",
            create=("From the worker's workspace, run the create command returned by start or brief as it is. It is "
                    "claude --bg with auto mode and the reserved model. Use another --permission-mode only when the user asks for "
                    "it. If they return trust_first, settle that with the user before you run the command. If the "
                    "command still says Workspace not trusted, ask the user to run claude once in the worker's "
                    "workspace and accept the trust prompt."),
            approvals=("A worker that keeps asking for approval is not in auto mode: it was created without it, or "
                       "auto mode was unavailable. No command changes the mode of an existing session. Give its "
                       "work to a successor."),
            discover="claude agents --json (match name, cwd, short id and sessionId before controlling a worker)",
            message=("Find the worker by sessionId in claude agents --json --all. If the user has it open in VS Code or a "
                     "terminal, the same sessionId is listed twice: use the entry with a status field. With a status field its process is "
                     "running: SendMessage to the name that entry shows now, since a rename changes the address, or to "
                     "its exact ListAgents address when copies share the name, and request notify_when_idle. A busy "
                     "worker takes the message as its next turn. Without a status field its process has exited: use "
                     "resume. If a send fails while the status is there, look the name up again and retry once. If "
                     "that fails too, do not resume, which could start a second copy: check its inbound settings, or "
                     "stop it and verify first."),
            dialog=("A worker with the status waiting has a dialog open, which no message can answer: SendMessage reports "
                    "success, but the message is lost when the worker stops. Read the question with claude logs <short-id>. Then "
                    "use stop, and resume with: From the coordinator: nobody watches this session. Put your question or the "
                    "step that needs approval in your final message instead. This is not an approval. Afterwards send again "
                    "whatever you sent while the dialog was open."),
            stop=("claude stop <short-id> then verify via claude agents --json --all. If its entry with a status field has "
                  "the kind interactive, the user has it open in VS Code or a terminal: ask them to close it instead."),
            resume=('From the worker\'s workspace: claude --resume <full-session-uuid> --bg "<message>", with no other '
                    "flags. It keeps its saved options, and any flag starts a copy with a new ID instead. Confirm in "
                    "claude agents --json --all that the same sessionId has a status again. If a new ID appears, stop "
                    "the copy at once so two sessions never edit one workspace."),
            reporting=route({"backend": "claude"}, project),
            report=("If a worker went idle without its report arriving, read it with claude logs <short-id> while the "
                    "worker has a status field. That shows only recent output, so if the report is cut off or absent, "
                    "ask the worker, by message or by resume if its process has exited, to save its last report to a file "
                    "in its workspace and reply with the path, then read that file."),
            inspect="claude attach <short-id>",
            missing="Use a trusted interactive workspace on the same OS. Check inbound settings and permissions.",
            managed="--session-id" in flags and "--output-format" in flags,
            attach="claude attach <short-id>, or claude --resume <session-id> for a managed worker between turns",
        )
    elif name == "copilot":
        flags = probe(exe, "--help")
        info.update(
            session=None,
            required=["list_sessions", "create_session", "send_session_message", "close_session"],
            verify=("Native mode only if this session exposes all four tools (settings: "
                    "sessionManagementTools.enabled). Confirm a message round trip and that an idle worker "
                    "starts a turn on a new message before relying on it. Otherwise use managed mode."),
            create=("create_session with the message returned by start or brief, the worker's working directory, and an "
                    "explicit name. If they return trust_first, settle that with the user before. Pass the "
                    "model and effort they return, if any. If the tool cannot take "
                    "them, use a managed worker instead."),
            discover="list_sessions (match name, directory, and session ID before controlling a worker)",
            message=("Find the worker in list_sessions, then send_session_message. Confirm that it starts a turn. "
                     "If it is closed or stays idle, use resume."),
            report="Ask the worker for its last report with send_session_message, or with resume if it is closed.",
            stop="close_session, then confirm with list_sessions",
            resume="copilot --resume <session-id> -p \"<follow-up>\"",
            missing=("Use managed mode, which runs one headless copilot turn per assignment step. If a model is "
                     "not available, reserve the worker with --model auto."),
            managed="--session-id" in flags and "--resume" in flags and "--no-ask-user" in flags,
            attach="copilot --resume <session-id> between turns",
        )
    else:
        features = probe(exe, "features", "list")
        flag = re.search(r"(?m)^multi_agent_v2\s+.+?\s+(true|false)\s*$", features)
        info.update(
            session=os.getenv("CODEX_THREAD_ID"),
            default_v2=flag.group(1) if flag else "Unknown",
            required=["spawn_agent", "list_agents", "send_message", "followup_task", "wait_agent", "stop_agent"],
            verify="Inspect actual tools in this session. A launch override can differ from the CLI default.",
            create=("spawn_agent with a new task_name, fork_turns=none, and the message returned by start or brief. "
                    "If they return trust_first, settle that with the user before. Pass the model and effort they "
                    "return, if any. If the tool cannot take them, use a "
                    "managed worker instead. Record the returned agent ID."),
            message=("followup_task to a worker in any state: it starts a turn when the worker is idle. "
                     "send_message only queues for an idle worker, so keep it for notes that can wait."),
            resume=("followup_task also wakes a finished or interrupted worker. If the target is not found, "
                    "reserve a successor."),
            report="Read the final message wait_agent returns, or ask the worker for its last report with followup_task.",
            discover="list_agents, then wait_agent with a bounded timeout. Inspect via /subagents.",
            dialog=("If a worker waits for input, use interrupt_agent, which keeps it reusable, and then followup_task with: From "
                    "the coordinator: nobody watches this session. Put your question or the step that needs approval in "
                    "your final message instead. This is not an approval. Without interrupt_agent, use stop_agent and give the "
                    "work to a successor."),
            stop="stop_agent and verify release. interrupt_agent alone ends a turn and leaves a reusable worker.",
            missing="Start codex --enable multi_agent_v2 then explicitly invoke the skill again, or use managed mode.",
            managed="--listen" in probe(exe, "app-server", "--help"),
            attach="codex resume <thread-id> between turns, or /agent in the coordinator for native workers",
        )
    return info

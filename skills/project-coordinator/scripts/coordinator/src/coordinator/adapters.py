"""Inspect local CLI surfaces without starting sessions on Windows, Linux, or macOS."""
import os
import re
import shutil
import subprocess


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


def doctor(name):
    exe = binary(name)
    info = {"cli": name, "version": probe(exe, "--version").strip()[:100]}
    if name == "claude":
        flags = probe(exe, "--help")
        if any(x not in flags for x in ("--bg", "--name", "agents", "stop", "--resume")):
            raise ValueError("Update Claude Code for named background sessions and stop support.")
        info.update(
            session=os.getenv("CLAUDE_CODE_SESSION_ID"),
            required=["ListAgents", "SendMessage"],
            verify="Check /list-agents or /status for a working peer address. Check inbound delivery both ways.",
            create='claude --bg --name <unique-name> "<brief with coordinator reply address>"',
            discover="claude agents --json (match name, cwd, short id and sessionId before controlling a worker)",
            message="ListAgents then SendMessage to the unique local peer. Request notify_when_idle each turn.",
            stop="claude stop <short-id> then verify via claude agents --json --all",
            resume='claude --resume <full-session-uuid> --bg "<brief>" (check for a changed ID)',
            inspect="claude attach <short-id>",
            missing="Use a trusted interactive workspace on the same OS. Check inbound settings and permissions.",
        )
    else:
        features = probe(exe, "features", "list")
        flag = re.search(r"(?m)^multi_agent_v2\s+.+?\s+(true|false)\s*$", features)
        info.update(
            session=os.getenv("CODEX_THREAD_ID"),
            default_v2=flag.group(1) if flag else "Unknown",
            required=["spawn_agent", "list_agents", "send_message", "followup_task", "wait_agent", "stop_agent"],
            verify="Inspect actual tools in this session. A launch override can differ from the CLI default.",
            create="spawn_agent with a new task_name and fork_turns=none. Record the returned agent ID.",
            message="send_message to active workers or parent, followup_task to start an idle worker turn.",
            discover="list_agents, then wait_agent with a bounded timeout. Inspect via /subagents.",
            stop="stop_agent and verify release. interrupt_agent alone ends a turn and leaves a reusable worker.",
            missing="Start codex --enable multi_agent_v2 then explicitly invoke the skill again, or use managed mode.",
            managed="--listen" in probe(exe, "app-server", "--help"),
        )
    return info

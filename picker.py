#!/usr/bin/env python3
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

URL = re.compile(r"^(?:https?://|file:///)", re.IGNORECASE)
TARGET = re.compile(
    r"""<(?P<angle>(?:https?://|file:///)[^<>\s]+)>"""
    r"""|`(?P<code>[^`\n]+)`|"(?P<double>[^"\n]+)"|'(?P<single>[^'\n]+)'"""
    r"""|(?P<url>(?:https?://|file:///)[^\s<>"'`]+)"""
    r"""|(?P<bare>[^\s<>"'`\[\]()]+(?:\([^\s<>"'`\[\]()]*\)[^\s<>"'`\[\]()]*)*\)*[.,;!?]*)""",
    re.IGNORECASE,
)


def clean_url(value):
    while True:
        shorter = value.rstrip(".,;!?")
        for left, right in ("()", "[]", "{}"):
            if shorter.endswith(right) and shorter.count(right) > shorter.count(left):
                shorter = shorter[:-1]
                break
        if value == shorter:
            return value
        value = shorter


def existing_path(value, cwd):
    try:
        path = Path(value).expanduser()
        path = path if path.is_absolute() else cwd / path
        if path.is_file() or path.is_dir():
            return os.path.abspath(path)
    except (OSError, RuntimeError, ValueError):
        pass
    return None


def candidates(text, cwd):
    found = {}
    for line in reversed(text.splitlines()):
        for match in TARGET.finditer(line):
            value = match.group(match.lastgroup)
            if any(ord(c) < 32 or 127 <= ord(c) < 160 for c in value):
                continue
            bare = match.lastgroup in ("url", "bare")
            if URL.match(value):
                value = clean_url(value) if bare else value
                found.setdefault(value, ("LINK", value, value))
            elif value not in (".", "..", "/", "~"):
                path = existing_path(value, cwd)
                if not path and bare:
                    value = clean_url(value)
                    if value not in ("", ".", "..", "/", "~"):
                        path = existing_path(value, cwd)
                if path:
                    found.setdefault(path, ("PATH", value, path))
    return list(found.values())


def tmux(*args, **kwargs):
    return subprocess.run(["tmux", *args], check=True, **kwargs)


def option(name, default=""):
    result = tmux(
        "show-options", "-gqv", f"@link-picker-{name}", capture_output=True, text=True
    )
    return result.stdout.strip() or default


def notify(message):
    tmux("display-message", "--", message)


def bind(script):
    for mode, default in (("open", "f"), ("copy", "F")):
        key = option(f"{mode}-key", default)
        if key == "off":
            continue
        quoted = shlex.quote(script)
        command = (
            f"exec {quoted} popup {mode} #{{q:client_name}} #{{q:pane_id}} {quoted}"
        )
        tmux("bind-key", "-T", "prefix", key, "run-shell", "-b", command)


def popup(mode, client, pane, script):
    tmux(
        "display-popup",
        "-c",
        client,
        "-t",
        pane,
        "-E",
        "-w",
        "80%",
        "-h",
        "55%",
        "-b",
        "rounded",
        "-T",
        f" Link picker · {mode.title()} ",
        "-d",
        "#{pane_current_path}",
        script,
        mode,
        pane,
    )


def choose(targets):
    rows = "".join(
        f"{i}\t{kind}  {label}\n" for i, (kind, label, _) in enumerate(targets)
    )
    args = [
        "fzf",
        "--style=minimal",
        "--layout=reverse",
        "--no-sort",
        "--no-multi",
        "--delimiter=\t",
        "--with-nth=2..",
        "--prompt=›  ",
        "--pointer=▸",
        "--info=inline-right",
        "--header=Enter  select    Tab  hints    Esc  close",
        "--bind=tab:jump-accept",
    ]
    color = option("color")
    if color:
        args.append(f"--color={color}")
    env = dict(os.environ)
    env.pop("FZF_DEFAULT_OPTS", None)
    env.pop("FZF_DEFAULT_OPTS_FILE", None)
    result = subprocess.run(
        args, input=rows, stdout=subprocess.PIPE, text=True, env=env, check=False
    )
    if result.returncode in (1, 130):
        return None
    result.check_returncode()
    return targets[int(result.stdout.split("\t", 1)[0])]


def copy(label):
    if os.environ.get("WAYLAND_DISPLAY") and shutil.which("wl-copy"):
        command = ["wl-copy"]
    elif sys.platform == "darwin" and shutil.which("pbcopy"):
        command = ["pbcopy"]
    elif os.environ.get("DISPLAY") and shutil.which("xclip"):
        command = ["xclip", "-selection", "clipboard"]
    else:
        tmux("load-buffer", "-", input=label, text=True)
        notify("Link picker: copied to tmux buffer (no system clipboard helper)")
        return
    subprocess.run(
        command,
        input=label,
        text=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )


def open_target(target):
    opener = option("opener", "open" if sys.platform == "darwin" else "xdg-open")
    subprocess.run(
        [opener, target],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )


def pick(mode, pane):
    history = tmux(
        "capture-pane",
        "-pJ",
        "-S",
        "-2000",
        "-t",
        pane,
        capture_output=True,
        text=True,
        errors="replace",
    ).stdout
    targets = candidates(history, Path.cwd())
    if not targets:
        notify("Link picker: no links or existing paths found")
        return
    selected = choose(targets)
    if selected is not None:
        _, label, target = selected
        if mode == "copy":
            copy(label)
        else:
            open_target(target)


def main():
    if len(sys.argv) == 6 and sys.argv[1] == "popup":
        popup(*sys.argv[2:])
        return
    if len(sys.argv) != 3 or sys.argv[1] not in ("bind", "open", "copy"):
        sys.exit("usage: picker.py {bind SCRIPT|open PANE|copy PANE}")
    mode, target = sys.argv[1:]
    if mode == "bind":
        bind(target)
        return
    try:
        pick(mode, target)
    except FileNotFoundError as error:
        notify(f"Link picker: command not found: {error.filename}")
    except subprocess.CalledProcessError as error:
        detail = (error.stderr or "").strip() or f"exit {error.returncode}"
        notify(f"Link picker: {mode} failed ({detail})")
    except OSError as error:
        notify(f"Link picker: {mode} failed ({error.strerror})")


if __name__ == "__main__":
    main()

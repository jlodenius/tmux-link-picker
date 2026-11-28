#!/usr/bin/env python3
import os
import re
import shlex
import shutil
import subprocess
import sys
import termios
import tty
from itertools import product
from pathlib import Path
from unicodedata import combining, east_asian_width

SGR = re.compile(r"\x1b\[[0-9;:]*m")
UNSAFE_TEXT = re.compile(r"[\x00-\x1f\x7f-\x9f]")
HEX_COLOR = re.compile(r"#[0-9a-fA-F]{6}")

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


def existing_path(value, cwd, *, bare):
    try:
        path = Path(value).expanduser()
        path = path if path.is_absolute() else cwd / path
        if path.is_file() or ((not bare or "/" in value) and path.is_dir()):
            return os.path.abspath(path)
    except (OSError, RuntimeError, ValueError):
        pass
    return None


def targets_in(line, cwd):
    for match in TARGET.finditer(line):
        value = match.group(match.lastgroup)
        if not value.isprintable():
            continue
        bare = match.lastgroup in ("url", "bare")
        if URL.match(value):
            value = clean_url(value) if bare else value
            target = value
        elif value not in (".", "..", "/", "~"):
            target = existing_path(value, cwd, bare=bare)
            if not target and bare:
                value = clean_url(value)
                if value not in ("", ".", "..", "/", "~"):
                    target = existing_path(value, cwd, bare=True)
        else:
            continue
        if target:
            yield match.start(match.lastgroup), value, target


def logical_rows(rows, joined):
    row = 0
    groups = []
    for line in joined:
        parts = []
        remaining = line
        while row < len(rows):
            part = rows[row]
            parts.append((row, len(line) - len(remaining)))
            row += 1
            if remaining == part.rstrip(" "):
                break
            if not part or not remaining.startswith(part):
                return [(line, [(i, 0)]) for i, line in enumerate(rows)]
            remaining = remaining[len(part) :]
        else:
            break
        groups.append((line, parts))
    if row != len(rows) or len(groups) != len(joined):
        return [(line, [(i, 0)]) for i, line in enumerate(rows)]
    return groups


def cell_width(char):
    return 0 if combining(char) else 2 if east_asian_width(char) in "WF" else 1


def columns(text):
    return sum(map(cell_width, text))


def visible_targets(rows, joined, cwd):
    for line, parts in logical_rows(rows, joined):
        for start, label, target in targets_in(line, cwd):
            row, offset = next(pair for pair in reversed(parts) if pair[1] <= start)
            yield row, columns(line[offset:start]), label, target


def hint_labels(count):
    alphabet = "asdfghjklqwertyuiopzxcvbnm"
    length = 1
    while len(alphabet) ** length < count:
        length += 1
    return ("".join(chars) for chars in product(alphabet, repeat=length))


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
    width, height, style = (
        tmux(
            "display-message",
            "-p",
            "-t",
            pane,
            "#{pane_width} #{pane_height} #{window-active-style}",
            capture_output=True,
            text=True,
        )
        .stdout.rstrip("\n")
        .split(maxsplit=2)
    )
    tmux(
        "display-popup",
        "-c",
        client,
        "-t",
        pane,
        "-E",
        "-B",
        "-s",
        style,
        "-x",
        "#{popup_pane_left}",
        "-y",
        "#{popup_pane_bottom}",
        "-w",
        width,
        "-h",
        height,
        "-d",
        "#{pane_current_path}",
        script,
        mode,
        pane,
    )


def hint_positions(rows, targets, width):
    protected = set()
    occupied = set()
    for row, col, label, _ in targets:
        for offset in range(col, col + columns(label)):
            extra_rows, cell = divmod(offset, width)
            if row + extra_rows < len(rows):
                protected.add((row + extra_rows, cell))

    for key, (row, col, label, target) in zip(
        hint_labels(len(targets)), targets, strict=False
    ):
        size = len(key) + 2
        after = col + columns(label)
        adjacent = (col - size, after)
        nearby = (*range(col - size - 1, -1, -1), *range(after + 1, width - size + 1))
        fallback = (
            *range(min(col, width - size), width - size + 1),
            *range(width - size + 1),
        )
        for positions, blocked in (
            (adjacent + nearby, occupied | protected),
            (fallback, occupied),
        ):
            for position in positions:
                if not 0 <= position <= width - size:
                    continue
                cells = {(row, i) for i in range(position, position + size)}
                if not cells & blocked:
                    occupied.update(cells)
                    yield key, row, position, label, target
                    break
            else:
                continue
            break


def styled_text(line):
    parts = []
    end = 0
    for match in SGR.finditer(line):
        parts.extend((UNSAFE_TEXT.sub("", line[end : match.start()]), match[0]))
        end = match.end()
    parts.append(UNSAFE_TEXT.sub("", line[end:]))
    return "".join(parts)


def hint_style(foreground, background):
    colors = []
    for value, code, fallback in ((foreground, 38, 30), (background, 48, 43)):
        if HEX_COLOR.fullmatch(value):
            rgb = ";".join(str(int(value[i : i + 2], 16)) for i in (1, 3, 5))
            colors.append(f"{code};2;{rgb}")
        else:
            colors.append(str(fallback))
    return f"\x1b[0;1;{';'.join(colors)}m"


def pane_frame(styled_rows):
    # tmux emits style changes across rows, not a fresh style per row.
    return ["\x1b[0m\x1b[2J"] + [
        f"\x1b[{row};1H{styled_text(line)}" for row, line in enumerate(styled_rows, 1)
    ]


def choose(rows, styled_rows, targets, highlight):
    fd = sys.stdin.fileno()
    settings = termios.tcgetattr(fd)
    typed = ""
    base = pane_frame(styled_rows)
    try:
        tty.setraw(fd)
        sys.stdout.write("\x1b[?25l\x1b[?7l")
        while True:
            width, height = os.get_terminal_size(fd)
            visible = [item for item in targets if item[0] < height and item[1] < width]
            hints = list(hint_positions(rows, visible, width))
            badges = [
                f"\x1b[{row + 1};{col + 1}H{highlight}[{key}]\x1b[0m"
                for key, row, col, _, _ in hints
                if key.startswith(typed)
            ]
            sys.stdout.write("".join(base[: height + 1] + badges))
            sys.stdout.flush()
            key = os.read(fd, 1)
            if key in (b"", b"\x1b", b"\x03"):
                return None
            if key in (b"\x7f", b"\b"):
                typed = typed[:-1]
            elif key.isalpha():
                attempt = typed + key.decode("ascii").lower()
                for hint, _, _, label, target in hints:
                    if hint == attempt:
                        return label, target
                typed = (
                    attempt
                    if any(hint.startswith(attempt) for hint, *_ in hints)
                    else ""
                )
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, settings)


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
    def capture(flags):
        return (
            tmux(
                "capture-pane",
                flags,
                "-t",
                pane,
                capture_output=True,
                text=True,
                errors="replace",
            )
            .stdout.removesuffix("\n")
            .split("\n")
        )

    styled_rows = capture("-peN")
    rows = [SGR.sub("", styled_text(line)) for line in styled_rows]
    targets = list(visible_targets(rows, capture("-pJ"), Path.cwd()))
    if not targets:
        notify("Link picker: no links or existing paths found")
        return
    highlight = hint_style(option("hint-fg"), option("hint-bg"))
    selected = choose(rows, styled_rows, targets, highlight)
    if selected is not None:
        label, target = selected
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
    except (OSError, termios.error) as error:
        notify(f"Link picker: {mode} failed ({error})")


if __name__ == "__main__":
    main()

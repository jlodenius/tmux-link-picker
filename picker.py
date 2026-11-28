#!/usr/bin/env python3
import curses
import os
import re
import shlex
import shutil
import subprocess
import sys
from itertools import product
from pathlib import Path
from unicodedata import combining, east_asian_width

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
            target = existing_path(value, cwd)
            if not target and bare:
                value = clean_url(value)
                if value not in ("", ".", "..", "/", "~"):
                    target = existing_path(value, cwd)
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
    width, height = tmux(
        "display-message",
        "-p",
        "-t",
        pane,
        "#{pane_width} #{pane_height}",
        capture_output=True,
        text=True,
    ).stdout.split()
    tmux(
        "display-popup",
        "-c",
        client,
        "-t",
        pane,
        "-E",
        "-B",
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
    occupied = set()
    for key, (row, col, label, target) in zip(
        hint_labels(len(targets)), targets, strict=False
    ):
        size = len(key) + 2
        end = min(columns(rows[row]), width)
        before = max(0, col - size)
        after = col + columns(label)
        options = []
        cell = gap = 0
        for char in rows[row]:
            cell += cell_width(char)
            if cell > col:
                break
            gap = gap + 1 if char == " " else 0
        if gap >= size:
            options.append(before)
        if after >= end:
            options.append(after)
        options.append(min(col, width - size))
        options.extend(range(col, width - size + 1))
        options.extend(range(min(col - 1, width - size), -1, -1))
        for position in options:
            cells = {(row, i) for i in range(position, position + size)}
            if 0 <= position <= width - size and not (cells & occupied):
                occupied.update(cells)
                yield key, row, position, label, target
                break


def choose(screen, rows, targets):
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    highlight = curses.A_REVERSE | curses.A_BOLD
    if curses.has_colors():
        curses.init_pair(1, curses.COLOR_BLACK, curses.COLOR_YELLOW)
        highlight = curses.color_pair(1) | curses.A_BOLD
    typed = ""
    while True:
        height, width = screen.getmaxyx()
        visible = [item for item in targets if item[0] < height and item[1] < width]
        hints = list(hint_positions(rows, visible, width))
        screen.erase()
        for row, line in enumerate(rows[:height]):
            try:
                screen.addnstr(row, 0, line, width)
            except curses.error:
                pass
        for key, row, col, _, _ in hints:
            if key.startswith(typed):
                try:
                    screen.addstr(row, col, f"[{key}]", highlight)
                except curses.error:
                    pass
        screen.refresh()
        key = screen.get_wch()
        if key == curses.KEY_RESIZE:
            typed = ""
        elif key == "\x1b":
            return None
        elif key in (curses.KEY_BACKSPACE, "\x7f", "\b"):
            typed = typed[:-1]
        elif isinstance(key, str) and key.isascii() and key.isalpha():
            attempt = typed + key.lower()
            for hint, _, _, label, target in hints:
                if hint == attempt:
                    return label, target
            if any(hint.startswith(attempt) for hint, *_ in hints):
                typed = attempt
            else:
                typed = ""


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

    rows = capture("-pN")
    targets = list(visible_targets(rows, capture("-pJ"), Path.cwd()))
    if not targets:
        notify("Link picker: no links or existing paths found")
        return
    curses.set_escdelay(25)
    selected = curses.wrapper(choose, rows, targets)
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
    except (OSError, curses.error) as error:
        notify(f"Link picker: {mode} failed ({error})")


if __name__ == "__main__":
    main()

"""Measure time to the first artwork byte with bounded local PTY replies."""

import argparse
import errno
import fcntl
import os
from pathlib import Path
import pty
import select
import statistics
import struct
import subprocess
import termios
import time

QUERY = b"\x1b_Gi=31,s=1,v=1,a=q,t=d,f=24;AAAA\x1b\\\x1b[>q\x1b[c"
DA = b"\x1b[?63;1;2;4;6;9;15;17;22;28c"
CASES = {
    "characters": ("characters", None),
    "auto": ("characters", None),
    "kitty": ("kitty", b"\x1b_Gi=31;OK\x1b\\" + DA),
    "iterm2": ("iterm2", b"\x1bP>|iTerm2 3.5.0\x1b\\" + DA),
    "sixel": ("sixel", DA),
    "timeout": ("characters", b""),
}


def sample(binary, mode, reply):
    master, slave = pty.openpty()
    out = bytearray()
    first = None
    sent = False
    try:
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("4H", 24, 80, 640, 384))
        args = [binary, "image", "examples/ridge.png", "--graphics", mode]
        start = time.monotonic()
        with subprocess.Popen(args, env={"TERM": "xterm-256color"}, stdin=slave,
                              stdout=slave, stderr=subprocess.PIPE) as proc:
            try:
                os.close(slave)
                slave = None
                while True:
                    left = 3 - (time.monotonic() - start)
                    if left <= 0 or not select.select([master], [], [], left)[0]:
                        raise RuntimeError(f"{mode} stalled")
                    try:
                        block = os.read(master, 65536)
                    except OSError as error:
                        if error.errno != errno.EIO:
                            raise
                        break
                    if not block:
                        break
                    out.extend(block)
                    if reply is not None and not sent:
                        if len(out) < len(QUERY):
                            continue
                        if not out.startswith(QUERY):
                            raise RuntimeError("Missing terminal query")
                        del out[:len(QUERY)]
                        sent = True
                        if reply:
                            os.write(master, reply)
                    if out and first is None:
                        first = time.monotonic()
                if proc.wait(timeout=2) or proc.stderr.read() or first is None or sent != (reply is not None):
                    raise RuntimeError(f"Unexpected {mode} result")
            finally:
                if proc.poll() is None:
                    proc.kill()
    finally:
        os.close(master)
        if slave is not None:
            os.close(slave)
    return bytes(out), (first - start) * 1000


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--runs", type=int, default=11)
    args = parser.parse_args()
    if not 1 <= args.runs <= 201:
        parser.error("Choose 1 to 201 runs per case.")
    binary = args.binary.resolve(strict=True)
    expected = {mode: sample(binary, mode, None)[0] for mode in sorted({target for target, _ in CASES.values()})}
    readings = {case: [] for case in CASES}
    for i in range(args.runs):
        for case in (CASES if i % 2 == 0 else reversed(CASES)):
            target, reply = CASES[case]
            art, ms = sample(binary, case if reply is None else "probe", reply)
            if art != expected[target]:
                raise RuntimeError(f"{case} output differs from {target}")
            readings[case].append(ms)
    print(f"Median to first artwork byte, {args.runs} launches per case")
    for case, values in readings.items():
        print(f"{case:12} {statistics.median(values):8.3f} ms")


if __name__ == "__main__":
    main()

"""Benchmark prebuilt Glyphbolt binaries. Run from the repository root."""
import argparse
import base64
import json
import math
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# A breach must exceed both thresholds. Times are in ms, sizes in KiB.
LIMITS = {"median_ms": (0.25, 0.15), "rss_kib": (0.25, 512)}
ROUNDS = 3
SAMPLES = 50


def linux_rss(command, expected):
    # GNU time spawns the target from a small process, avoiding Python's RSS floor.
    with tempfile.NamedTemporaryFile() as report:
        result = subprocess.run(
            ["/usr/bin/time", "-o", report.name, "-f", "%M", *command],
            stdin=subprocess.DEVNULL, capture_output=True, timeout=5, check=True,
        )
        if result.stdout != expected or result.stderr:
            raise RuntimeError("Unexpected output during RSS measurement")
        return int(report.read())


def measure(binary, expected, args=()):
    # The files avoid blocking if a broken CLI writes more than a pipe can hold.
    with open(os.devnull, "rb") as stdin, tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        actions = [(os.POSIX_SPAWN_DUP2, f.fileno(), n) for n, f in enumerate((stdin, out, err))]
        start = time.perf_counter_ns()
        pid = os.posix_spawn(str(binary), ["glyphbolt", *args], os.environ, file_actions=actions)
        _, status, usage = os.wait4(pid, 0)
        ms = (time.perf_counter_ns() - start) / 1e6
        out.seek(0)
        if status or err.tell() or out.read(len(expected) + 1) != expected:
            raise RuntimeError(f"Invalid benchmark output or exit status from {binary}")
        rss = linux_rss([binary.resolve(), *args], expected) if sys.platform == "linux" else usage.ru_maxrss / 1024
        return ms, rss


def summarize(samples, size):
    times, memory = zip(*samples)
    return {
        "median_ms": statistics.median(times),
        "p95_ms": sorted(times)[math.ceil(len(times) * 0.95) - 1],
        "rss_kib": statistics.median(memory),
        "binary_kib": size / 1024,
    }


def regressions(rounds):
    def exceeded(pair, key, ratio, floor):
        base = pair["base"][key]
        return pair["candidate"][key] - base > max(base * ratio, floor)

    return [key for key, (ratio, floor) in LIMITS.items()
            if sum(exceeded(r, key, ratio, floor) for r in rounds) >= 2]


def benchmark(paths, workload="startup-v2", fixture_name="startup.txt", args=()):
    samples = {name: [] for name in paths}
    rounds = []
    order = list(paths)
    expected = {}
    for name, path in paths.items():
        fixture = path.parent / "benchmarks" / fixture_name
        # The first baseline predates the fixture.
        if name == "base" and workload == "startup-v2" and not fixture.exists():
            expected[name] = b"Glyphbolt (development build)\n"
        else:
            expected[name] = fixture.read_bytes()
            if fixture.suffix == ".b64":
                # Keep terminal control sequences out of the fixture on disk.
                expected[name] = base64.b64decode(expected[name].strip(), validate=True)
    for name in order:
        for _ in range(5):
            measure(paths[name], expected[name], args)
    for _ in range(ROUNDS):
        for i in range(SAMPLES):
            for name in (order if i % 2 == 0 else order[::-1]):
                samples[name].append(measure(paths[name], expected[name], args))
        rounds.append({k: summarize(v[-SAMPLES:], paths[k].stat().st_size)
                       for k, v in samples.items()})
    return {
        "workload": workload,
        "platform": platform.platform(),
        "samples_ms_kib": samples,
        "rounds": rounds,
        "summary": {k: summarize(v, paths[k].stat().st_size) for k, v in samples.items()},
        "regressions": regressions(rounds) if "base" in paths and workload == "startup-v2" else [],
    }


def print_summary(title, result):
    print(f"### {title} · {ROUNDS * SAMPLES} timed launches per build")
    print("\n| Metric | Base | Candidate | Change |")
    print("| --- | ---: | ---: | ---: |")
    summary = result["summary"]
    for key, value in summary["candidate"].items():
        base = summary.get("base", {}).get(key)
        before, delta = (f"{base:.3f}", f"{value / base - 1:+.1%}") if base else ("—" if base is None else "0", "—")
        print(f"| {key} | {before} | {value:.3f} | {delta} |")


def comparable_builds(paths, fixture, *sources):
    builds = {k: path for k, path in paths.items()
              if (path.parent / "benchmarks" / fixture).exists()}
    for source in sources:
        if "base" not in builds or "candidate" not in builds:
            break
        before = builds["base"].parent / source
        after = builds["candidate"].parent / source
        if not before.is_file() or before.read_bytes() != after.read_bytes():
            del builds["base"]
    return builds


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--base", type=Path)
    args = parser.parse_args()
    paths = {"base": args.base} if args.base else {}
    paths["candidate"] = args.candidate
    result = benchmark(paths)
    result.update(revision=os.getenv("GITHUB_SHA"), base=os.getenv("BASE_SHA"),
                  compiler=os.getenv("BLOOD_VERSION"))
    # Compare the same input, with each revision's own expected output.
    banner = ("banner", "--width", "80", "--no-colour")
    workloads = {
        "banner": ("ASCII banner (80 columns)", (), (*banner, "Glyphbolt")),
        "unicode-banner": ("Unicode banner (40 columns)", (),
                           ("banner", "--width", "40", "--no-colour", "Go Ω界e\u0301👩🏽‍💻")),
        "keycaps": ("TOIlet file and banner (80 columns)", ("examples/keycaps.tlf",),
                    (*banner, "--font", "examples/keycaps.tlf", "Glyphbolt")),
        "drawing": ("Drawing script (38 × 11)", ("examples/bolt.draw",),
                    ("draw", "--input", "examples/bolt.draw", "--ascii", "--no-colour")),
        "radio": ("Drawing playback (25 × 9, 4 frames)", ("examples/radio.draw",),
                  ("draw", "--play", "--input", "examples/radio.draw", "--ascii", "--no-colour")),
        "flowchart": ("Mermaid flowchart (80 columns)", ("examples/publish.mmd",),
                      ("diagram", "--input", "examples/publish.mmd", "--width", "80", "--ascii", "--no-colour")),
        "labels": ("Multiline flowchart nodes (80 columns)", ("examples/labels.mmd",),
                   ("diagram", "--input", "examples/labels.mmd", "--width", "80", "--padding", "0",
                    "--ascii", "--no-colour")),
        "orders": ("Compound flowchart and multiline title (80 columns)", ("examples/orders.mmd",),
                   ("diagram", "--input", "examples/orders.mmd", "--width", "80", "--padding", "0",
                    "--ascii", "--no-colour")),
        "order-shapes": ("Flowchart shape attributes (80 columns)", ("examples/order-shapes.mmd",),
                         ("diagram", "--input", "examples/order-shapes.mmd", "--width", "80",
                          "--padding", "0", "--ascii", "--no-colour")),
        "frames": ("Named flowchart frames (80 columns)", ("examples/frames.mmd",),
                   ("diagram", "--input", "examples/frames.mmd", "--width", "80", "--padding", "0",
                    "--ascii", "--no-colour")),
        "sequence": ("Mermaid sequence diagram (80 columns)", ("examples/build.mmd",),
                     ("diagram", "--input", "examples/build.mmd", "--width", "80", "--ascii", "--no-colour")),
        "handoff": ("Worker handoff sequence (80 columns)", ("examples/handoff.mmd",),
                    ("diagram", "--input", "examples/handoff.mmd", "--width", "80", "--padding", "0",
                     "--ascii", "--no-colour")),
        "entity": ("Mermaid entity relationships (80 columns)", ("examples/catalogue.mmd",),
                   ("diagram", "--input", "examples/catalogue.mmd", "--width", "80", "--ascii", "--no-colour")),
        "animation": ("Seeded slide (40 × 5, 12 frames)", ("benchmarks/banner.txt",),
                      ("animate", "--input", "benchmarks/banner.txt", "--width", "40", "--frames", "12",
                       "--seed", "7", "--effect", "slide", "--no-colour")),
        "effects": ("Rain and pour (40 × 9, 24 frames)", ("benchmarks/banner.txt",),
                    ("animate", "--input", "benchmarks/banner.txt", "--width", "40", "--height", "9",
                     "--text-anchor", "s", "--frames", "6", "--effect", "rain,pour", "--loops", "2",
                     "--seed", "7", "--no-colour")),
        "lighting": ("Light effects (9 × 1, 28 frames)", (),
                     ("animate", "Glyphbolt", "--width", "9", "--frames", "7", "--effect",
                      "colorshift,highlight,sweep,waves", "--seed", "7", "--no-colour")),
        "projections": ("Projected text effects (9 × 3, 28 frames)", (),
                        ("animate", "Glyphbolt", "--width", "9", "--height", "3", "--text-anchor", "s",
                         "--frames", "7", "--seed", "7", "--no-colour", "--effect",
                         "beams,laseretch,spotlights,synthgrid")),
        "codes": ("Code streams and corrections (5 × 4, 20 frames)", (),
                  ("animate", "Glyph\nbolt", "--width", "5", "--height", "4", "--text-anchor", "s",
                   "--frames", "5", "--seed", "7", "--no-colour", "--effect",
                   "binarypath,decrypt,errorcorrect,matrix")),
        "signal": ("Print, unstable and VHS tape (5 × 4, 15 frames)", (),
                   ("animate", "Glyph\nbolt", "--width", "5", "--height", "4", "--text-anchor", "s",
                    "--frames", "5", "--seed", "7", "--no-colour", "--effect", "print,unstable,vhstape")),
        "gravity": ("Gravity effects (5 × 4, 28 frames)", (),
                    ("animate", "Glyph\nbolt", "--width", "5", "--height", "4", "--text-anchor", "s",
                     "--frames", "7", "--seed", "7", "--no-colour", "--effect",
                     "blackhole,bouncyballs,bubbles,crumble")),
        "formations": ("Orbit and swarm effects (9 × 5, 21 frames)", (),
                       ("animate", "Glyphbolt", "--width", "9", "--height", "5", "--text-anchor", "s",
                        "--frames", "7", "--seed", "7", "--no-colour", "--effect", "orbittingvolley,rings,swarm")),
        "arrivals": ("Scrolling, slicing and spraying (5 × 4, 21 frames)", (),
                     ("animate", "Glyph\nbolt", "--width", "5", "--height", "4", "--text-anchor", "s",
                      "--frames", "7", "--seed", "7", "--no-colour", "--effect", "overflow,slice,spray")),
        "atmosphere": ("Flames, fireworks, smoke and lightning (5 × 4, 28 frames)", (),
                       ("animate", "Glyph\nbolt", "--width", "5", "--height", "4", "--text-anchor", "s",
                        "--frames", "7", "--seed", "7", "--no-colour", "--effect", "burn,fireworks,smoke,thunderstorm")),
        "configured": ("Configured matrix trails (9 × 5, 9 frames)", (),
                       ("animate", "Glyphbolt", "--width", "9", "--height", "5", "--text-anchor", "s",
                        "--frames", "9", "--seed", "7", "--no-colour", "--effect", "matrix", "--fx-trail", "2")),
        "plugin": ("Local text effect (17 × 6, 9 frames)", ("examples/arc.effect",),
                   ("animate", "Glyphbolt", "--width", "17", "--height", "6", "--text-anchor", "s",
                    "--frames", "9", "--seed", "7", "--no-colour", "--plugin", "examples/arc.effect",
                    "--fx-rise", "6", "--fx-drift", "4")),
        "replay": ("Terminal recording (9 × 3, 18 frames)", ("examples/bolt.gbr",),
                   ("replay", "examples/bolt.gbr", "--no-colour")),
        "svg-export": ("PNG to SVG (8 × 2)", ("examples/ridge.png",),
                       ("image", "examples/ridge.png", "--width", "8", "--format", "svg")),
        "gif-export": ("Timed drawing to GIF (4 frames)", ("examples/radio.draw",),
                       ("draw", "--play", "--input", "examples/radio.draw", "--format", "gif", "--plays", "3")),
        "webp-export": ("APNG to WebP (8 columns, 2 frames)", ("examples/flight.png",),
                        ("image", "examples/flight.png", "--play", "--width", "8", "--frames", "2",
                         "--format", "webp")),
        "fire": ("Seeded fire (40 × 12, frame 15)", (),
                 ("simulate", "fire", "--width", "40", "--height", "12", "--seed", "7",
                  "--intensity", "70", "--snapshot", "15", "--ascii", "--no-colour")),
        "drip": ("Dripping BLOOD (40 × 12, frame 15)", (),
                 ("simulate", "drip", "--width", "40", "--height", "12", "--seed", "7",
                  "--snapshot", "15", "--ascii", "--no-colour")),
        "image": ("PNG to ASCII (80 × 20)", ("examples/ridge.png",),
                  ("image", "examples/ridge.png", "--width", "80", "--ascii", "--no-colour")),
        "preview": ("Balanced PNG preview with preprocessing (24 columns)", ("examples/ridge.png",),
                    ("image", "examples/ridge.png", "--effort", "balanced", "--preprocess", "on",
                     "--ascii", "--no-colour", "--width", "24")),
        "watch": ("Watch the initial PNG (24 columns)", ("examples/ridge.png",),
                  ("image", "examples/ridge.png", "--watch", "--frames", "1", "--width", "24", "--ascii", "--no-colour")),
        "viewport": ("PNG at the lower right (64 × 16 viewport)", ("examples/ridge.png",),
                     ("image", "examples/ridge.png", "--width", "32", "--viewport", "64x16",
                      "--canvas-anchor", "se", "--ascii", "--no-colour")),
        "flight": ("APNG playback (32 × 7, 8 frames)", ("examples/flight.png",),
                   ("image", "examples/flight.png", "--play", "--frames", "8", "--width", "32",
                    "--ascii", "--no-colour")),
        "sixel": ("Flight to Sixel (64 × 28 pixels)", ("examples/flight.png",),
                  ("image", "examples/flight.png", "--graphics", "sixel")),
        "sheet": ("Labelled PNG and SVG sheet (79 columns)", ("examples/ridge.png", "examples/beacon.svg"),
                  ("image", "examples/ridge.png", "examples/beacon.svg", "--grid", "2", "--width", "79",
                   "--frame", "--labels", "--centre-x", "--ascii", "--no-colour")),
        "diffusion": ("PNG with automatic contrast and diffusion (80 × 20)", ("examples/ridge.png",),
                      ("image", "examples/ridge.png", "--width", "80", "--ramp", " @",
                       "--auto-contrast", "--dither", "diffusion", "--no-colour")),
        "truetype": ("PNG with TrueType shapes (64 × 16)", ("examples/ridge.png", "tests/images/shapes.ttf"),
                     ("image", "examples/ridge.png", "--font", "tests/images/shapes.ttf",
                      "--glyphs", " .AILORT", "--width", "64", "--no-colour")),
        "svg": ("SVG to ASCII (72 × 18)", ("examples/beacon.svg",),
                ("image", "examples/beacon.svg", "--width", "72", "--ascii", "--no-colour")),
    }
    for name, (_, sources, arguments) in workloads.items():
        extension = {"gif-export": "gif", "webp-export": "webp", "sixel": "b64"}.get(name, "txt")
        # The two order diagrams use different syntax for the same artwork.
        fixture = "orders.txt" if name == "order-shapes" else f"{name}.{extension}"
        builds = comparable_builds(paths, fixture, *sources)
        if "candidate" in builds:
            flags = tuple(str(paths["candidate"].parent / arg) if arg in sources else arg
                          for arg in arguments)
            result[name] = benchmark(builds, f"{name}-v1", fixture, flags)
    Path("performance.json").write_text(json.dumps(result, indent=2) + "\n")
    print_summary("CLI startup", result)
    for name, (title, _, _) in workloads.items():
        if name in result:
            print()
            print_summary(title, result[name])
    if result["regressions"]:
        print("\nRegression in " + ", ".join(result["regressions"]))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

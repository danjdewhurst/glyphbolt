"""Compare row-worker budgets on one release build from the repository root."""
import os
import tempfile
from pathlib import Path

from compare import measure, summarize


def main():
    binary = Path("glyphbolt").resolve()
    # Every 16 × 32 input rectangle maps to one cell. Move the stripes
    # between rows so an out-of-order band is visible in the output.
    white = bytes([255]) * 16
    black = bytes(16)
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "bands.pgm"
        rows = [[(x + y) % 11 < 5 for x in range(128)] for y in range(64)]
        source.write_bytes(b"P5\n2048 2048\n255\n" + b"".join(
            b"".join(white if cell else black for cell in row) * 32 for row in rows
        ))
        expected = b"".join(bytes(64 if cell else 32 for cell in row).rstrip() + b"\n" for row in rows)
        flags = ("image", str(source), "--ascii", "--no-colour", "--width", "128")
        counts = (1, 2, 4, 8)
        samples = {n: [] for n in counts}
        for i in range(-2, 31):
            for n in (counts if i % 2 == 0 else reversed(counts)):
                sample = measure(binary, expected, (*flags, "--threads", str(n)))
                if i >= 0:
                    samples[n].append(sample)
    print("BLOOD_THREADS", os.environ.get("BLOOD_THREADS", "unset"))
    for n, values in samples.items():
        print("Limit", n, len(values), "runs,", summarize(values, binary.stat().st_size))


if __name__ == "__main__":
    main()

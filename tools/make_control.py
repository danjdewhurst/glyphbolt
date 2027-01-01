"""Write one uncompressed Glyphbolt .flc table to stdout with Python 3.10+.

Choose the encoding of the original input bytes. This tool excludes vendor
extensions such as CP932. Banners need a font containing the decoded glyphs.
"""

import argparse
from itertools import chain, product
import sys


MODES = {"hz": "h", "shift-jis": "j", "iso-2022-jp": "g L 0"}
GRAPHIC = range(0x21, 0x7F)


def candidates(encoding):
    """Yield distinct FIGlet codes and the exact bytes that select them."""
    if encoding == "hz":
        # In HZ a leading tilde starts an escape. A trailing tilde is data.
        for a, b in product(range(0x21, 0x7E), GRAPHIC):
            yield a << 8 | b, b"~{" + bytes((a, b)) + b"~}"
    elif encoding == "shift-jis":
        for b in range(0xA1, 0xE0):  # Single-byte half-width katakana.
            yield b, bytes((b,))
        leads = chain(range(0x81, 0xA0), range(0xE0, 0xF0))
        trails = chain(range(0x40, 0x7F), range(0x80, 0xFD))
        for a, b in product(leads, trails):
            yield a << 8 | b, bytes((a, b))
    else:
        # FIGlet puts the ISO 2022 designator above the character bytes.
        # Keep JIS X 0208-1978 and 1983 distinct, then add JIS Roman.
        for tag, a, b in product(b"@B", GRAPHIC, GRAPHIC):
            yield tag << 16 | a << 8 | b, b"\x1b$" + bytes((tag, a, b)) + b"\x1b(B"
        for b in GRAPHIC:
            yield ord("J") << 16 | b, b"\x1b(J" + bytes((b,)) + b"\x1b(B"


def control(encoding):
    lines = ["flc2a", MODES[encoding]]
    previous = -1
    for key, data in candidates(encoding):
        try:
            char = data.decode(encoding)
        except UnicodeDecodeError:
            continue  # Leave unassigned codes unmapped.
        if key <= previous or len(char) != 1:
            raise ValueError(f"Ambiguous {encoding} mapping at 0x{key:X}")
        previous = key
        lines.append(f"0x{key:X} 0x{ord(char):X}")
    table = ("\n".join(lines) + "\n").encode("ascii")
    if len(table) > 262_144 or len(lines) - 2 > 65_536:
        raise ValueError("The table exceeds Glyphbolt's control file limits.")
    return table


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        allow_abbrev=False,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='table=$(mktemp) && python3 %(prog)s shift-jis > "$table"',
    )
    parser.add_argument("encoding", type=str.lower, choices=MODES)
    if len(sys.argv) != 2 or not sys.argv[1].isprintable():
        parser.error("Supply exactly one encoding.")
    args = parser.parse_args()
    try:
        # Catch deferred write errors here, including on a closed pipe.
        with sys.stdout.buffer as out:
            out.write(control(args.encoding))
    except BrokenPipeError:
        pass
    except OSError:
        parser.exit(1, "Could not write the control table to stdout.\n")
    except (LookupError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

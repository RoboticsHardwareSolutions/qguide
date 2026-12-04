#!/usr/bin/env python3
"""Generate QElectroTech connector elements for a PCB from a pin table.

Usage (from the repository root):
    python3 el_gen/gen_board_connectors.py el_gen/boards/<board>.py [--out DIR] [--prune] [--dry-run]

The board file (see el_gen/boards/pgv_pcb.py) lists every connector of the
board with its pins. This script draws each connector in the house style of
the comitas collections: one element per connector, no terminals, body of a
pluggable terminal block with one crenellation per pin, a stub with a "V"
under every pin, the two silkscreen lines under the body, vertical
"N SIGNAL" labels inside the body, the reference at the top left and
label/designation dynamic texts at the right.

Pins are laid out by physical column of the 2-row header (1 | n, 2 | n-1 ...)
so every circuit (H/L, 24V/GND) sits together; single-row and odd pin counts
go 1..n. A board file may set PIN_ORDER = "numeric", and a connector entry may
carry a 5th dict with per-connector overrides:
    ("C11", "c11.elmt", "C11 CHARGE", {...}, {"order": [1, 2, 11, 12, 13, 14],
                                           "colors": {1: "red", 2: "blue"}})
"order" lists the pins left to right, "colors" paints the stub of a pin with
a QET color name (black, red, blue, green, ...).

Rules that are easy to get wrong (details in CLAUDE.md):
  * uuid is derived from the board key, the reference and REVISION. Bump
    REVISION in the board file whenever anything changes: QET caches element
    pictures and panel icons by uuid, an unchanged uuid keeps the old drawing.
  * width/height/hotspot are integers, multiples of 10, and the static
    drawing is clipped to that rectangle by QET.
"""
import argparse
import importlib.util
import math
import os
import re
import sys
import uuid as uuidlib
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

sys.dont_write_bytecode = True  # do not litter boards/ with __pycache__
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERSION = "0.100.0"
NS_ELEMENTS = uuidlib.UUID("5f1e0a7c-3b1d-4c2e-9a6e-0d7f2b4c6e11")
NS_TEXTS = uuidlib.UUID("5f1e0a7c-3b1d-4c2e-9a6e-0d7f2b4c6e12")

FONT6 = "Sans Serif,6,-1,5,50,0,0,0,0,0"
FONT6_DYN = "Sans Serif,6,-1,5,0,0,0,0,0,0,normal"
FONT8_DYN = "Sans Serif,8,-1,5,0,0,0,0,0,0,normal"
LINE_STYLE = "line-style:normal;line-weight:normal;filling:none;color:black"


# ---------------------------------------------------------------------------
# board file loading
# ---------------------------------------------------------------------------
def load_board(path):
    spec = importlib.util.spec_from_file_location("board", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for attr in ("OUT_DIR", "DESIGNATION", "DESCRIPTION", "MANUFACTURER", "CONNECTORS"):
        if not hasattr(mod, attr):
            sys.exit("board file %s lacks %s" % (path, attr))
    mod.board_key = os.path.splitext(os.path.basename(path))[0]
    mod.revision = str(getattr(mod, "REVISION", "1"))
    mod.masters = set(getattr(mod, "MASTERS", []))
    mod.pin_order = getattr(mod, "PIN_ORDER", "columns")
    out_dir = mod.OUT_DIR
    if not os.path.isabs(out_dir):
        out_dir = os.path.join(REPO_ROOT, out_dir)
    mod.out_dir = out_dir
    return mod


# ---------------------------------------------------------------------------
# geometry helpers
# ---------------------------------------------------------------------------
def num(v):
    """Format a coordinate the way QET does (no trailing zeros)."""
    v = round(float(v), 2)
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return ("%.2f" % v).rstrip("0")


def text_width(text):
    """Rough width in scene units of a 6pt text (8px sans font)."""
    w = 0.0
    for ch in text:
        if ch == " ":
            w += 2.2
        elif ch.isdigit():
            w += 4.45
        elif ch == "+":
            w += 4.9
        elif ch in "-IL":
            w += 3.3
        elif ch.isupper():
            w += 5.6
        else:
            w += 4.6
    return w + 1.0


def pin_order(n):
    """Physical columns of a 2-row header: 1|n, 2|n-1 ...; single row: 1..n."""
    if n % 2:
        return list(range(1, n + 1))
    order = []
    for k in range(n // 2):
        order += [k + 1, n - k]
    return order


class Drawing(object):
    def __init__(self):
        self.items = []

    def line(self, x1, y1, x2, y2, color="black"):
        self.items.append(
            '        <line end1="none" end2="none" y1="%s" antialias="false" y2="%s" '
            'style="%s" x1="%s" length1="1.5" x2="%s" length2="1.5"/>'
            % (num(y1), num(y2), LINE_STYLE.replace("color:black", "color:" + color), num(x1), num(x2))
        )

    def text(self, x, y, text, rotation=0, font=FONT6):
        self.items.append(
            '        <text x="%s" y="%s" font="%s" rotation="%d" color="#000000" text="%s"/>'
            % (num(x), num(y), font, rotation, escape(text))
        )

    def dynamic_text(self, x, y, font, info, z, uid):
        self.items.append(
            '        <dynamic_text frame="false" rotation="0" text_from="ElementInfo" '
            'Valignment="AlignTop" font="%s" Halignment="AlignLeft" keep_visual_rotation="false" '
            'x="%s" y="%s" z="%d" uuid="%s" text_width="-1">\n'
            '            <text></text>\n'
            '            <info_name>%s</info_name>\n'
            '        </dynamic_text>' % (font, num(x), num(y), z, uid, info)
        )


# ---------------------------------------------------------------------------
# element builder
# ---------------------------------------------------------------------------
def build(board, ref, name, pins, kind, uid, opts=None):
    opts = opts or {}
    n = len(pins)
    if opts.get("order"):
        order = list(opts["order"])
        if sorted(map(str, order)) != sorted(map(str, pins)):
            sys.exit("%s: order %r does not match pins %r" % (ref, order, sorted(pins, key=str)))
    elif board.pin_order == "numeric" or not all(isinstance(p, int) for p in pins):
        order = sorted(pins, key=str)  # keys like "+" / "-" have no column order
    else:
        order = pin_order(n)
    colors = opts.get("colors", {})
    labels = dict((p, "%s %s" % (p, sig)) for p, sig in pins.items())  # pin keys: numbers or "+" / "-"
    max_len = max(text_width(labels[p]) for p in pins)

    x_l, x_r = -10.0 * n, 10.0 * n          # body edges
    y_bot = 21.5                            # body bottom
    anchor_y = y_bot - 4                    # baseline (lower end) of the pin labels
    y_top = min(-30.5, anchor_y - max_len - 12)
    y_top = math.floor(y_top - 0.5) + 0.5   # round down to an x.5 value
    cren_top = y_top - 5
    centers = [20.0 * k - 10.0 * (n - 1) for k in range(n)]

    d = Drawing()
    d.text(x_l + 5, y_top + 9, ref)                              # reference
    col_of = dict((p, k) for k, p in enumerate(order))            # column of each pin
    for k, p in enumerate(order):                                 # pin labels by column
        d.text(centers[k] + 3, anchor_y, labels[p], rotation=270)
    # body outline with one crenellation per pin
    pts = [(x_l, y_bot), (x_l, y_top)]
    for i, cx in enumerate(centers):
        flat_end = x_r if i == n - 1 else cx + 12.5
        if i:  # the previous cell's flat already ends where this slant starts
            pts.pop()
        pts += [(cx - 7.5, y_top), (cx - 2.5, cren_top), (cx + 2.5, cren_top),
                (cx + 2.5, y_top), (flat_end, y_top)]
    pts += [(x_r, y_bot), (x_l, y_bot)]
    for a, b in zip(pts, pts[1:]):
        d.line(a[0], a[1], b[0], b[1])
    # silkscreen lines
    d.line(x_l + 8, y_bot + 3, x_r - 6, y_bot + 3)
    d.line(x_l + 8, y_bot + 5, x_r - 6, y_bot + 5)
    # stubs with V marks (a pin may be painted, e.g. red for + and blue for -)
    for p in order:
        cx = centers[col_of[p]]
        color = colors.get(p, "black")
        d.line(cx, y_bot + 11, cx, y_bot, color)
        d.line(cx - 3, y_bot + 14, cx, y_bot + 11, color)
        d.line(cx, y_bot + 11, cx + 3, y_bot + 14, color)
    # dynamic texts
    d.dynamic_text(x_r + 12, y_top + 19, FONT8_DYN, "label", 1, dyn_uuid(uid, "label"))
    d.dynamic_text(x_r + 8, y_top + 40, FONT6_DYN, "designation", 2, dyn_uuid(uid, "designation"))

    # Picture rectangle (hotspot = position of the origin inside the picture).
    # QET reads these as integers, clips the rendering to width x height and
    # rounds the size up to a multiple of 10, so do the same here.
    x_min, x_max = x_l - 5, x_r + 75          # right margin: room for the dynamic texts
    y_min, y_max = math.floor(cren_top - 4), math.ceil(y_bot + 17)
    hotspot_x, hotspot_y = int(-x_min), int(-y_min)
    width = int(math.ceil((x_max - x_min) / 10.0) * 10)
    height = int(math.ceil((y_max - y_min) / 10.0) * 10)

    if kind == "master":
        kind_xml = ('    <kindInformations>\n'
                    '        <kindInformation name="type">coil</kindInformation>\n'
                    '    </kindInformations>')
    else:
        kind_xml = ('    <kindInformations>\n'
                    '        <kindInformation name="type">simple</kindInformation>\n'
                    '        <kindInformation name="state">Other</kindInformation>\n'
                    '        <kindInformation name="number">1</kindInformation>\n'
                    '    </kindInformations>')

    out = [
        '<definition type="element" link_type="%s" hotspot_x="%d" hotspot_y="%d" width="%d" height="%d" version="%s">'
        % (kind, hotspot_x, hotspot_y, width, height, VERSION),
        '    <uuid uuid="%s"/>' % uid,
        '    <names>',
        '        <name lang="en">%s</name>' % escape(name),
        '        <name lang="ru">%s</name>' % escape(name),
        '    </names>',
        kind_xml,
        '    <elementInformations>',
        '        <elementInformation name="description" show="1">%s</elementInformation>' % escape(board.DESCRIPTION),
        '        <elementInformation name="designation" show="1">%s</elementInformation>' % escape(board.DESIGNATION),
        '        <elementInformation name="manufacturer" show="1">%s</elementInformation>' % escape(board.MANUFACTURER),
        '    </elementInformations>',
        '    <description>',
    ]
    out.extend(d.items)
    out += ['    </description>', '</definition>']
    return "\n".join(out) + "\n"


def dyn_uuid(uid, role):
    base = uuidlib.UUID(uid.strip("{}"))
    return "{%s}" % uuidlib.uuid5(NS_TEXTS, "%s:%s" % (base, role))


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("board", help="board file, e.g. el_gen/boards/pgv_pcb.py")
    ap.add_argument("--out", help="output directory (default: OUT_DIR from the board file)")
    ap.add_argument("--prune", action="store_true",
                    help="delete cN_*.elmt in the output directory that the board file does not list")
    ap.add_argument("--dry-run", action="store_true", help="print what would be written")
    args = ap.parse_args()

    board = load_board(args.board)
    out_dir = args.out or board.out_dir
    if not args.dry_run and not os.path.isdir(out_dir):
        sys.exit("output directory does not exist: %s" % out_dir)

    written = set()
    for entry in board.CONNECTORS:
        ref, fname, name, pins = entry[:4]
        opts = entry[4] if len(entry) > 4 else {}
        kind = "master" if ref in board.masters else "slave"
        uid = "{%s}" % uuidlib.uuid5(NS_ELEMENTS, "%s:%s:%s" % (board.board_key, ref, board.revision))
        xml = build(board, ref, name, pins, kind, uid, opts)
        ET.fromstring(xml)  # well-formedness check
        written.add(fname)
        path = os.path.join(out_dir, fname)
        print("[dry-run] would write" if args.dry_run else "wrote", path)
        if not args.dry_run:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(xml)

    if args.prune:
        # ref-like names (c1_..., X12_...): connectors of this board that the table no longer lists
        for fname in sorted(os.listdir(out_dir)):
            if (fname.endswith(".elmt") and re.match(r"^[A-Za-z]+\d+_", fname)
                    and fname not in written):
                path = os.path.join(out_dir, fname)
                print("[dry-run] would remove" if args.dry_run else "removed", path)
                if not args.dry_run:
                    os.remove(path)


if __name__ == "__main__":
    main()

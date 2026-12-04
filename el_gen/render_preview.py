#!/usr/bin/env python3
"""Render QET .elmt files (lines, texts, dynamic texts, terminals) into one SVG sheet.

QET itself has no headless export in the 0.100 builds, so this approximates how
the elements look on a sheet: same coordinates, same text anchors (baseline-left,
Qt-clockwise rotation). Fonts differ from QET's, treat it as a layout check.

Usage:
    python3 el_gen/render_preview.py out.svg [--scale S] [--cols N] file.elmt ...
    macOS:  qlmanage -t -s 3000 -o <dir> out.svg      -> <dir>/out.svg.png
    Linux:  rsvg-convert -w 3000 out.svg -o out.png
"""
import sys
import xml.etree.ElementTree as ET

STYLE_DEFAULT = "line-style:normal;line-weight:normal;filling:none;color:black"


def parse_style(style):
    d = {}
    for part in (style or STYLE_DEFAULT).split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            d[k.strip()] = v.strip()
    return d


def font_attrs(font):
    # QET font string: family,pointSize,weight,italic,strike,underline,...
    parts = (font or "Sans Serif,6,-1,5,50,0,0,0,0,0").split(",")
    family = parts[0] if parts else "Sans Serif"
    size = float(parts[1]) if len(parts) > 1 else 6.0
    weight = "bold" if len(parts) > 2 and parts[2] not in ("-1", "50", "0", "") else "normal"
    return family, size, weight


def esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def render_element(defn, ox, oy, show_box=True):
    """Return list of SVG fragments for one element, origin (hotspot) at ox,oy."""
    out = []
    hs_x = float(defn.get("hotspot_x", 0))
    hs_y = float(defn.get("hotspot_y", 0))
    w = float(defn.get("width", 0))
    h = float(defn.get("height", 0))

    def X(x):
        return ox + float(x)

    def Y(y):
        return oy + float(y)

    if show_box:
        out.append(
            f'<rect x="{ox - hs_x}" y="{oy - hs_y}" width="{w}" height="{h}" fill="none" stroke="#bbbbbb" stroke-width="0.3" stroke-dasharray="1,1"/>'
        )
        out.append(f'<circle cx="{ox}" cy="{oy}" r="1" fill="#ff0000"/>')

    desc = defn.find("description")
    if desc is None:
        return out
    for item in desc:
        tag = item.tag
        if tag == "line":
            st = parse_style(item.get("style"))
            color = st.get("color", "black")
            if color.startswith("#"):
                pass
            elif color == "black":
                color = "#000000"
            lw = 0.6 if st.get("line-weight", "normal") == "normal" else 1.2
            dash = ' stroke-dasharray="1,1"' if st.get("line-style") == "dotted" else ""
            if st.get("line-style") == "dashed":
                dash = ' stroke-dasharray="2,1.5"'
            out.append(
                f'<line x1="{X(item.get("x1"))}" y1="{Y(item.get("y1"))}" x2="{X(item.get("x2"))}" y2="{Y(item.get("y2"))}" stroke="{color}" stroke-width="{lw}"{dash}/>'
            )
        elif tag in ("polygon", "polygone"):
            pts = []
            i = 1
            while item.get(f"x{i}") is not None:
                pts.append(f'{X(item.get(f"x{i}"))},{Y(item.get(f"y{i}"))}')
                i += 1
            st = parse_style(item.get("style"))
            fill = st.get("filling", "none")
            fill = "#000000" if fill == "black" else ("none" if fill == "none" else fill)
            closed = item.get("closed", "false") == "true"
            tagname = "polygon" if closed else "polyline"
            out.append(f'<{tagname} points="{" ".join(pts)}" fill="{fill}" stroke="#000000" stroke-width="0.6"/>')
        elif tag == "circle":
            d = float(item.get("diameter", 0))
            st = parse_style(item.get("style"))
            fill = st.get("filling", "none")
            fill = "#000000" if fill == "black" else fill
            out.append(
                f'<circle cx="{X(float(item.get("x", 0)) + d / 2)}" cy="{Y(float(item.get("y", 0)) + d / 2)}" r="{d / 2}" fill="{fill}" stroke="#000000" stroke-width="0.6"/>'
            )
        elif tag == "rect" or tag == "rectangle":
            st = parse_style(item.get("style"))
            fill = st.get("filling", "none")
            fill = "#000000" if fill == "black" else fill
            out.append(
                f'<rect x="{X(item.get("x"))}" y="{Y(item.get("y"))}" width="{item.get("width")}" height="{item.get("height")}" fill="{fill}" stroke="#000000" stroke-width="0.6"/>'
            )
        elif tag == "arc":
            out.append(
                f'<path d="M {X(item.get("x"))} {Y(item.get("y"))}" stroke="#000000" fill="none"/>'
            )
        elif tag == "text":
            fam, size, weight = font_attrs(item.get("font"))
            x = float(item.get("x", 0))
            y = float(item.get("y", 0))
            rot = float(item.get("rotation", 0))
            fs = size * 4 / 3.0  # pt -> scene units (approx)
            # Qt: anchor = baseline-left, QTransform::rotate (clockwise positive) == SVG rotate()
            tr = f' transform="rotate({rot} {X(x)} {Y(y)})"' if rot else ""
            out.append(
                f'<text x="{X(x)}" y="{Y(y):.2f}" font-family="{fam}" font-size="{fs:.2f}" font-weight="{weight}" fill="{item.get("color", "#000000")}"{tr}>{esc(item.get("text"))}</text>'
            )
        elif tag == "dynamic_text":
            fam, size, weight = font_attrs(item.get("font"))
            x = float(item.get("x", 0))
            y = float(item.get("y", 0))
            rot = float(item.get("rotation", 0))
            fs = size * 4 / 3.0
            t = item.find("text")
            info = item.find("info_name")
            txt = (t.text if t is not None and t.text else "") or (info.text if info is not None else "")
            col = "#777777" if item.get("text_from") != "UserText" else "#000000"
            tr = f' transform="rotate({rot} {X(x)} {Y(y)})"' if rot else ""
            if item.get("frame") == "true":
                out.append(
                    f'<rect x="{X(x)}" y="{Y(y)}" width="{max(len(txt), 1) * fs * 0.6:.1f}" height="{fs * 1.2:.1f}" fill="none" stroke="#777777" stroke-width="0.3"/>'
                )
            out.append(
                f'<text x="{X(x)}" y="{Y(y) + fs * 0.85:.2f}" font-family="{fam}" font-size="{fs:.2f}" font-weight="{weight}" fill="{col}"{tr}>{esc(txt)}</text>'
            )
        elif tag == "terminal":
            x = float(item.get("x", 0))
            y = float(item.get("y", 0))
            out.append(f'<circle cx="{X(x)}" cy="{Y(y)}" r="1.5" fill="none" stroke="#0077ff" stroke-width="0.5"/>')
        elif tag == "input" or tag == "infile":
            pass
    return out


def main():
    args = sys.argv[1:]
    scale = 3.0
    cols = 3
    if "--scale" in args:
        i = args.index("--scale")
        scale = float(args[i + 1])
        del args[i : i + 2]
    if "--cols" in args:
        i = args.index("--cols")
        cols = int(args[i + 1])
        del args[i : i + 2]
    out_path = args[0]
    files = args[1:]

    elems = []
    for f in files:
        root = ET.parse(f).getroot()
        name = ""
        for n in root.findall("names/name"):
            if n.get("lang") == "en":
                name = n.text or ""
        elems.append((f, root, name))

    pad = 14.0
    # compute cell sizes
    cells = []
    for f, root, name in elems:
        w = float(root.get("width", 0)) + pad * 2
        h = float(root.get("height", 0)) + pad * 2 + 10
        cells.append([w, h])
    # simple row packing
    rows = []
    cur = []
    for e, c in zip(elems, cells):
        cur.append((e, c))
        if len(cur) == cols:
            rows.append(cur)
            cur = []
    if cur:
        rows.append(cur)
    total_w = max(sum(c[0] for _, c in r) for r in rows)
    total_h = sum(max(c[1] for _, c in r) for r in rows)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_w * scale:.0f}" height="{total_h * scale:.0f}" viewBox="0 0 {total_w:.1f} {total_h:.1f}">',
        f'<rect x="0" y="0" width="{total_w:.1f}" height="{total_h:.1f}" fill="white"/>',
    ]
    y = 0.0
    for r in rows:
        x = 0.0
        rh = max(c[1] for _, c in r)
        for (f, root, name), (cw, ch) in r:
            hs_x = float(root.get("hotspot_x", 0))
            hs_y = float(root.get("hotspot_y", 0))
            ox = x + pad + hs_x
            oy = y + pad + 10 + hs_y
            parts.append(
                f'<text x="{x + pad}" y="{y + pad + 2}" font-family="Sans Serif" font-size="4" fill="#0066aa">{esc(f.split("/")[-1])} :: {esc(name)}</text>'
            )
            parts.extend(render_element(root, ox, oy))
            x += cw
        y += rh
    parts.append("</svg>")
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(parts))
    print("wrote", out_path, f"{total_w:.0f}x{total_h:.0f} units")


if __name__ == "__main__":
    main()

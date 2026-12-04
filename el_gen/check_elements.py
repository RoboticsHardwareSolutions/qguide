#!/usr/bin/env python3
"""Check QElectroTech .elmt files against the board-connector rules (see CLAUDE.md).

Usage:
    python3 el_gen/check_elements.py qlib/elements/comitas/pgv_pcb [more dirs or files ...]

Errors (exit code 1):
  * XML does not parse, root is not <definition type="element">
  * uuid missing or duplicated (definition uuids and dynamic-text uuids)
  * link_type="master" without kindInformation type=coil
  * link_type="slave" without type=simple / state=Other / number=1
  * drawing outside the picture rectangle (QET clips to width x height)
  * zero-length lines
Warnings: missing ru/en name, missing designation/description/manufacturer,
  width/height not a multiple of 10, rotated pin labels not starting with a number.
"""
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

SLAVE_KIND = {"type": "simple", "state": "Other", "number": "1"}


def check_file(path):
    errors, warnings, labels = [], [], []
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as e:
        return ["XML parse error: %s" % e], [], []

    name = os.path.basename(path)
    if root.tag != "definition" or root.get("type") != "element":
        return ["root is not <definition type=\"element\">"], [], []

    # --- identity -----------------------------------------------------------
    uuid_el = root.find("uuid")
    if uuid_el is None or not uuid_el.get("uuid"):
        errors.append("definition has no uuid")

    names = dict((n.get("lang"), n.text) for n in root.findall("names/name"))
    for lang in ("en", "ru"):
        if not names.get(lang):
            warnings.append("no %s name" % lang)

    infos = dict((i.get("name"), i.text) for i in root.findall("elementInformations/elementInformation"))
    for key in ("designation", "description", "manufacturer"):
        if not infos.get(key):
            warnings.append("elementInformation %s is empty" % key)

    # --- kind ---------------------------------------------------------------
    link_type = root.get("link_type", "simple")
    kind = dict((k.get("name"), (k.text or "").strip()) for k in root.findall("kindInformations/kindInformation"))
    if link_type == "master":
        if kind.get("type") != "coil":
            errors.append('master must have <kindInformation name="type">coil</kindInformation>')
    elif link_type == "slave":
        for key, value in SLAVE_KIND.items():
            if kind.get(key) != value:
                errors.append('slave kindInformation %s must be "%s", got %r' % (key, value, kind.get(key)))
    else:
        warnings.append('link_type=%r (not a master/slave element)' % link_type)

    # --- geometry -----------------------------------------------------------
    try:
        hsx, hsy = float(root.get("hotspot_x", 0)), float(root.get("hotspot_y", 0))
        w, h = float(root.get("width", 0)), float(root.get("height", 0))
    except ValueError:
        errors.append("hotspot/width/height are not numbers")
        hsx = hsy = w = h = 0
    for key in ("width", "height"):
        v = float(root.get(key, 0))
        if v % 10:
            warnings.append("%s=%g is not a multiple of 10" % (key, v))

    x0, x1, y0, y1 = -hsx, w - hsx, -hsy, h - hsy
    desc = root.find("description")
    if desc is None:
        errors.append("no <description>")
    else:
        for item in desc:
            tag = item.tag
            if tag == "line":
                try:
                    pts = [(float(item.get("x1")), float(item.get("y1"))), (float(item.get("x2")), float(item.get("y2")))]
                except (TypeError, ValueError):
                    errors.append("line without coordinates")
                    continue
                if pts[0] == pts[1]:
                    errors.append("zero-length line at %g,%g" % pts[0])
                for x, y in pts:
                    if not (x0 <= x <= x1 and y0 <= y <= y1):
                        errors.append("line point %g,%g outside picture rect" % (x, y))
            elif tag == "text":
                try:
                    x, y, rot = float(item.get("x", 0)), float(item.get("y", 0)), int(float(item.get("rotation", 0)))
                except ValueError:
                    errors.append("text without coordinates")
                    continue
                if not (x0 <= x <= x1 and y0 <= y <= y1):
                    errors.append("text %r at %g,%g outside picture rect" % (item.get("text"), x, y))
                text = item.get("text") or ""
                if rot == 270:
                    labels.append(text)
                    if not re.match(r"^(\d+|[+-]) ", text):  # "1 GND", "+ 48V", "- GND"
                        warnings.append("rotated label %r does not start with a pin number" % text)
                elif rot not in (0, 90, 180, 270):
                    warnings.append("text %r has rotation %d" % (text, rot))
            elif tag == "terminal":
                warnings.append("has a terminal (board connectors are drawn without terminals)")

    return errors, warnings, labels


def main():
    paths = []
    for arg in sys.argv[1:]:
        if os.path.isdir(arg):
            paths += sorted(glob.glob(os.path.join(arg, "*.elmt")))
        else:
            paths.append(arg)
    if not paths:
        sys.exit(__doc__)

    seen = {}
    failed = 0
    for path in paths:
        errors, warnings, labels = check_file(path)
        try:
            root = ET.parse(path).getroot()
            all_uuids = [root.find("uuid").get("uuid")] + [d.get("uuid") for d in root.iter("dynamic_text") if d.get("uuid")]
            for u in all_uuids:
                if u in seen:
                    errors.append("uuid %s already used in %s" % (u, os.path.basename(seen[u])))
                else:
                    seen[u] = path
            link_type = root.get("link_type", "simple")
            name = (root.findtext("names/name[@lang='en']") or "").strip()
        except Exception:
            link_type, name = "?", "?"
        status = "FAIL" if errors else ("warn" if warnings else "ok")
        print("%-4s %-42s %-6s %s" % (status, os.path.basename(path), link_type, name))
        if labels:
            print("       pins: " + " | ".join(labels))
        for e in errors:
            print("       ERROR  " + e)
            failed = 1
        for w in warnings:
            print("       warn   " + w)
    print("\n%d files, %s" % (len(paths), "errors found" if failed else "no errors"))
    sys.exit(failed)


if __name__ == "__main__":
    main()

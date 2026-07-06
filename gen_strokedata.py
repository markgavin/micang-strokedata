#!/usr/bin/env python3
"""Generate shared_engine/Module_StrokeData.xojo_code — compact, embedded stroke-order outlines
for every character in the vocabulary, for the animated stroke-order viewer.

Source: Make Me a Hanzi (graphics.txt) — stroke outlines + medians derived from the Arphic Kai
font, under the ARPHIC PUBLIC LICENSE (free to redistribute; attribution + license must ship).
Credit is shown in the app's About box.

Per stroke we keep BOTH the OUTLINE (the real Kai stroke shape, curves preserved) and the MEDIAN
(centerline). The app scanline-fills the outline for the exact 楷体 shape (Xojo's FillPath
mis-renders filled paths, so we fill by hand with horizontal lines) and uses the median to drive
the stroke-order reveal. Coordinates are Y-flipped into a top-left 0..1024 box, 2 base64url chars
per value (4 chars/point).

Packed record:  char "§" stroke ";" stroke ... ; a stroke is  outline "~" median ;
an outline is  subpath "|" subpath ..., a subpath = a 4-char moveto point then tagged segments
("." line, "*" quadratic, "!" cubic); a median is a plain run of 4-char points. Records joined
by "¶". Run, then ./sync_shared.sh.
"""
import json, math, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
SRC = os.environ.get("GRAPHICS_TXT", os.path.join(DATA, "graphics.txt"))
OUT = os.path.join(ROOT, "shared_engine/Module_StrokeData.xojo_code")

OUT_EPS = int(os.environ.get("OUT_EPS", "10"))  # outline simplification tolerance (1024 units)
MED_EPS = int(os.environ.get("MED_EPS", "30"))  # median simplification tolerance
ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"

words = json.load(open(os.path.join(DATA, "words_hsk30.json"), encoding="utf-8"))["words"]
SKIP = set("…（）")
need = set(ch for w in words for ch in w["hanzi"] if ch not in SKIP)


def enc(v):
    v = 0 if v < 0 else (4095 if v > 4095 else int(round(v)))
    return ALPHABET[v >> 6] + ALPHABET[v & 63]


def pt(x, y):                       # MMAH -> top-left 0..1024, packed 4 chars
    return enc(x) + enc(900.0 - y)


def tokens(d):
    out, num = [], ""
    for ch in d:
        if ch in "MLQCZ":
            if num:
                out.append(num); num = ""
            out.append(ch)
        elif ch in " ,":
            if num:
                out.append(num); num = ""
        else:
            num += ch
    if num:
        out.append(num)
    return out


def encode_outline(d):
    """Encode an SVG stroke outline preserving its real curves (no flattening / simplification).
    Each subpath = a 4-char moveto point, then tagged segments: '.'+1pt line, '*'+2pt quadratic,
    '!'+3pt cubic. The tag chars never occur in the 4-char (2+2 base64url) points. Z is implicit."""
    t = tokens(d); i = 0; subs = []; cur = ""

    def rd():
        nonlocal i
        x = float(t[i]); y = float(t[i + 1]); i += 2
        return pt(x, y)

    while i < len(t):
        c = t[i]; i += 1
        if c == "M":
            if cur:
                subs.append(cur)
            cur = rd()
        elif c == "L":
            cur += "." + rd()
        elif c == "Q":
            cur += "*" + rd() + rd()
        elif c == "C":
            cur += "!" + rd() + rd() + rd()
        elif c == "Z":
            if cur:
                subs.append(cur); cur = ""
    if cur:
        subs.append(cur)
    return "|".join(subs)


def flatten(d):
    """SVG path -> list of subpaths, each a list of (x,y) with curves sampled to line segments."""
    t = tokens(d); i = 0; subs = []; pts = []; cur = (0.0, 0.0)

    def rd():
        nonlocal i
        x = float(t[i]); y = float(t[i + 1]); i += 2
        return (x, y)

    while i < len(t):
        c = t[i]; i += 1
        if c == "M":
            if pts:
                subs.append(pts); pts = []
            cur = rd(); pts = [cur]
        elif c == "L":
            cur = rd(); pts.append(cur)
        elif c == "Q":
            cx, cy = rd(); x, y = rd()
            for k in range(1, 7):
                tt = k / 7.0
                pts.append(((1 - tt) ** 2 * cur[0] + 2 * (1 - tt) * tt * cx + tt * tt * x,
                            (1 - tt) ** 2 * cur[1] + 2 * (1 - tt) * tt * cy + tt * tt * y))
            cur = (x, y)
        elif c == "C":
            c1 = rd(); c2 = rd(); x, y = rd()
            for k in range(1, 8):
                tt = k / 8.0
                pts.append(((1 - tt) ** 3 * cur[0] + 3 * (1 - tt) ** 2 * tt * c1[0] + 3 * (1 - tt) * tt * tt * c2[0] + tt ** 3 * x,
                            (1 - tt) ** 3 * cur[1] + 3 * (1 - tt) ** 2 * tt * c1[1] + 3 * (1 - tt) * tt * tt * c2[1] + tt ** 3 * y))
            cur = (x, y)
        elif c == "Z":
            if pts:
                subs.append(pts); pts = []
    if pts:
        subs.append(pts)
    return subs


def rdp(pts, eps):
    if len(pts) < 3:
        return pts
    a, b = pts[0], pts[-1]
    dmax, idx = 0.0, 0
    den = math.hypot(b[1] - a[1], b[0] - a[0]) or 1.0
    for k in range(1, len(pts) - 1):
        x0, y0 = pts[k]
        d = abs((b[1] - a[1]) * x0 - (b[0] - a[0]) * y0 + b[0] * a[1] - b[1] * a[0]) / den
        if d > dmax:
            dmax, idx = d, k
    if dmax > eps:
        return rdp(pts[:idx + 1], eps)[:-1] + rdp(pts[idx:], eps)
    return [a, b]


def rdp_closed(pts, eps):
    """RDP for a closed outline. Plain RDP collapses a loop whose start≈end (its base segment is
    near zero-length); split at the point farthest from the start into two open chains instead."""
    if len(pts) < 4:
        return pts
    a = pts[0]
    far = max(range(len(pts)), key=lambda k: (pts[k][0] - a[0]) ** 2 + (pts[k][1] - a[1]) ** 2)
    if far < 2:
        return rdp(pts, eps)
    return rdp(pts[:far + 1], eps)[:-1] + rdp(pts[far:], eps)


by_char = {}
for line in open(SRC, encoding="utf-8"):
    line = line.strip()
    if not line:
        continue
    o = json.loads(line)
    if o["character"] in need:
        by_char[o["character"]] = o

records = []
for ch in sorted(need):
    o = by_char.get(ch)
    if not o:
        continue
    strokes_enc = []
    for si in range(len(o["strokes"])):
        # The real Kai stroke OUTLINE (curves preserved) is scanline-filled by the app for the exact
        # 楷体 shape; the MEDIAN drives the stroke-order reveal (a pixel shows once its nearest median
        # point is within the written arc-length). Outline and median joined by "~".
        outline_enc = encode_outline(o["strokes"][si])
        med = o["medians"][si] if si < len(o["medians"]) else []
        med_enc = "".join(pt(x, y) for x, y in med)
        strokes_enc.append(outline_enc + "~" + med_enc)
    records.append(ch + "§" + ";".join(strokes_enc))

blob = "¶".join(records) + "¶"
# slice into fixed-width source lines (concatenation reassembles the blob exactly)
CHUNK = 1500
chunks = [blob[i:i + CHUNK] for i in range(0, len(blob), CHUNK)]
assert '"' not in blob and "\\" not in blob, "delimiter collision"

L = ['#tag Module', 'Protected Module Module_StrokeData',
     '\t#tag Method, Flags = &h0',
     '\t\tFunction HasStrokes(inChar As String) As Boolean',
     '\t\t  // True when packed stroke-order geometry is available for this single character.',
     '\t\t  If inChar = "" Then Return False',
     '\t\t  If mMap Is Nil Then BuildMap',
     '\t\t  Return mMap.HasKey(inChar.Left(1))',
     '\t\tEnd Function',
     '\t#tag EndMethod', '',
     '\t#tag Method, Flags = &h0',
     '\t\tFunction Raw(inChar As String) As String',
     '\t\t  // The packed stroke record for a character (see Module_StrokeData notes), or "".',
     '\t\t  // Decoded by the CharStrokes class. Record = stroke ";" ...; a stroke = outline "~" median;',
     '\t\t  // outline = subpath "|" ..., a subpath = a 4-char moveto point then tagged segments',
     '\t\t  // ("." line, "*" quadratic, "!" cubic); a median = a plain run of 4-char points. The app',
     '\t\t  // scanline-fills the outline (the Kai shape) and reveals it along the median.',
     '\t\t  If inChar = "" Then Return ""',
     '\t\t  If mMap Is Nil Then BuildMap',
     '\t\t  Var theKey As String = inChar.Left(1)',
     '\t\t  If mMap.HasKey(theKey) Then Return mMap.Value(theKey)',
     '\t\t  Return ""',
     '\t\tEnd Function',
     '\t#tag EndMethod', '',
     '\t#tag Method, Flags = &h21',
     '\t\tPrivate Sub BuildMap()',
     '\t\t  // Generated by tools/gen_strokedata.py from Make Me a Hanzi (Arphic Public License).',
     '\t\t  // Records "char§strokeData" joined by ¶. Do not edit by hand.',
     '\t\t  mMap = New Dictionary',
     '\t\t  Var theData As String']
for c in chunks:
    L.append('\t\t  theData = theData + "' + c + '"')
L += ['\t\t  Var theRecords() As String = theData.Split("¶")',
      '\t\t  For Each theRec As String In theRecords',
      '\t\t    If theRec = "" Then Continue',
      '\t\t    Var theParts() As String = theRec.Split("§")',
      '\t\t    If theParts.LastIndex < 1 Then Continue',
      '\t\t    mMap.Value(theParts(0)) = theParts(1)',
      '\t\t  Next',
      '\t\tEnd Sub',
      '\t#tag EndMethod', '',
      '\t#tag Property, Flags = &h21',
      '\t\tPrivate mMap As Dictionary',
      '\t#tag EndProperty',
      'End Module', '#tag EndModule']

open(OUT, "w", encoding="utf-8").write("\n".join(L) + "\n")
print(f"Module_StrokeData: {len(records)} chars, {len(blob)/1e6:.2f} MB blob, "
      f"{len(chunks)} data lines; missing {len(need)-len(records)}")

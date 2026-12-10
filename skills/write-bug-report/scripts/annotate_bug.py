#!/usr/bin/env python3
"""Draw numbered bug marks on a screenshot: box, caption, and small Expected / Why lines.

    python3 annotate_bug.py marks.json

marks.json (paths are relative to the JSON file, coordinates are pixels in the source image):

    {"in": "staging.png", "out": "staging-marked.png", "marks": [
      {"n": 1, "kind": "fact", "box": [1147, 228, 1424, 369], "at": [1130, 377],
       "text": "Total refunds: 1"},
      {"n": 2, "kind": "bug", "box": [304, 949, 1424, 1225], "at": [560, 981],
       "text": "BUG: the refund is not listed",
       "expected": "1 refund (2 Dec 2026, Completed)",
       "why": "the API sends \\"history\\", the page reads \\"results\\""}]}

kind: fact (blue), bug (red), ok (green). "box" is x0, y0, x1, y1. "at" is the caption's top-left corner;
put it on empty space. Optional top-level "scale" (default 1) enlarges text for high-density screenshots.
A caption that runs off the image, or covers another caption, is an error. Needs Pillow.
"""
import json, os, sys

COLOURS = {"fact": (29, 78, 216), "bug": (200, 20, 30), "ok": (21, 128, 61)}
GREY = (75, 85, 99)
FONTS = [("/System/Library/Fonts/Helvetica.ttc", 1), ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 0),
         ("C:/Windows/Fonts/arialbd.ttf", 0)]


def font(size):
    from PIL import ImageFont
    for path, index in FONTS:
        try:
            return ImageFont.truetype(path, size, index=index)
        except OSError:
            continue
    return ImageFont.load_default(size)


def annotate(spec, base="."):
    from PIL import Image, ImageDraw
    im = Image.open(os.path.join(base, spec["in"])).convert("RGB")
    d, s = ImageDraw.Draw(im), spec.get("scale", 1)
    px = lambda v: round(v * s)
    big, mid, small = font(px(18)), font(px(15)), font(px(13))
    marks = spec["marks"]
    for m in marks:
        if m["kind"] not in COLOURS:
            sys.exit(f"mark {m['n']}: kind must be one of {', '.join(COLOURS)}")
        d.rounded_rectangle(m["box"], px(10), outline=COLOURS[m["kind"]], width=px(4))
    placed = []
    for m in marks:
        c, (x, y) = COLOURS[m["kind"]], m["at"]
        rows = [(big, m["text"], px(36), px(54))]
        if m.get("expected"):
            rows.append((mid, f"Expected: {m['expected']}", px(28), px(24)))
        if m.get("why"):
            rows.append((small, f"Why: {m['why']}", px(20), px(24)))
        right = x + max(d.textlength(t, font=f) + pad for f, t, _, pad in rows)
        bottom = y + sum(h for _, _, h, _ in rows) + px(6) * (len(rows) - 1)
        if x < 0 or y < 0 or right > im.width or bottom > im.height:
            sys.exit(f"mark {m['n']}: caption {x},{y} to {right:.0f},{bottom} is outside the {im.width}x{im.height} image")
        for n, (a, b, e, g) in placed:
            if x < e and a < right and y < g and b < bottom:
                sys.exit(f"mark {m['n']}: caption covers the caption of mark {n}")
        placed.append((m["n"], (x, y, right, bottom)))
        for f, text, h, pad in rows:
            w = d.textlength(text, font=f)
            if f is big:
                d.rounded_rectangle((x, y, x + w + pad, y + h), h // 2, fill=c)
                d.ellipse((x + px(5), y + px(5), x + px(31), y + px(31)), fill="white")
                d.text((x + px(18), y + h / 2), str(m["n"]), font=f, fill=c, anchor="mm")
                d.text((x + px(40), y + h / 2), text, font=f, fill="white", anchor="lm")
            elif f is mid:
                d.rounded_rectangle((x, y, x + w + pad, y + h), h // 2, fill="white", outline=COLOURS["ok"], width=px(2))
                d.text((x + px(12), y + h / 2), text, font=f, fill=COLOURS["ok"], anchor="lm")
            else:
                d.rectangle((x + px(8), y, x + w + px(16), y + h), fill="white")
                d.text((x + px(12), y + h / 2), text, font=f, fill=GREY, anchor="lm")
            y += h + px(6)
    out = os.path.join(base, spec["out"])
    im.save(out, optimize=True)
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0 if len(sys.argv) == 2 else 2)
    with open(sys.argv[1], encoding="utf-8") as fh:
        print(annotate(json.load(fh), os.path.dirname(os.path.abspath(sys.argv[1]))))

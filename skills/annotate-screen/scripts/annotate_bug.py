#!/usr/bin/env python3
"""Type D (bug): draw numbered marks on a screenshot: box, caption, and small Expected / Why lines.

    python3 annotate_bug.py marks.json

marks.json (paths are relative to the JSON file, coordinates are pixels in the source image):

    {"in": "staging.png", "out": "staging-marked.png", "marks": [
      {"n": 1, "kind": "fact", "box": [1147, 228, 1424, 369], "at": [1130, 377],
       "text": "Total refunds: 1"},
      {"n": 2, "kind": "bug", "box": [304, 949, 1424, 1225], "at": [560, 981],
       "text": "BUG: the refund is not listed",
       "expected": "1 refund (2 Dec 2026, Completed)",
       "why": "the API sends \\"history\\", the page reads \\"results\\""}]}

kind: bug (red), ok (green), fact (blue), odd (amber): the VERDICT palette in marks.py. "box" is x0, y0, x1, y1.
"at" is the caption's top-left corner; put it on empty space. Optional top-level "scale" (default 1) enlarges
text for high-density screenshots. A caption that runs off the image, or covers another caption, is an error.
Needs Pillow.
"""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import marks  # noqa: E402


def annotate(spec, base="."):
    from PIL import Image
    im = Image.open(os.path.join(base, spec["in"])).convert("RGB")
    try:
        marks.bug_marks(im, spec["marks"], spec.get("scale", 1))
    except ValueError as e:
        sys.exit(str(e))
    out = os.path.join(base, spec["out"])
    im.save(out, optimize=True)
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0 if len(sys.argv) == 2 else 2)
    with open(sys.argv[1], encoding="utf-8") as fh:
        print(annotate(json.load(fh), os.path.dirname(os.path.abspath(sys.argv[1]))))

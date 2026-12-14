"""Type C (before-after) and side-by-side panels: mark crops and compose them into one image.

Usage (in your own script):
    import sys; sys.path.insert(0, "<plugin>/skills/annotate-screen/scripts")
    from compare_panels import panel, compose, RED, GRN, AMB
    before = panel("old.png", crop=(0, 500, 800, 1000), boxes=[(160, 830, 640, 885, RED, "Approve")])
    after  = panel("new.png", crop=(0, 500, 800, 1000), boxes=[(160, 830, 640, 885, GRN, "Activate")])
    compose("out.png", [("BEFORE", before, [(RED, "Approve, even with unsaved edits")]),
                        ("AFTER", after, [(GRN, "Activate, off while edits are unsaved")])])

Boxes are (x0, y0, x1, y1, colour, label) in the source image's pixels; an empty label draws the box only.
Colours come from the VERDICT palette in marks.py: RED fails or differs, GRN passes or matches, AMB differs with
no source, BLU a fact that proves the verdict. Needs Pillow.
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from marks import VERDICT, panel, compose, font, wrap  # noqa: E402,F401

RED, GRN, AMB, BLU = VERDICT["bug"], VERDICT["ok"], VERDICT["odd"], VERDICT["fact"]

"""Kept for callers that import compare_panels from report-test-results (consistency-check).

The drawing lives in skills/annotate-screen/scripts/compare_panels.py and marks.py: the one source of mark
colours and shapes. This file only re-exports it. Usage and colours: see that file.
"""
import importlib.util, os

_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "annotate-screen", "scripts",
                     "compare_panels.py")
_spec = importlib.util.spec_from_file_location("_annotate_compare_panels", _path)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
panel, compose, font, wrap = _mod.panel, _mod.compose, _mod.font, _mod.wrap
RED, GRN, AMB, BLU = _mod.RED, _mod.GRN, _mod.AMB, _mod.BLU

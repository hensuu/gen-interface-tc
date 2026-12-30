#!/usr/bin/env python3
"""Verify the built variable fonts against their interpolation masters.

For each family and each named weight, the variable font is instantiated at
that weight and compared with the static master it was built from:

- glyph order and cmap are identical
- glyphs stored with every master land within 1.5 units of the master
  (delta rounding); glyphs stored with the three anchor masters land within
  ``LINEAR_TOLERANCE`` + 1 units
- advance widths / heights obey the same bounds
- sample text shapes to the same glyphs and near-identical positions
  (only when uharfbuzz is installed)

Run after ``python -m font.variable``::

    python -m font.verify_variable
"""

from __future__ import annotations

import sys

from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

from .build import FAMILIES, WEIGHTS
from .variable import (
    AXIS_TAG,
    LINEAR_TOLERANCE,
    master_path,
    variable_family_name,
    variable_ttf_path,
)

# Exactly stored glyphs: the deltas of overlapping masters are each rounded
# to the unit and inferred points carry an IUP tolerance of 0.5, which adds
# up to a little over one unit at a named weight.
EXACT_BOUND = 1.5
# Anchor-only glyphs: the linearity tolerance plus the anchors' own rounding.
LINEAR_BOUND = LINEAR_TOLERANCE + 1.0

SHAPING_SAMPLES = (
    "The quick brown fox, AVATAR To Ty. fi ffi 0123456789",
    "繁體中文介面，測試「標點」。日本語のかなカナ",
    "Hello世界！（2026年）Wāvy ÀÉÎõü",
)
SHAPING_FEATURES = ({}, {"ss09": True}, {"halt": True})


def _exactly_stored_glyphs(font: TTFont) -> set[str]:
    """Return glyphs whose variations use masters other than the axis ends."""
    exact = set()
    for glyph_name, variations in font["gvar"].variations.items():
        for variation in variations:
            _start, peak, _end = variation.axes[AXIS_TAG]
            if abs(peak) != 1.0:
                exact.add(glyph_name)
                break
    return exact


def _glyph_points(glyph) -> list[tuple[float, float]]:
    if glyph.isComposite():
        return [(component.x, component.y) for component in glyph.components]
    if glyph.numberOfContours <= 0:
        return []
    return list(glyph.coordinates)


def _compare_outlines(
    instance: TTFont,
    master: TTFont,
    exact: set[str],
) -> tuple[list[str], float, float]:
    """Return problems plus the worst exact / linear deviation seen."""
    problems = []
    worst = {True: 0.0, False: 0.0}
    instance_glyf, master_glyf = instance["glyf"], master["glyf"]
    metric_tables = [
        (tag, instance[tag].metrics, master[tag].metrics)
        for tag in ("hmtx", "vmtx")
        if tag in master
    ]
    for glyph_name in master.getGlyphOrder():
        is_exact = glyph_name in exact
        bound = EXACT_BOUND if is_exact else LINEAR_BOUND
        got = _glyph_points(instance_glyf[glyph_name])
        want = _glyph_points(master_glyf[glyph_name])
        if len(got) != len(want):
            problems.append(f"{glyph_name}: {len(got)} points, master has {len(want)}")
            continue
        deviation = max(
            (max(abs(x - u), abs(y - v)) for (x, y), (u, v) in zip(got, want)),
            default=0.0,
        )
        for _tag, got_metrics, want_metrics in metric_tables:
            deviation = max(
                deviation,
                abs(got_metrics[glyph_name][0] - want_metrics[glyph_name][0]),
            )
        worst[is_exact] = max(worst[is_exact], deviation)
        if deviation > bound:
            problems.append(
                f"{glyph_name}: off by {deviation:g} units (bound {bound:g})"
            )
    return problems, worst[True], worst[False]


def _shape(font, text: str, features: dict) -> tuple[list[int], list[tuple[int, ...]]]:
    import uharfbuzz as hb

    buffer = hb.Buffer()
    buffer.add_str(text)
    buffer.guess_segment_properties()
    hb.shape(font, buffer, features)
    return (
        [info.codepoint for info in buffer.glyph_infos],
        [
            (pos.x_advance, pos.x_offset, pos.y_offset)
            for pos in buffer.glyph_positions
        ],
    )


def _compare_shaping(variable_path: str, master: str, weight_num: int) -> list[str]:
    try:
        import uharfbuzz as hb
    except ImportError:
        return []

    variable_font = hb.Font(hb.Face(hb.Blob.from_file_path(variable_path)))
    variable_font.set_variations({AXIS_TAG: weight_num})
    master_font = hb.Font(hb.Face(hb.Blob.from_file_path(master)))

    problems = []
    for text in SHAPING_SAMPLES:
        for features in SHAPING_FEATURES:
            got_glyphs, got_positions = _shape(variable_font, text, features)
            want_glyphs, want_positions = _shape(master_font, text, features)
            label = f"shaping {text!r} {features or ''}".rstrip()
            if got_glyphs != want_glyphs:
                problems.append(f"{label}: glyph sequence differs")
                continue
            deviation = max(
                abs(a - b)
                for got, want in zip(got_positions, want_positions)
                for a, b in zip(got, want)
            )
            if deviation > LINEAR_BOUND:
                problems.append(f"{label}: positions off by {deviation} units")
    return problems


def verify_family(family: dict) -> list[str]:
    """Return every problem found for one family's variable font."""
    variable_path = variable_ttf_path(family)
    variable = TTFont(variable_path)
    exact = _exactly_stored_glyphs(variable)
    glyph_order = variable.getGlyphOrder()
    cmap = variable.getBestCmap()
    print(
        f"{variable_family_name(family)}: {len(glyph_order)} glyphs, "
        f"{len(exact)} stored with every master"
    )

    problems = []
    for weight_num, weight_name, _noto in WEIGHTS:
        master = TTFont(master_path(family, weight_name))
        instance = instancer.instantiateVariableFont(
            variable,
            {AXIS_TAG: weight_num},
            inplace=False,
        )
        found = []
        if master.getGlyphOrder() != glyph_order:
            found.append("glyph order differs from master")
        elif master.getBestCmap() != cmap:
            found.append("cmap differs from master")
        else:
            outline_problems, worst_exact, worst_linear = _compare_outlines(
                instance, master, exact
            )
            found.extend(outline_problems)
            found.extend(_compare_shaping(variable_path, master_path(family, weight_name), weight_num))
            print(
                f"  {weight_name:<10} max deviation: {worst_exact:g} (every master) / "
                f"{worst_linear:g} (anchor masters) — "
                f"{'ok' if not found else f'{len(found)} problem(s)'}"
            )
        problems.extend(f"{weight_name}: {problem}" for problem in found)
        master.close()
    variable.close()
    return problems


def main() -> None:
    failures = 0
    for family in FAMILIES.values():
        problems = verify_family(family)
        failures += len(problems)
        for problem in problems[:20]:
            print(f"    FAIL {problem}")
        if len(problems) > 20:
            print(f"    ... and {len(problems) - 20} more")
    if failures:
        print(f"\n{failures} problem(s) found.")
        sys.exit(1)
    print("\nVariable fonts match their masters at every named weight.")


if __name__ == "__main__":
    main()

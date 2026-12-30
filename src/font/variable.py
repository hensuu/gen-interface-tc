#!/usr/bin/env python3
"""
Build the variable Gen Interface TC fonts.

One variable TTF per family, with a single ``wght`` axis (100-800, default
400) and the same eight named instances as the static families:

  - Gen Interface TC Variable          (GenInterfaceTCVariable.ttf)
  - Gen Interface TC Display Variable  (GenInterfaceTCDisplayVariable.ttf)

Pipeline:
  1. Masters — one static font per weight, built by the same pipeline as the
     static family (``font.build.build_family``). The only difference is the
     Latin source: every master instantiates InterVariable, because the
     vendor static Inter TTFs do not share point structure across weights.
  2. Merge — fontTools varLib combines the eight masters. The axis follows
     Noto Sans TC's own design space, where its outlines are linear, so
     glyphs that stay on the line between the Thin, Regular and ExtraBold
     masters are stored with those three masters only. Latin glyphs keep
     all eight.
  3. Names — family / PostScript / instance names and STAT.

Outputs TTF into dist/ttf/<Family Name>/, next to the static families.
"""

from __future__ import annotations

import argparse
import os
import sys

from fontTools import varLib
from fontTools.designspaceLib import (
    AxisDescriptor,
    DesignSpaceDocument,
    InstanceDescriptor,
    SourceDescriptor,
)
from fontTools.otlLib.builder import buildStatTable
from fontTools.ttLib import TTFont
from fontTools.varLib.models import normalizeValue, piecewiseLinearMap

from parallel import run_parallel
from .build import (
    DIST_TTF,
    FAMILIES,
    INTERMEDIATE,
    INTER_VARIABLE,
    NOTO_VARIABLE,
    WEIGHTS,
    _bake_noto_instance,
    _build_inter_variable_instance,
    _project_version,
    _suppress_fonttools_coverage_warnings,
    _validate_font_integrity,
    build_family,
)


VARIABLE_INTERMEDIATE = os.path.join(INTERMEDIATE, "variable")

AXIS_TAG = "wght"
AXIS_NAME = "Weight"

# The default instance. Software that ignores variations renders this
# master, so it is Regular rather than an end of the axis.
DEFAULT_WEIGHT_NAME = "Regular"

# Style-linked bold of the default instance (STAT format 3 linked value).
BOLD_WEIGHT = 700

# A glyph is stored with the three anchor masters only when every other
# master stays within this many font units (2048 UPM) of the line between
# them. Noto-sourced outlines are exactly linear in the axis space before the
# static pipeline rounds them three times (1000 UPM instance, 2048 UPM
# scale, optical scale); those roundings leave up to about 3 units of noise.
LINEAR_TOLERANCE = 3.0

# font-baker's suffix for a Latin glyph renamed after a glyph-name collision.
_SUB_GLYPH_SUFFIX = ".sub"


# ---------------------------------------------------------------------------
# Naming / filesystem layout
# ---------------------------------------------------------------------------

def variable_family_name(family: dict) -> str:
    """Return the variable family name, distinct from the static family.

    A separate name lets the variable and static fonts be installed side by
    side, as Inter does with "Inter Variable".
    """
    return f"{family['familyName']} Variable"


def variable_postscript_name(family: dict) -> str:
    """Return the PostScript name / file stem of the variable font."""
    return f"{family['folderPrefix']}Variable"


def variable_ttf_path(family: dict) -> str:
    """Return the output path of a family's variable TTF."""
    return os.path.join(
        DIST_TTF,
        variable_family_name(family),
        f"{variable_postscript_name(family)}.ttf",
    )


def master_path(family: dict, weight_name: str) -> str:
    """Return the interpolation master for one family and weight."""
    return os.path.join(
        VARIABLE_INTERMEDIATE,
        f"{family['folderPrefix']}-{weight_name}-Master.ttf",
    )


def _master_noto_instance_path(weight_name: str) -> str:
    """Return the variable build's own Noto bake for one weight.

    Kept apart from the static build's intermediates so the two builds can
    run at the same time.
    """
    return os.path.join(VARIABLE_INTERMEDIATE, f"NotoSansTC-{weight_name}-Inst.ttf")


def _master_proportional_path(family: dict, weight_name: str) -> str:
    return os.path.join(
        VARIABLE_INTERMEDIATE,
        f"{family['folderPrefix']}-{weight_name}-NotoSansTC-Prop.ttf",
    )


# ---------------------------------------------------------------------------
# Axis
# ---------------------------------------------------------------------------

def noto_design_positions(
    noto_weights: list[int],
    noto_path: str = NOTO_VARIABLE,
) -> list[float]:
    """Return each Noto wght value's position in Noto's own design space.

    Noto Sans TC interpolates linearly in its normalized (post-avar) space.
    Placing the masters at these positions makes every Noto-sourced outline
    linear along the output axis; the output avar then carries the mapping
    from the public weights.
    """
    noto = TTFont(noto_path, lazy=True)
    try:
        axis = next(a for a in noto["fvar"].axes if a.axisTag == AXIS_TAG)
        triple = (axis.minValue, axis.defaultValue, axis.maxValue)
        segments = noto["avar"].segments.get(AXIS_TAG) if "avar" in noto else None
    finally:
        noto.close()

    positions = []
    for value in noto_weights:
        position = normalizeValue(value, triple)
        if segments:
            position = piecewiseLinearMap(position, segments)
        positions.append(position)
    if any(b <= a for a, b in zip(positions, positions[1:])):
        raise ValueError(
            f"Noto design positions must increase with weight, got {positions}"
        )
    return positions


def _default_index(weights: list[tuple[int, str, int]]) -> int:
    for index, (_num, name, _noto) in enumerate(weights):
        if name == DEFAULT_WEIGHT_NAME:
            return index
    raise ValueError(f"No {DEFAULT_WEIGHT_NAME} master among {weights}")


# ---------------------------------------------------------------------------
# Masters
# ---------------------------------------------------------------------------

def build_masters(
    family_keys: tuple[str, ...],
    weight_num: int,
    weight_name: str,
    noto_wght: int,
) -> list[str]:
    """Bake Noto once for a weight, then build each family's master from it."""
    inst_path = _bake_noto_instance(
        weight_num,
        weight_name,
        noto_wght,
        _master_noto_instance_path(weight_name),
    )
    paths = []
    for family_key in family_keys:
        family = FAMILIES[family_key]
        inter_path = _build_inter_variable_instance(
            family,
            weight_num,
            weight_name,
            VARIABLE_INTERMEDIATE,
        )
        paths.append(build_family(
            family,
            weight_num,
            weight_name,
            inst_path,
            inter_path=inter_path,
            prop_path=_master_proportional_path(family, weight_name),
            final_path=master_path(family, weight_name),
        ))
    return paths


# ---------------------------------------------------------------------------
# Sparse masters
# ---------------------------------------------------------------------------

def _latin_glyph_names(inter_path: str = INTER_VARIABLE) -> set[str]:
    """Return the glyph names the merge can give an Inter-sourced glyph.

    These glyphs always keep all eight masters, so every named instance
    reproduces its Inter outline. A Noto glyph that happens to share a name
    only costs a few bytes; nothing here is ever approximated.
    """
    inter = TTFont(inter_path, lazy=True)
    try:
        names = set(inter.getGlyphOrder())
    finally:
        inter.close()
    return names | {name + _SUB_GLYPH_SUFFIX for name in names}


def _within(coords, low, high, t: float, tolerance: float) -> bool:
    """Return True if *coords* sits on the line low→high at *t*."""
    for (x, y), (x0, y0), (x1, y1) in zip(coords, low, high):
        if abs(x - (x0 + t * (x1 - x0))) > tolerance:
            return False
        if abs(y - (y0 + t * (y1 - y0))) > tolerance:
            return False
    return True


def _linear_glyphs(
    masters: list[TTFont],
    positions: list[float],
    default_index: int,
    skip: set[str],
    tolerance: float = LINEAR_TOLERANCE,
) -> list[str]:
    """Return glyphs whose non-anchor masters lie on the anchor masters' line.

    The anchors are the first, default and last masters. Coordinates include
    the four phantom points, so advances and vertical metrics are held to the
    same tolerance as the outline.
    """
    last = len(masters) - 1
    anchors = {0, default_index, last}
    datas = [
        (
            master["glyf"],
            master["hmtx"].metrics,
            getattr(master.get("vmtx"), "metrics", None),
        )
        for master in masters
    ]
    checks = []
    for index in range(len(masters)):
        if index in anchors:
            continue
        low, high = (0, default_index) if index < default_index else (default_index, last)
        t = (positions[index] - positions[low]) / (positions[high] - positions[low])
        checks.append((index, low, high, t))

    linear = []
    for glyph_name in masters[default_index].getGlyphOrder():
        if glyph_name in skip:
            continue
        data = [
            glyf._getCoordinatesAndControls(glyph_name, h_metrics, v_metrics)
            for glyf, h_metrics, v_metrics in datas
        ]
        if any(item is None or item[1] != data[0][1] for item in data):
            # Incompatible or missing: leave it to varLib to report.
            continue
        coords = [item[0] for item in data]
        if all(
            _within(coords[index], coords[low], coords[high], t, tolerance)
            for index, low, high, t in checks
        ):
            linear.append(glyph_name)
    return linear


def _drop_glyphs(master: TTFont, glyph_names: list[str]) -> None:
    """Turn *master* into a sparse master that lacks *glyph_names*.

    varLib treats a glyph missing from a non-default master's glyf / hmtx /
    vmtx as not contributed by that master. The font stays in memory only;
    its glyph order is left alone so layout tables still resolve.
    """
    glyphs = master["glyf"].glyphs
    metrics_tables = [master[tag].metrics for tag in ("hmtx", "vmtx") if tag in master]
    for glyph_name in glyph_names:
        del glyphs[glyph_name]
        for metrics in metrics_tables:
            metrics.pop(glyph_name, None)


# ---------------------------------------------------------------------------
# Merge
# ---------------------------------------------------------------------------

def _designspace(
    masters: list[TTFont],
    weights: list[tuple[int, str, int]],
    positions: list[float],
    family: dict,
) -> DesignSpaceDocument:
    default_index = _default_index(weights)
    postscript_name = variable_postscript_name(family)

    axis = AxisDescriptor()
    axis.name = AXIS_NAME
    axis.tag = AXIS_TAG
    axis.minimum = weights[0][0]
    axis.default = weights[default_index][0]
    axis.maximum = weights[-1][0]
    axis.map = [
        (weight_num, position)
        for (weight_num, _name, _noto), position in zip(weights, positions)
    ]

    doc = DesignSpaceDocument()
    doc.addAxis(axis)
    for index, (master, (_num, weight_name, _noto), position) in enumerate(
        zip(masters, weights, positions)
    ):
        source = SourceDescriptor()
        source.font = master
        source.name = weight_name
        source.location = {AXIS_NAME: position}
        doc.addSource(source)

        instance = InstanceDescriptor()
        instance.familyName = variable_family_name(family)
        instance.styleName = weight_name
        instance.postScriptFontName = (
            postscript_name
            if index == default_index
            else f"{postscript_name}-{weight_name}"
        )
        instance.location = {AXIS_NAME: position}
        doc.addInstance(instance)
    return doc


def _set_variable_names(font: TTFont, family: dict, version: str) -> None:
    """Stamp the variable family's identity records (Windows names only)."""
    family_name = variable_family_name(family)
    postscript_name = variable_postscript_name(family)
    name = font["name"]
    records = {
        1: family_name,
        2: DEFAULT_WEIGHT_NAME,
        3: f"{version};{postscript_name}-{DEFAULT_WEIGHT_NAME}",
        4: family_name,
        6: postscript_name,
        25: postscript_name,
    }
    # The default instance is Regular, so IDs 1/2 already are the
    # typographic family / subfamily; 16/17 would repeat them.
    for name_id in (*records, 16, 17):
        name.removeNames(nameID=name_id)
    for name_id, value in records.items():
        name.setName(value, name_id, 3, 1, 0x409)


def _check_instance_names(font: TTFont, weights: list[tuple[int, str, int]]) -> None:
    """Fail if an fvar instance lost its style name to the name rewrite."""
    name = font["name"]
    instances = font["fvar"].instances
    if len(instances) != len(weights):
        raise ValueError(f"Expected {len(weights)} named instances, got {len(instances)}")
    for instance, (weight_num, weight_name, _noto) in zip(instances, weights):
        style = name.getDebugName(instance.subfamilyNameID)
        if style != weight_name or instance.coordinates.get(AXIS_TAG) != weight_num:
            raise ValueError(
                f"Named instance {weight_name} ({weight_num}) resolved to "
                f"{style!r} at {instance.coordinates}"
            )


def _build_stat(font: TTFont, weights: list[tuple[int, str, int]]) -> None:
    values = []
    weight_nums = {weight_num for weight_num, _name, _noto in weights}
    for weight_num, weight_name, _noto in weights:
        value = {"value": weight_num, "name": weight_name}
        if weight_name == DEFAULT_WEIGHT_NAME:
            value["flags"] = 0x2  # ElidableAxisValueName
            if BOLD_WEIGHT in weight_nums:
                value["linkedValue"] = BOLD_WEIGHT
        values.append(value)
    buildStatTable(
        font,
        [{"tag": AXIS_TAG, "name": AXIS_NAME, "values": values}],
        elidedFallbackName=2,
        macNames=False,
    )


def merge_masters(
    masters: list[TTFont],
    family: dict,
    *,
    weights: list[tuple[int, str, int]] = WEIGHTS,
    positions: list[float] | None = None,
    latin_glyphs: frozenset[str] | set[str] = frozenset(),
    version: str | None = None,
) -> TTFont:
    """Combine one family's masters (in *weights* order) into a variable font.

    The masters are modified in memory (non-anchor masters lose the glyphs
    that the anchors already describe) and must not be saved afterwards.
    """
    if len(masters) != len(weights):
        raise ValueError(f"Expected {len(weights)} masters, got {len(masters)}")
    if positions is None:
        positions = noto_design_positions([noto for _num, _name, noto in weights])
    default_index = _default_index(weights)

    glyph_order = masters[default_index].getGlyphOrder()
    for master, (_num, weight_name, _noto) in zip(masters, weights):
        if master.getGlyphOrder() != glyph_order:
            raise ValueError(
                f"{weight_name} master glyph order differs from the "
                f"{DEFAULT_WEIGHT_NAME} master"
            )

    linear = _linear_glyphs(masters, positions, default_index, set(latin_glyphs))
    anchors = {0, default_index, len(masters) - 1}
    for index, master in enumerate(masters):
        if index not in anchors:
            _drop_glyphs(master, linear)
    print(
        f"          {len(linear)} of {len(glyph_order)} glyph(s) stored with "
        f"{len(anchors)} masters, the rest with {len(masters)}"
    )

    doc = _designspace(masters, weights, positions, family)
    # STAT is rebuilt below with axis values; varLib would write a bare one.
    font, _model, _paths = varLib.build(doc, exclude=["STAT"])

    missing = [name for name in glyph_order if name not in font["gvar"].variations]
    if missing:
        raise ValueError(
            f"{len(missing)} glyph(s) have incompatible masters, e.g. {missing[:5]}"
        )

    _set_variable_names(font, family, version or _project_version())
    _check_instance_names(font, weights)
    _build_stat(font, weights)
    return font


def _validate_variable_ttf(path: str, weights: list[tuple[int, str, int]] = WEIGHTS) -> None:
    """Load and validate a generated variable TTF from disk."""
    font = TTFont(path)
    try:
        with _suppress_fonttools_coverage_warnings():
            _validate_font_integrity(font, path)
        for tag in ("fvar", "gvar", "avar", "HVAR", "STAT"):
            if tag not in font:
                raise ValueError(f"{path} is missing the {tag} table")
        axes = font["fvar"].axes
        expected = (weights[0][0], weights[_default_index(weights)][0], weights[-1][0])
        if [a.axisTag for a in axes] != [AXIS_TAG] or (
            axes[0].minValue, axes[0].defaultValue, axes[0].maxValue
        ) != expected:
            raise ValueError(f"{path} has unexpected axes, wanted {AXIS_TAG} {expected}")
        _check_instance_names(font, weights)
    finally:
        font.close()


def build_variable(family: dict) -> str:
    """Merge one family's masters into its variable TTF."""
    paths = [master_path(family, weight_name) for _num, weight_name, _noto in WEIGHTS]
    missing = [path for path in paths if not os.path.isfile(path)]
    if missing:
        lines = "\n".join(f"  - {path}" for path in missing)
        raise FileNotFoundError(f"Missing variable masters:\n{lines}")

    out_path = variable_ttf_path(family)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    masters = [TTFont(path) for path in paths]
    try:
        with _suppress_fonttools_coverage_warnings():
            font = merge_masters(masters, family, latin_glyphs=_latin_glyph_names())
            font.save(out_path)
    finally:
        for master in masters:
            master.close()
    _validate_variable_ttf(out_path)
    return out_path


# ---------------------------------------------------------------------------
# CLI entrypoint
# ---------------------------------------------------------------------------

def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m font.variable",
        description="Build the variable Gen Interface TC TTFs.",
    )
    parser.add_argument(
        "family",
        nargs="?",
        default="all",
        choices=[*FAMILIES, "all"],
        help="Family to build (default: all).",
    )
    parser.add_argument(
        "-j",
        "--jobs",
        type=int,
        default=int(os.environ.get("FONT_BUILD_JOBS", "1")),
        help="Number of parallel jobs (one per master weight, then one per family).",
    )
    # Worker modes used by the parallel runner.
    parser.add_argument("--master", metavar="WEIGHT", help=argparse.SUPPRESS)
    parser.add_argument("--merge", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.jobs < 1:
        parser.error("--jobs must be 1 or greater")
    return args


def _worker_command(family: str, *mode: str) -> list[str]:
    return [sys.executable, "-m", "font.variable", "--jobs", "1", *mode, family]


def main(argv: list[str] | None = None) -> None:
    """Build masters for every weight, then merge each family.

    Usage::

        python -m font.variable                # both families
        python -m font.variable --jobs 8       # both families in parallel
        python -m font.variable display        # one family
    """
    args = _parse_args(sys.argv[1:] if argv is None else argv)
    family_keys = tuple(FAMILIES) if args.family == "all" else (args.family,)

    if args.master:
        task = next((w for w in WEIGHTS if w[1] == args.master), None)
        if task is None:
            print(f"No matching weight. Available: {[n for _, n, _ in WEIGHTS]}")
            sys.exit(1)
        for path in build_masters(family_keys, *task):
            print(f"  -> {path}")
        return

    if args.merge:
        for family_key in family_keys:
            print(f"  -> {build_variable(FAMILIES[family_key])}")
        return

    print(f"\n[1/2] Building {len(WEIGHTS)} master weight(s)...", flush=True)
    if args.jobs == 1:
        for index, task in enumerate(WEIGHTS, 1):
            print(f"\n[{index}/{len(WEIGHTS)}] {task[1]} ({task[0]}) master...")
            build_masters(family_keys, *task)
    else:
        run_parallel(
            [_worker_command(args.family, "--master", name) for _num, name, _noto in WEIGHTS],
            min(args.jobs, len(WEIGHTS)),
            [f"{name} ({num}) master [{', '.join(family_keys)}]" for num, name, _noto in WEIGHTS],
        )

    print(f"\n[2/2] Merging {len(family_keys)} variable font(s)...", flush=True)
    if args.jobs == 1 or len(family_keys) == 1:
        for family_key in family_keys:
            print(f"    {variable_family_name(FAMILIES[family_key])}...")
            build_variable(FAMILIES[family_key])
    else:
        run_parallel(
            [_worker_command(family_key, "--merge") for family_key in family_keys],
            min(args.jobs, len(family_keys)),
            [variable_family_name(FAMILIES[family_key]) for family_key in family_keys],
        )

    outputs = [variable_ttf_path(FAMILIES[family_key]) for family_key in family_keys]
    print(f"\nAll done. {len(outputs)} variable TTF(s):")
    for path in outputs:
        print(f"  -> {path}")


if __name__ == "__main__":
    main()

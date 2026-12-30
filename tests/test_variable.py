"""Tests for the variable font build (src/font/variable.py).

The merge is exercised on hand-built eight-master fonts, so the suite never
needs the 23 000-glyph production masters. Each synthetic glyph stands for
one behaviour of the real fonts:

- ``cjk``    — exactly linear along the axis, like a Noto outline
- ``noisy``  — linear plus the rounding noise the static pipeline adds
- ``latin``  — not linear, like an Inter outline on the Noto-shaped axis
- ``named``  — linear, but listed as a Latin glyph name
"""

from __future__ import annotations

import io

import pytest
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

from font.build import (
    FAMILIES,
    WEIGHTS,
    _build_inter_variable_instance,
    _inter_variable_wght,
)
from font.variable import (
    LINEAR_TOLERANCE,
    _parse_args,
    _worker_command,
    master_path,
    merge_masters,
    noto_design_positions,
    variable_family_name,
    variable_postscript_name,
    variable_ttf_path,
)

# Stand-in design positions for the eight masters (Thin .. ExtraBold).
POSITIONS = [0.0, 0.14, 0.33, 0.5, 0.64, 0.77, 0.89, 1.0]
DEFAULT_INDEX = 3
# Rounding-like noise added to the ``noisy`` glyph, one value per master.
NOISE = [0, 2, -2, 0, 2, -1, 2, 0]

GLYPH_ORDER = [".notdef", "cjk", "noisy", "latin", "named", "composite"]


def _square(x_max: int, y_max: int):
    pen = TTGlyphPen(None)
    pen.moveTo((100, 0))
    pen.lineTo((x_max, 0))
    pen.lineTo((x_max, y_max))
    pen.lineTo((100, y_max))
    pen.closePath()
    return pen.glyph()


def _master(index: int, *, latin_points: int = 4) -> TTFont:
    position = POSITIONS[index]
    weight_num, weight_name, _noto = WEIGHTS[index]
    linear = round(600 + 400 * position)
    curved = round(600 + 400 * position * position)

    glyphs = {
        ".notdef": _square(500, 700),
        "cjk": _square(linear, 800),
        "noisy": _square(linear + NOISE[index], 800),
        "latin": _square(curved, 700),
        "named": _square(linear, 700),
    }
    if latin_points != 4:
        pen = TTGlyphPen(None)
        pen.moveTo((100, 0))
        pen.lineTo((curved, 0))
        pen.lineTo((100, 700))
        pen.closePath()
        glyphs["latin"] = pen.glyph()
    composite = TTGlyphPen(glyphs)
    composite.addComponent("latin", (1, 0, 0, 1, round(50 * position), 0))
    glyphs["composite"] = composite.glyph()

    fb = FontBuilder(unitsPerEm=2048, isTTF=True)
    fb.setupGlyphOrder(GLYPH_ORDER)
    fb.setupCharacterMap({0x4E00: "cjk", 0x4E01: "noisy", 0x41: "latin", 0x42: "named"})
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics({
        ".notdef": (600, 100),
        "cjk": (2048, 100),
        "noisy": (linear + NOISE[index] + 100, 100),
        "latin": (curved + 100, 100),
        "named": (linear + 100, 100),
        "composite": (curved + 150, 100),
    })
    fb.setupHorizontalHeader(ascent=1900, descent=-500)
    fb.setupNameTable(
        {
            "familyName": "Gen Interface TC",
            "styleName": "Regular",
            "typographicFamily": "Gen Interface TC",
            "typographicSubfamily": weight_name,
        },
        mac=False,
    )
    fb.setupOS2(sTypoAscender=1900, sTypoDescender=-500, usWeightClass=weight_num)
    fb.setupPost()

    buf = io.BytesIO()
    fb.font.save(buf)
    buf.seek(0)
    return TTFont(buf)


def _masters() -> list[TTFont]:
    return [_master(index) for index in range(len(WEIGHTS))]


def _merge(masters: list[TTFont] | None = None) -> TTFont:
    font = merge_masters(
        masters or _masters(),
        FAMILIES["normal"],
        positions=POSITIONS,
        latin_glyphs={"named"},
        version="1.2.3",
    )
    # Round-trip so the assertions see what lands on disk.
    buf = io.BytesIO()
    font.save(buf)
    buf.seek(0)
    return TTFont(buf)


@pytest.fixture(scope="module")
def variable_font() -> TTFont:
    return _merge()


def _peaks(font: TTFont, glyph_name: str) -> list[float]:
    return sorted(
        variation.axes["wght"][1]
        for variation in font["gvar"].variations[glyph_name]
    )


def _x_max(font: TTFont, glyph_name: str) -> float:
    return max(x for x, _y in font["glyf"][glyph_name].coordinates)


# ---------------------------------------------------------------------------
# Naming / layout
# ---------------------------------------------------------------------------

class TestVariableNaming:
    def test_variable_family_is_distinct_from_the_static_family(self):
        """Same-named static and variable fonts cannot be installed together."""
        for family in FAMILIES.values():
            assert variable_family_name(family) == f"{family['familyName']} Variable"
            assert variable_family_name(family) not in {
                other["familyName"] for other in FAMILIES.values()
            }

    def test_output_sits_in_its_own_family_folder(self):
        normal = variable_ttf_path(FAMILIES["normal"])
        display = variable_ttf_path(FAMILIES["display"])

        assert normal.endswith("ttf/Gen Interface TC Variable/GenInterfaceTCVariable.ttf")
        assert display.endswith(
            "ttf/Gen Interface TC Display Variable/GenInterfaceTCDisplayVariable.ttf"
        )
        assert variable_postscript_name(FAMILIES["display"]) == "GenInterfaceTCDisplayVariable"

    def test_masters_are_family_and_weight_scoped_intermediates(self):
        paths = {
            master_path(family, weight_name)
            for family in FAMILIES.values()
            for _num, weight_name, _noto in WEIGHTS
        }

        assert len(paths) == len(FAMILIES) * len(WEIGHTS)
        assert all("/intermediate/variable/" in path for path in paths)


# ---------------------------------------------------------------------------
# Axis
# ---------------------------------------------------------------------------

class TestNotoDesignPositions:
    def test_positions_follow_notos_avar_not_its_user_axis(self):
        positions = noto_design_positions([noto for _num, _name, noto in WEIGHTS])

        assert positions[0] == 0.0
        assert positions[-1] == 1.0
        assert positions == sorted(positions)
        # Regular instantiates Noto at wght 465: 45.6 % along the user axis,
        # but half way through Noto's design space.
        assert positions[DEFAULT_INDEX] == pytest.approx(0.5005, abs=1e-3)

    def test_non_increasing_weights_are_rejected(self):
        with pytest.raises(ValueError, match="must increase"):
            noto_design_positions([400, 300])


class TestInterVariableWght:
    @pytest.mark.parametrize(
        "weight_num,weight_name,expected",
        [(100, "Thin", 125), (400, "Regular", 400), (700, "Bold", 700), (800, "ExtraBold", 775)],
    )
    def test_public_weight_maps_to_inter_coordinate(self, weight_num, weight_name, expected):
        assert _inter_variable_wght(weight_num, weight_name) == expected

    def test_edge_weight_with_wrong_public_weight_is_rejected(self):
        with pytest.raises(ValueError, match="usWeightClass 100"):
            _inter_variable_wght(200, "Thin")

    def test_regular_master_source_is_instantiated_from_inter_variable(self, tmp_path):
        """Middle weights also come from InterVariable for the variable build."""
        path = _build_inter_variable_instance(FAMILIES["normal"], 400, "Regular", str(tmp_path))

        assert path.endswith("Inter-Regular-wght400-opsz14.ttf")
        font = TTFont(path)
        assert "fvar" not in font and "gvar" not in font
        assert font["OS/2"].usWeightClass == 400


# ---------------------------------------------------------------------------
# Merge
# ---------------------------------------------------------------------------

class TestMergeMasters:
    def test_axis_spans_the_public_weights_with_regular_default(self, variable_font):
        (axis,) = variable_font["fvar"].axes

        assert axis.axisTag == "wght"
        assert (axis.minValue, axis.defaultValue, axis.maxValue) == (100, 400, 800)
        assert variable_font["OS/2"].usWeightClass == 400

    def test_avar_maps_public_weights_onto_design_positions(self, variable_font):
        segments = variable_font["avar"].segments["wght"]

        def mapped(weight: int) -> float:
            user = (weight - 400) / (300 if weight < 400 else 400)
            return next(v for k, v in segments.items() if k == pytest.approx(user, abs=1e-3))

        default = POSITIONS[DEFAULT_INDEX]
        for (weight_num, _name, _noto), position in zip(WEIGHTS, POSITIONS):
            span = default - POSITIONS[0] if weight_num < 400 else POSITIONS[-1] - default
            assert mapped(weight_num) == pytest.approx((position - default) / span, abs=1e-3)

    def test_linear_glyphs_keep_only_the_anchor_masters(self, variable_font):
        assert _peaks(variable_font, "cjk") == [-1.0, 1.0]

    def test_rounding_noise_within_tolerance_still_counts_as_linear(self, variable_font):
        assert max(abs(noise) for noise in NOISE) <= LINEAR_TOLERANCE
        assert _peaks(variable_font, "noisy") == [-1.0, 1.0]

    def test_non_linear_glyphs_keep_every_master(self, variable_font):
        assert len(_peaks(variable_font, "latin")) == len(WEIGHTS) - 1

    def test_latin_glyph_names_keep_every_master_even_when_linear(self, variable_font):
        assert len(_peaks(variable_font, "named")) == len(WEIGHTS) - 1

    @pytest.mark.parametrize("index", range(len(WEIGHTS)))
    def test_named_weight_reproduces_its_master(self, variable_font, index):
        weight_num, _name, _noto = WEIGHTS[index]
        master = _master(index)
        instance = instancer.instantiateVariableFont(
            variable_font, {"wght": weight_num}, inplace=False
        )

        for glyph_name in ("cjk", "latin", "named"):
            assert _x_max(instance, glyph_name) == pytest.approx(
                _x_max(master, glyph_name), abs=1
            )
            assert instance["hmtx"][glyph_name][0] == pytest.approx(
                master["hmtx"][glyph_name][0], abs=1
            )
        assert instance["glyf"]["composite"].components[0].x == pytest.approx(
            master["glyf"]["composite"].components[0].x, abs=1
        )
        # The noisy glyph is smoothed onto the anchors' line.
        assert _x_max(instance, "noisy") == pytest.approx(
            _x_max(master, "noisy"), abs=LINEAR_TOLERANCE + 1
        )
        assert instance["hmtx"]["noisy"][0] == pytest.approx(
            master["hmtx"]["noisy"][0], abs=LINEAR_TOLERANCE + 1
        )

    def test_advance_variation_follows_the_same_masters_as_the_outline(self, variable_font):
        """HVAR must not pick a smoothed glyph's advance up from a dropped master."""
        hb = pytest.importorskip("uharfbuzz")
        weight_num, _name, _noto = WEIGHTS[1]
        assert NOISE[1] > 1
        buf = io.BytesIO()
        variable_font.save(buf)
        hb_font = hb.Font(hb.Face(hb.Blob(buf.getvalue())))
        hb_font.set_variations({"wght": weight_num})
        # The instancer derives hmtx from the outline's phantom points.
        instance = instancer.instantiateVariableFont(
            variable_font, {"wght": weight_num}, inplace=False
        )

        hvar_advance = hb_font.get_glyph_h_advance(variable_font.getGlyphID("noisy"))

        assert hvar_advance == pytest.approx(instance["hmtx"]["noisy"][0], abs=1)
        assert hvar_advance - _x_max(instance, "noisy") == pytest.approx(100, abs=1)

    def test_named_instances_match_the_static_weights(self, variable_font):
        name = variable_font["name"]
        instances = variable_font["fvar"].instances

        assert [
            (
                name.getDebugName(instance.subfamilyNameID),
                name.getDebugName(instance.postscriptNameID),
                instance.coordinates["wght"],
            )
            for instance in instances
        ] == [
            (
                weight_name,
                "GenInterfaceTCVariable"
                if weight_name == "Regular"
                else f"GenInterfaceTCVariable-{weight_name}",
                weight_num,
            )
            for weight_num, weight_name, _noto in WEIGHTS
        ]

    def test_identity_records_name_the_variable_family(self, variable_font):
        name = variable_font["name"]

        assert name.getDebugName(1) == "Gen Interface TC Variable"
        assert name.getDebugName(2) == "Regular"
        assert name.getDebugName(3) == "1.2.3;GenInterfaceTCVariable-Regular"
        assert name.getDebugName(4) == "Gen Interface TC Variable"
        assert name.getDebugName(6) == "GenInterfaceTCVariable"
        assert name.getDebugName(25) == "GenInterfaceTCVariable"
        # The master's static typographic names must not leak through.
        assert name.getDebugName(16) is None
        assert name.getDebugName(17) is None
        # Project policy: Windows Unicode name records only.
        assert {record.platformID for record in name.names} == {3}

    def test_stat_lists_every_weight_and_links_regular_to_bold(self, variable_font):
        stat = variable_font["STAT"].table
        name = variable_font["name"]

        assert [axis.AxisTag for axis in stat.DesignAxisRecord.Axis] == ["wght"]
        values = stat.AxisValueArray.AxisValue
        assert [
            (name.getDebugName(value.ValueNameID), value.Value) for value in values
        ] == [(weight_name, weight_num) for weight_num, weight_name, _noto in WEIGHTS]
        regular = next(value for value in values if value.Value == 400)
        assert regular.Format == 3
        assert regular.LinkedValue == 700
        assert regular.Flags & 0x2  # elidable
        assert all(value.Flags == 0 for value in values if value is not regular)
        assert stat.ElidedFallbackNameID == 2

    def test_master_count_must_match_the_weights(self):
        with pytest.raises(ValueError, match="Expected 8 masters"):
            merge_masters(_masters()[:3], FAMILIES["normal"], positions=POSITIONS)

    def test_masters_with_a_different_glyph_order_are_rejected(self):
        masters = _masters()
        masters[5].setGlyphOrder([*GLYPH_ORDER[:-2], GLYPH_ORDER[-1], GLYPH_ORDER[-2]])

        with pytest.raises(ValueError, match="SemiBold master glyph order differs"):
            merge_masters(masters, FAMILIES["normal"], positions=POSITIONS)

    def test_masters_with_incompatible_outlines_are_rejected(self):
        """varLib only warns and skips such a glyph; the build must not ship it."""
        masters = _masters()
        masters[6] = _master(6, latin_points=3)

        with pytest.raises(ValueError, match="incompatible masters.*latin"):
            merge_masters(masters, FAMILIES["normal"], positions=POSITIONS)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

class TestCli:
    def test_defaults_to_every_family(self):
        args = _parse_args([])

        assert args.family == "all"
        assert args.master is None and not args.merge

    def test_rejects_unknown_family_and_zero_jobs(self):
        with pytest.raises(SystemExit):
            _parse_args(["serif"])
        with pytest.raises(SystemExit):
            _parse_args(["--jobs", "0"])

    def test_worker_commands_round_trip_through_the_parser(self):
        master = _parse_args(_worker_command("all", "--master", "Bold")[3:])
        merge = _parse_args(_worker_command("display", "--merge")[3:])

        assert (master.family, master.master, master.jobs) == ("all", "Bold", 1)
        assert (merge.family, merge.merge, merge.jobs) == ("display", True, 1)

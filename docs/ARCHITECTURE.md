# Gen Interface TC — Architecture

## Overview

Gen Interface TC is a font build pipeline (no app, no UI). A `make` target
turns vendor sources into distributable TTF / WOFF2 / npm artifacts. Each
weight passes through three Python stages, then a static demo site
consumes the published webfont package.

```
┌────────────────────────────────────────────────────────────────────┐
│  Source                                                            │
│    vendor/fonts/Inter-4.1/extras/ttf/Inter-{Weight}.ttf            │
│    vendor/fonts/Inter-4.1/extras/ttf/InterDisplay-{Weight}.ttf     │
│    vendor/fonts/Inter-4.1/InterVariable.ttf                        │
│    vendor/fonts/Noto_Sans_TC/NotoSansTC-VariableFont_wght.ttf      │
└─────────────────────────────┬──────────────────────────────────────┘
                              │
        ┌─────────────────────▼──────────────────────────┐
        │  font/build.py  (one job per weight)            │
        │                                                 │
        │   [1/3] Bake — font-baker, base-only            │
        │         Noto wght axis → static TTF             │
        │         metadataMode=inheritBase                │
        │         output.upm=2048                         │
        │         (shared by both families)               │
        │             ↓  then per family:                 │
        │   [2/3] Proportionalise — proportional.py       │
        │      palt → hmtx + punctuation ss09                │
        │         tracking (hmtx + normal-family vmtx)    │
        │         + strip extreme bbox                    │
        │             ↓                                   │
        │   [3/3] Merge — font-baker                      │
        │         Inter (sub) + proportional Noto (base)  │
        │         subFont.excludeCodepoints keeps         │
        │         CJK-conventional symbols on Noto        │
        │         output.upm=2048, metricsSource=sub      │
        │         project version + manufacturer stamp    │
        │         in-memory patch, saved once:            │
        │           coverage order, vmtx, ss09/halt/vhal, │
        │           default-ignorable cmap fillers        │
        │         validate final cmap / glyph references  │
        │             ↓                                   │
        │   dist/ttf/  (one TTF per family × weight)      │
        │                                                  │
        └─────────────────────┬───────────────────────────┘
                              │
        ┌─────────────────────▼──────────────────────────┐
        │  font/variable.py — variable fonts (wght)       │
        │     8 masters per family through the same       │
        │     build_family stages, Latin always from      │
        │     InterVariable; fontTools varLib merge       │
        │     dist/ttf/<Family> Variable/ (one per family)│
        │     independent of the static TTFs above        │
        └─────────────────────┬───────────────────────────┘
                              │
        ┌─────────────────────▼──────────────────────────┐
        │  webfont/build.py — unicode-range subsetting    │
        │     google-traditional-chinese strategy (default) →        │
        │     all.css + per-weight CSS + WOFF2 chunks     │
        │     dist/webfont/gen-interface-tc/              │
        └─────────────────────┬───────────────────────────┘
                              │
        ┌─────────────────────▼──────────────────────────┐
        │  release/build.py — packaging                   │
        │     dist/release/github/   → GitHub Releases    │
        │     dist/release/npm/      → npm publish        │
        │     dist/release/webfonts/ → self-hosting       │
        └─────────────────────┬───────────────────────────┘
                              │
        ┌─────────────────────▼──────────────────────────┐
        │  site/  — Vite static demo                      │
        │     loads webfont via jsDelivr (npm CDN)        │
        │     built locally; not deployed                 │
        └─────────────────────────────────────────────────┘
```

## Data Flow

### 1. Build a Font Weight (`font.build`)

```
For each weight in WEIGHTS:
  → font-baker bake: variable Noto → static TTF
                    (dist/intermediate/NotoSansTC-<Weight>-Inst.ttf)
                    inheritBase passes designer/OFL/version
                    through; only weight is stamped. The bake does not
                    depend on the family, so both families reuse it.
For each family in FAMILIES at that weight:
  → choose Inter source:
      - ExtraLight through Bold use vendor static Inter/InterDisplay TTFs
      - Thin and ExtraBold are instantiated from InterVariable.ttf:
          Gen Interface TC         : opsz=14, wght=125 / 775
          Gen Interface TC Display : opsz=32, wght=125 / 775
        The generated static instances are stamped back to usWeightClass
        100 / 800 so output metadata follows the public weight names, not
        the internal wght-axis coordinates.
  → load the shared inst, read baseline palt and vhal from Noto Variable and scale
    both to the active 2048-UPM build grid
  → bake Noto palt at full strength except ss09 punctuation,
    whose palt is split into a 34% baked base + 66% ss09 residual
    (glyphs without palt keep metrics)
  → make_proportional bakes palt → hmtx (ss09 punctuation via reduced_palt)
    and removes palt/vpal/halt/vhal/vkrn;
    horizontal palt residuals and baseline vhal records are held for final
    ss09 alternates while vertical vpal/vkrn behavior is not exposed
  → _apply_tracking widens advances + half-balances LSB
    using reverse-cmap kana / punctuation classification
    except repeatable no-gap symbols in family["trackingIgnore"]
  → normal-family vertical tracking adds +9 design units to CJK
    vmtx advances before the Inter merge; Display stays at +0
  → _apply_glyph_spacing applies family["glyphSpacing"] sidebearing tweaks
  → _strip_extreme_glyphs neutralises vertical iteration marks 〱-〵
    (1000-UPM design thresholds: yMax > 1200 / yMin < -400)
  → font-baker merge: Inter source + proportional Noto
                     subFont.excludeCodepoints = SUB_EXCLUDE_CODEPOINTS
                     keeps CJK-conventional symbols on Noto;
                     font-baker also auto-renames glyph-name collisions
                     (e.g. Inter U+0298 vs Noto U+25CE both `uni25CE`)
                     family/weight stamped to "Gen Interface TC …"
                     output.upm=2048 preserves Inter's native grid
                     metricsSource=sub anchors hhea on Inter
                     project version stamped into name metadata
                     manufacturer / manufacturerURL stamped
  → load the merged TTF once and patch it in memory (saved once at the
    end): re-sort GSUB/GPOS coverage tables by the final merged glyph IDs
    (fontTools reorderGlyphs), then rescale CJK vmtx against the
    in-memory proportional Noto
  → install punctuation-only ss09 against final glyph names: horizontal
    alternates use palt residuals, while vertical-form alternates use full
    baseline vhal deltas; without optional spacing, vertical writing stays
    on the basic full-width grid
  → re-synthesize GPOS halt and vhal from those same retargeted ss09 deltas
    so Chromium CSS text-spacing-trim works in horizontal and vertical flows;
    chws and vchw are intentionally absent
  → add post-merge default-ignorable zero-width glyphs for U+200C, U+200D,
    and U+FE00-U+FE0F to format 4 / format 12 cmap tables. These empty glyphs
    prevent literal composers from rendering tofu for emoji variation
    selectors or ZWJ after a base text symbol resolved to Gen Interface TC;
    format 14 UVS data is not modified.
  → save, then reload and validate final TTF integrity: .notdef at GID 0,
    maxp count, cmap targets, composite components, and GSUB/GPOS compilation
```

`font.build --jobs N` dispatches one job per weight in parallel; each job
bakes Noto once and then builds every selected family from that bake. The
Makefile uses `FONT_JOBS ?= 8`, so `make font` builds the full 2-family ×
8-weight TTF matrix with one worker per weight. Jobs run as plain child
interpreters (`src/parallel.py`) rather than `ProcessPoolExecutor`, whose
spawn path has hung on macOS/pyenv (issue #33). SIGINT / SIGTERM are
deferred while the runner is active (`deferred_signals`): they are recorded,
checked at safe points, and re-raised only after every started child has been
terminated and reaped (kill fallback after 10 s). A recorded signal wins
over a child failure, which is kept as its `__cause__`. Handler swaps always run
to completion: if a handler raises midway (for example a SIGINT taken by
another thread, which Python still handles on the main thread), the swap is
retried and the interruption re-raised only once every handler is set.
Blocking both signals with `pthread_sigmask` on the calling thread narrows the
window further where available, but is not relied on. The same cleanup applies on a child failure. `webfont.build` holds the deferral across its whole temp task
directory lifetime. The shared Noto bake is
scoped by weight; proportional intermediates are scoped by family and weight.

### 1b. Build the Variable Fonts (`font.variable`)

```
For each weight in WEIGHTS (one job per weight):
  → bake Noto exactly as the static build does, into the variable
    build's own dist/intermediate/variable/ directory
For each family at that weight:
  → instantiate InterVariable at the family opsz and the weight's wght
    (125 / 200 / 300 / 400 / 500 / 600 / 700 / 775) — every weight, not
    only Thin / ExtraBold, so all masters share one point structure
  → build_family(...) with that Latin source, writing
    dist/intermediate/variable/<Prefix>-<Weight>-Master.ttf
For each family (one job per family):
  → load the 8 masters, require identical glyph order
  → place the masters at Noto's design-space positions
    (0, 0.136, 0.327, 0.5005, 0.6425, 0.769, 0.89, 1) and map the public
    weights 100-800 onto them (this becomes avar)
  → find glyphs whose non-anchor masters lie within 3 units of the line
    between Thin / Regular / ExtraBold; drop those glyphs (glyf, hmtx,
    vmtx) from the five non-anchor masters in memory
  → fontTools varLib.build: fvar, avar, gvar, HVAR, VVAR, BASE and GPOS
    variations; every glyph must end up with a gvar entry
  → stamp family / PostScript / instance names and build STAT
  → save dist/ttf/<Family> Variable/<Prefix>Variable.ttf, reload, validate
```

`font.variable --jobs N` runs the master jobs and then the merge jobs through
the same child-interpreter runner as `font.build`. On 4 cores the masters take
about 100 s and each merge about 60 s (peak about 1.3 GB per merge).

### 2. Subset for the Web (`webfont.build`)

```
Read dist/ttf/{family}/{family}-{weight}.ttf
  → planner picks strategy:
      google-traditional-chinese (default) — replays Google Fonts' Traditional Chinese
                                  unicode-range slices (~120 chunks)
      gen              — hand-tuned slice plan
  → for each (family × weight × slice):
      fontTools.subset → WOFF2 chunk
      .nam file → human-readable codepoint list
  → emit @font-face per slice with `unicode-range:` guard
  → write all.css (full family) + per-weight CSS files
    using relative ./w/... WOFF2 URLs for npm/self-hosting
  → manifest.json with sizes / brotli sizes for benchmarking
```

### 3. Package & Publish (`release.build`)

```
require dist/ttf/ (static + variable) + dist/webfont/gen-interface-tc/
  → zip GenInterfaceTC-<version>.zip (TTF, all weights × both families,
    plus one variable TTF per family)
  → copy webfont package → npm/      (with package.json + README.md)
  → copy webfont package → webfonts/ (Pages-hosted mirror)
  → add cdn/*.css entrypoints with version-pinned jsDelivr WOFF2 URLs
  → manifest.json with version, tag, asset URLs
```

## Build Pipeline (`font/build.py`)

### Stage 1 — Bake variable to static

font-baker runs in base-only mode against Noto Variable. The wght axis is
pinned to the family's per-weight value (off-grid: e.g. `465` for Regular,
`690` for SemiBold — Noto's axis is non-linear and stems read lighter than
Inter at the round positions). `output.metadataMode = "inheritBase"` keeps
Noto's identity records (designer, OFL, manufacturer, version) intact, so
the inst TTF carries clean source metadata into Stage 2 without manual
save/restore.

`output.upm = 2048` is set at this first stage. Noto's source is 1000 UPM,
but Inter / Inter Display are native 2048 UPM; moving the Noto intermediate
onto Inter's grid before project-owned spacing work avoids rounding Inter
down to 1000 UPM in the final merge. font-baker is expected to scale the
full glyph order here, including unmapped vertical alternates that can still
carry palt records.

### Stage 2 — Proportionalise + tune metrics

Four sub-passes, all in-place on the inst:

1. **palt baking / punctuation ss09** (`proportional.make_proportional`) — palt values are
   read from Noto Variable's baseline vendor palt, then scaled from Noto's
   1000-UPM source grid to the active 2048-UPM build grid. Noto Sans TC
   registers one `palt` / `vhal` FeatureRecord per script/langsys pair, all
   pointing at the same lookup; the reader deduplicates shared lookup indices
   so a record is counted once per applied feature, not once per script. Noto's Thin
   through SemiBold palt records are identical, but Bold / ExtraBold switch
   to a heavier FeatureVariation set; Gen Interface TC intentionally keeps
   the baseline palt coverage and values across every output weight so heavy
   weights do not abruptly tighten kana / fullwidth Latin.
   XPlacement/XAdvance pairs are added to LSB / advance, outlines shifted.
   Most Noto palt entries are
   baked at full strength, but punctuation listed in `PALT_FEATURE_CHARS`
   is split: 34% of the palt adjustment is baked into `hmtx` so the glyph is
   still tightened by default, and the remaining 66% is held for a final
   punctuation-only `ss09` stylistic set named "半形標點". The ss09 UI label
   is written as Windows Unicode name records only (en 0x409 / zh-TW 0x404,
   `mac=False`), matching ofl-font-baker 0.4.8+'s policy of shipping no
   Macintosh name records. For Noto's common
   `XAdvance=-500` punctuation records at the 1000-UPM source scale, the
   equivalent 2048-UPM record is `-1024`; palt-off gets `-348` baked into
   the base advance and enabling `ss09` applies the remaining `-676`.
   Runtime `vpal` is not reinstalled and vertical `vkrn` is stripped.
   Production builds instead read Noto's baseline `vhal`: its full adjustment
   is applied to vertical-form `.ss09` alternates because vertical metrics have
   no baked base fraction. Without `ss09` or `text-spacing-trim`, vertical
   writing remains on the basic full-width grid. `make_proportional` strips
   `palt`, `vpal`, `halt`, `vhal`, and `vkrn`; after the final merge, fresh
   `halt` and `vhal` features are synthesized from the same horizontal and
   vertical adjustments as `ss09` so Chromium can apply CSS
   `text-spacing-trim` in both flows. `chws` and `vchw` remain intentionally
   absent. Glyphs without palt entries are not
   automatically sidebearing-squeezed; they keep their original
   `hmtx` unless a later explicit spacing rule touches them.
   `U+30FB` (・) is split from Noto's shared `uni2027` glyph before palt
   baking so `U+2027` (‧) and `U+30FB` (・) can carry separate optional
   spacing records when needed. Both the source palt and baseline vhal record
   are copied to the new `uni30FB` glyph so the split preserves horizontal and
   vertical optional spacing.
2. **Tracking** (`_apply_tracking`, `_apply_vertical_tracking`) — advance grows by `tracking`;
   `tracking // 2` is added to LSB so the outline sits centred in the
   wider slot. Kana / punctuation get a separate `trackingKana` value
   when set on the family. Classification is reverse-cmap first because this
   is a user-facing codepoint policy: if one glyph is shared by a kana /
   punctuation codepoint and a non-kana codepoint, it receives the kana
   tracking value. The exceptions are ideograph-grid-aligned codepoints
   `U+3000` Ideographic Space, `U+FF0F` Fullwidth Solidus, and `U+FF3C`
   Fullwidth Reverse Solidus; they stay on base tracking (`+30` in the normal
   family) rather than kana tracking so their advance aligns with hanzi.
   Unencoded GSUB alternates fall back to tolerant `uniXXXX` glyph-name parsing.
   These constants are authored on the 1000-UPM design grid (`+30` / `+45` for
   the normal family) and scaled to the active UPM before application.
   `trackingIgnore` accepts codepoints / ranges
   and skips glyphs resolved through cmap for the same codepoint-policy reason.
   The default ignore list keeps
   the Noto tracking stage from widening Box Drawing (`U+2500-U+257F`),
   Block Elements (`U+2580-U+259F`), two-dot / midline leaders
   (`U+2025`, `U+22EF`), halfwidth middle dot (`U+FF65`), `U+3030`,
   vertical/compat leader
   forms (`U+FE19`, `U+FE30-U+FE34`, `U+FE49-U+FE4F`), two-/three-em
   dashes (`U+2E3A`, `U+2E3B`), fullwidth low line (`U+FF3F`), and
   fullwidth macron (`U+FFE3`).
   Any build policy that needs glyph names from user-facing codepoints
   resolves through cmap rather than trusting `uniXXXX` glyph-name parsing:
   Noto can ship Han glyphs as `cidNNNNN` or post-substitution names.
3. **Per-glyph spacing** (`_apply_glyph_spacing`) — manual fallback for
   the rare glyph whose sidebearings still read off after palt + uniform
   tracking. The family's `glyphSpacing` dict maps a codepoint or
   character to a `(lsb_delta, rsb_delta)` pair, authored at 1000 UPM and
   scaled before application: `lsb_delta` increases
   hmtx LSB and advance by the same amount, while `rsb_delta` only grows
   advance on the right. Outline coordinates are never touched. Populate
   sparingly — each entry hand-tuned for one glyph against a specific
   neighbour rhythm. It resolves targets through cmap because the setting is
   also a user-facing codepoint policy. Refer to `FAMILIES` in `font/build.py` for the
   current set of adjustments. Small hiragana / katakana use this layer to
   add explicit margin on both sides after palt, because the small forms
   otherwise read too tight in UI text; most small kana use 15 units per
   side, with a few optical exceptions such as small katakana i (`ィ`),
   small katakana ya (`ャ`), and small hiragana yo (`ょ`). Punctuation,
   including `U+30FB` (・), is intentionally not handled here: it passes
   through tracking, already keeps the 34% palt base baked in by default,
   and the explicit `ss09` feature applies the remaining tightening.
   The normal family also applies `verticalTracking = 9` design units to
   CJK vertical-body glyphs on the pre-merge Noto intermediate. This
   updates only `vmtx.advanceHeight`; top sidebearing / vertical origin stay
   unchanged so the vertical display box is preserved while vertical text gets
   a slightly looser rhythm. The Display family keeps `verticalTracking = 0`.
4. **Bbox strip** (`_strip_extreme_glyphs`) — see [Vertical metrics]
   below.

### Stage 3 — Merge with Inter

font-baker merge mode: Inter is sub, the proportional Noto is base.
`subFont.excludeCodepoints = SUB_EXCLUDE_CODEPOINTS` lists the CJK-conventional
symbols that must keep the Noto outline (`①` `Ⓐ` `※` `◯` …); font-baker
strips those entries from Inter's cmap before the merge so the base glyph
survives. font-baker additionally auto-detects cross-codepoint glyph-name
collisions — Inter's U+0298 (`ʘ`) and Noto's U+25CE (`◎`) both ship under
the glyph name `uni25CE`; rather than letting Inter's outline overwrite
`◎`, font-baker renames the sub glyph to `uni25CE.sub`. Together the two
mechanisms cover both direct overlaps and the trickier name-collision case
without any manual cmap surgery in this project.

`output.upm = 2048` preserves Inter's native coordinate grid in the final TTF,
and `output.metricsSource = "sub"` anchors the merged hhea / OS/2 envelope on
Inter so Latin metrics drive line height. `BASELINE_OFFSET = 25` is a 1000-UPM
design value (built as `51` at 2048 UPM) that nudges Noto up so CJK ideographs
share an optical baseline with Latin caps; `SCALE = 0.925` is still the optical
CJK design scale, not the UPM conversion. It shrinks Noto so a CJK character
lines up in width with Inter's cap-height — a
typographic convention for Latin/CJK pairing where CJK is slightly down-scaled
to feel proportionate.

After the merge, CJK vertical body metrics are recomputed as well:
Noto-source `vmtx` advance heights are scaled by `SCALE`, and top sidebearings
are derived from the pre-merge vertical origin after applying the same
baseline-based transform (`originY * SCALE + BASELINE_OFFSET`). This keeps the
vertical writing body from staying at the original 2048-square while the
outline has been optically scaled down. Any pre-merge vertical tracking already
present in the source `vmtx` advance is carried through this same scale. ASCII Latin keeps its original vertical
metrics; kana, CJK, fullwidth forms, CJK punctuation, and vertical-form
alternates follow the Noto scale. If font-baker renamed a Noto/base glyph
during merge, the metric pass resolves the source glyph through the shared
Unicode codepoint and writes the scaled metric back to the final renamed glyph.

`output.version` is read from `pyproject.toml` via the shared
`project_metadata.project_version()` helper, so final TTF nameID 5 and
nameID 3 carry the same project/release version as the release zip / npm
package / site metadata. OpenType version comparison only uses the leading
`major.minor` numeric prefix, so a project version like `1.2.3` appears in
name strings while `head.fontRevision` resolves to the numeric `1.2`
prefix. `output.manufacturer = "Gen Interface TC Project"`, `output.manufacturerURL =
"https://github.com/hensuu/gen-interface-tc"` stamp nameID 8 / 11 on every released TTF.
After the merge, the TTF is reloaded and saved once with fontTools so
GSUB/GPOS coverage tables are sorted against the final merged glyph order.
Then the minimal runtime `ss09` behavior is rebuilt from codepoint-keyed
horizontal records and baseline-vhal vertical records captured before the
merge. Encoded vertical forms are retargeted through the final cmap, while
unmapped vertical alternates use the surviving glyph-name fallback. This matters
for shared Noto glyphs such as `U+FF40` (｀), which uses Noto's `uni2035`
before merge but may be renamed to `uni2035.orig` when Inter also provides
`U+2035`. Because this final install happens after the merge, the saved
residual records are also scaled by `SCALE` so live `ss09` alternates match
the optically scaled Noto base. The retargeted horizontal and vertical values
are also installed as GPOS SinglePos `halt` and `vhal` features so Chromium's
CSS `text-spacing-trim` activates in either writing mode. Contextual `chws`
and `vchw` are not created.

## Variable Fonts (`font/variable.py`)

One variable TTF per family, each with a single `wght` axis:

| Family name | File | Axis |
|---|---|---|
| Gen Interface TC Variable | `GenInterfaceTCVariable.ttf` | `wght` 100-800, default 400 |
| Gen Interface TC Display Variable | `GenInterfaceTCDisplayVariable.ttf` | `wght` 100-800, default 400 |

The family names carry "Variable" (as Inter's "Inter Variable" does) so the
variable and static fonts can be installed side by side. The two families
stay separate files rather than an `opsz` axis: they differ in CJK tracking,
which is a family-level policy here, not an optical-size one.

### Masters

A variable font needs every master to share glyph order and point
structure. The static TTFs cannot serve as masters: ExtraLight through Bold
use the vendor static Inter TTFs, whose outlines were built separately per
weight (about 700 glyphs differ in point count from the variable source).
The variable build therefore runs `build_family` again with an
InterVariable instance as the Latin source for every weight. Everything
else — Noto bake, palt baking, tracking, bbox strip, merge, ss09 / halt /
vhal, default-ignorable glyphs — is the static pipeline unchanged, so a
master differs from the static TTF of the same weight only in those Latin
outlines (and by at most one unit in a few Latin advances). Thin and
ExtraBold masters are identical to the static TTFs.

### Axis mapping

Noto Sans TC interpolates linearly between its Thin and Black masters in its
own normalized (post-avar) space. `noto_design_positions` reads Noto's
`fvar` / `avar` and converts each weight's Noto `wght` (100, 270, 355, 465,
…, 900) into that space. The masters sit at those positions and the output
`avar` maps the public weights onto them, so every Noto-sourced outline is
a straight line along the output axis. Between two named weights both
scripts interpolate linearly.

The default instance is Regular. Software that ignores variations renders
the default master, so it must not be Thin, even though a Thin default
would halve the CJK variation data.

### Sparse masters

Because Noto outlines are linear along the axis, Thin, Regular and
ExtraBold (the anchors) describe them completely. `_linear_glyphs` tests
every glyph numerically: if each of the five other masters lies within
`LINEAR_TOLERANCE = 3` units (2048 UPM) of the anchors' line — outline
points and phantom points alike — the glyph is removed from those five
masters before the merge. varLib treats them as sparse masters and stores
two delta sets instead of seven. The tolerance covers the rounding noise
of the static pipeline (1000-UPM instance, 2048-UPM scale, optical scale:
up to about 3 units); real non-linearity fails the test and keeps all
eight masters. Glyph names that the merge gives an Inter-sourced glyph
(Inter's glyph order plus font-baker's `.sub` renames) skip the test and
always keep all eight masters, so no Latin outline is approximated.

Of 23 404 glyphs about 20 460 are stored with three masters. The variable
TTF is about 18 MB (glyf 7 MB + gvar 10 MB), against 7.9 MB for one static
weight.

`hmtx` / `vmtx` entries are dropped together with the outline so HVAR /
VVAR use the same masters as gvar for each glyph.

### Names and STAT

`_set_variable_names` writes Windows-only name records, mirroring Inter
Variable: ID 1 / 4 `Gen Interface TC Variable`, ID 2 `Regular`, ID 6 / 25
`GenInterfaceTCVariable`, no ID 16 / 17. The eight named instances reuse
the static weight names with PostScript names
`GenInterfaceTCVariable-<Weight>` (the Regular instance is the bare
`GenInterfaceTCVariable`). STAT lists the eight weights; Regular is
elidable and linked to Bold (700).

### Verification

`font.verify_variable` (`make verify-variable`) instantiates each variable
font at every named weight and compares it with the master of that weight:
identical glyph order and cmap; outlines, component offsets and advances
within 1.5 units for glyphs stored with every master and within 4 units for
anchor-only glyphs; and, when uharfbuzz is installed, identical glyph
sequences and matching positions for sample text with default features,
`ss09` and `halt`. It takes about four minutes.

## Proportional Metrics (`font/proportional.py`)

CJK fonts ship full-width: every glyph occupies the same em-square
regardless of outline width, with `palt` GPOS narrowing kana / Latin
optically at runtime. Apps that don't enable `palt` (Adobe's Japanese
composer, browser fallbacks, anything treating CJK as monospaced for
layout) miss those live adjustments. Gen Interface TC avoids a fully
monospaced fallback by baking most palt values directly into `hmtx`, and by
baking a reduced palt fraction for optional punctuation.

`make_proportional` bakes `palt` values into the static `hmtx` so the
font reads proportional everywhere. Glyphs passed as `reduced_palt` get only
`reduced_palt_scale` of their record baked into the base metrics; the build
captures the residual by codepoint and installs it as punctuation-only `ss09`
after the Inter merge (never as live `palt`). The project uses
`RUNTIME_PALT_BASE_SCALE = 0.34`, so palt-off punctuation is already partially
tightened (`-348` for the common `-1024` palt advance on the 2048-UPM build
grid) while enabling `ss09` reaches the former full Noto palt target.
The production build uses `PALT_FEATURE_CHARS` (48 chars) for horizontal
`ss09` targets. Vertical coverage comes directly from Noto's baseline `vhal`
records.
Encoded records are captured by codepoint and unmapped vertical alternates by
glyph name. Noto `vpal` / `vkrn` behavior is not carried into the final runtime
surface. This avoids double-applying palt to baked kana / Latin while exposing
optional punctuation spacing through horizontal and vertical `ss09`. Only TrueType outlines are supported
— palt baking writes back to `glyf`, not CFF.
Because the Inter merge can rename colliding base glyphs, the build captures
horizontal residuals and encoded vhal records by codepoint before the merge,
then retargets them against the final cmap / glyph order afterward. This codepoint retargeting
only applies to glyphs encoded in the final cmap; named fallback records use
`_retarget_named_adjustments` when an unencoded alternate needs to survive a
merge rename. Those final records are scaled by the final Noto optical scale
(`SCALE = 0.925`) at install time only; the pre-merge
`palt_data` remains on the active UPM grid so baked base metrics
are scaled exactly once by the merge.

`_remove_prop_features` walks GPOS in two coordinated passes:
FeatureRecord deletions and the corresponding LangSys index remap.
Removing a record changes the indices of every later record, so each
LangSys's `FeatureIndex` array is re-keyed against the surviving records.
After feature removal, lookup indices are pruned only when no surviving
feature references them; shared lookups stay intact. Horizontal `kern`
remains in GPOS, while `vkrn` is removed so default vertical writing stays on
the basic body grid. Optional punctuation is handled as GSUB:
`_install_ss09_punctuation_feature` creates horizontal `.ss09` metric
alternates from the former palt residual and vertical-form alternates whose
`vmtx` deltas come from baseline `vhal`, then installs an `ss09` stylistic set
with the UI name "半形標點". Existing horizontal PairPos kerning is extended
to those alternates so `kern` continues to apply after substitution.
Horizontal alternates copy their source glyphs' `vmtx` records, while
vertical-form alternates apply the full vhal advance/placement delta. After `ss09` is
appended, the GSUB `FeatureList` is sorted back into `FeatureTag` order and
all LangSys feature indices are remapped; lookup order is left untouched.

## Vertical Metrics & the Illustrator Box Problem

### Background

In Illustrator, any font with CJK glyphs is forced through the **Japanese
composer**, which fixes leading at `pt × ≈170%`. The Latin-only behaviour
of Inter — line height adjusted per-line based on glyph extents — is not
controllable from the font side.

But Illustrator's **text frame auto-sizing** reads `head.yMax` /
`head.yMin`, so shrinking the head bbox does shrink the vertical padding
of new text frames.

### Stripped glyphs

`_strip_extreme_glyphs` neutralises vertical-text iteration marks
`U+3031-U+3035` explicitly, plus any glyph with `yMax > 1200` or
`yMin < -400` on the 1000-UPM design grid. The thresholds are scaled to the
active font UPM before comparison (about `yMax > 2458` / `yMin < -819` in the
2048-UPM build). In Noto Sans TC the bbox outliers are
the full vertical iteration marks and their `vert` / `vrt2` alternates;
the upper/lower-half remnants (`〳〴〵`) are removed by codepoint because
they are vertical-only and can confuse Adobe's Japanese composer in
horizontal text.

| Glyph | Codepoint | Reason |
|---|---|---|
| `uni3031` 〱 | U+3031 | Vertical kana repeat mark |
| `uni3032` 〲 | U+3032 | Vertical voiced repeat mark |
| `uni3033` 〳 | U+3033 | Vertical kana repeat mark upper half |
| `uni3034` 〴 | U+3034 | Vertical voiced repeat mark upper half |
| `uni3035` 〵 | U+3035 | Vertical kana repeat mark lower half |
| (vert alternate) | (unmapped) | `uni3031` rotated form |
| (vert alternate) | (unmapped) | `uni3032` rotated form |

Outlines are emptied rather than the slots removed, so GSUB / GPOS
indices stay valid; cmap entries are dropped so typing the codepoints
falls through to .notdef.

| | yMin / yMax | span |
|---|---|---|
| Before (vanilla Noto) | -1047 / +1807 | 2.85×em |
| After (final 2048 UPM) | ~-660 / +2269 | ~1.43×em (Inter-equivalent) |

### Design choice — UI font, horizontal only

This font is a **horizontal-only UI / body face**.

- **Vertical typesetting / classical CJK composition: not supported.**
- Strict em-square compliance (Hiragino-style hhea = 880 / -120) is not
  pursued — `metricsSource: "sub"` inherits Inter's ratio (~1.21×em) so
  Vietnamese / accented Latin (~1.11×em) doesn't clip.
- The trade-off is accepted: head bbox is trimmed for Illustrator
  ergonomics; iteration marks 〱〲 won't render in this font and that's
  fine for UI text.

## Webfont Subsetting (`webfont/build.py`)

Only the static families are subset; the variable fonts are distributed as
TTF in the release zip and have no webfont package yet.

The TTF/WOFF2 outputs from `font.build` are too large to load whole on
the web (~5 MB WOFF2 per weight). `webfont.build` slices each weight
along Unicode ranges and emits one `@font-face` rule per slice with a
`unicode-range:` guard. Browsers download only the chunks the page text
references. The plan is cmap/codepoint-driven because `unicode-range` is a
user-facing character policy; `fontTools.subset` performs the layout closure
needed to retain referenced alternates and positioning data inside each WOFF2.
That layout closure preserves the final font's GSUB `ss09` and GPOS
`halt`/`vhal` records in the relevant subsets, enabling Chromium
`text-spacing-trim` in both writing modes in the shipped webfonts; `chws` and
`vchw` remain absent.
Subset WOFF2 generation honors `--jobs` (default: CPU count; the Makefile
passes `WEBFONT_JOBS`, also the CPU count). fontTools subsetting is pure
Python, so threads serialize on the GIL; for `jobs > 1` the tasks are sharded
round-robin into plain child interpreters (`python -m webfont.build
--subset-worker <tasks.json>`, run through `src/parallel.py`). This avoids the
`ProcessPoolExecutor` spawn path that deadlocked on macOS/pyenv under the full
webfont task fan-out (issue #33).

### Strategies

- **`google-traditional-chinese`** *(default)* — replays Google Fonts' Traditional Chinese
  slicing strategy (`vendor/nam-files/slices/traditional-chinese_default.txt`).
  Same chunk boundaries as Google's hosted Noto, so coverage and cache
  behaviour match what users already encounter on most Traditional Chinese sites.
- **`gen`** — hand-tuned plan: Latin / core / kana / Big5 rows 0xA4-0xF9 /
  remaining Han split into `extra_han_slices` even chunks.

### Outputs

```
dist/webfont/gen-interface-tc/
  all.css                # all weights × both families
  400.css                # normal Regular (one per weight)
  display-400.css        # display Regular (one per weight)
  ...
  w/{family}/{weight}/{slice}.woff2
  nam/{slice}.nam        # human-readable codepoint list
  manifest.json          # sizes / brotli sizes per slice
```

These source webfont CSS files intentionally use relative `./w/...`
WOFF2 URLs. `release.build` keeps them for npm installs and self-hosting,
then writes `cdn/*.css` files whose WOFF2 URLs are absolute,
version-pinned jsDelivr URLs:

```
dist/release/npm/
  all.css
  cdn/all.css
  400.css
  cdn/400.css
  display-400.css
  cdn/display-400.css
  README.md              # documents CDN vs self-host entrypoints
```

`benchmark.mjs` (Node) replays a throttled fetch against the local
subsets to validate the slicing pays off vs. a full single-file WOFF2.
The benchmark generates the full WOFF2 from the Regular TTF on demand
(via `webfont.build` without `--all`); it is not part of the release
artifact set.

## Release Packaging (`release/build.py`)

Three downstream consumers, three outputs:

- **GitHub Releases** (`dist/release/github/`) — single
  `GenInterfaceTC-<version>.zip` containing all 16 static TTFs (both
  families × 8 weights) and the 2 variable TTFs, each family in its own
  folder. The asset filename embeds the version so each release is
  linkable unambiguously even after a newer "latest" lands. Full
  single-file WOFF2 is intentionally not redistributed — web delivery
  flows through the npm subset package below; self-hosters can convert
  TTF→WOFF2 trivially with fontTools.
- **npm package** (`dist/release/npm/`) — webfont subsets + a generated
  `package.json` (name, version, files, OFL-1.1 license) and `README.md`.
  Plain `all.css` / per-weight CSS use relative WOFF2 URLs for npm
  installs and self-hosting. The `cdn/*.css` files use absolute,
  version-pinned jsDelivr WOFF2 URLs for direct CDN linking.
- **GitHub Pages mirror** (`dist/release/webfonts/gen-interface-tc/`) —
  static mirror of the webfont CSS / WOFF2 layout, served alongside the
  demo site.

Version is read from `pyproject.toml` (or `GITHUB_REF_NAME` in CI). The
font build also reads `pyproject.toml` through the same shared metadata helper
when stamping final TTF version records, so font bodies and release artifacts
do not diverge. The `manifest.json` next to the github / npm / webfonts dirs
records release URLs for downstream tooling.

## Site (`site/`)

Vite static site under `site/`. Loads the published webfont package via
jsDelivr's npm CDN at runtime — i.e. the live site uses the same npm
artifact a third-party consumer would, exercising the package end-to-end.
It uses the `cdn/*.css` entrypoints because the site links directly to
jsDelivr.
The site is not deployed: this fork has no Pages workflow, and the
`gen-interface-tc` npm package the site loads its fonts from is not
published. `make site` and `make serve` still build and preview it locally,
where text falls back to system fonts until that package exists.

## Tests

```bash
PYTHONPATH=src python3 -m pytest        # full suite (~15s)
```

Tests live under `tests/`, split by surface:

- **`tests/conftest.py`** — shared fixtures: a session-cached subset of
  Noto Variable for tests that need real palt / vpal / vhal / vert / cmap data, and a
  hand-built minimal TrueType (`FontBuilder`) for whole-font mutation
  tests where 17 000 Noto glyphs would be wasteful.
- **`tests/test_font_build.py`** — CLI build selection / shared-bake and
  family-scoped intermediate paths, CJK vertical body scaling, UPM design-unit scaling,
  project-version
  metadata forwarding
  (`SOURCE_UPM = 1000`, `TARGET_UPM = 2048`), `_glyph_codepoint`, `_reverse_cmap`,
  `_is_kana_or_punct`, `_is_kana_or_punct_codepoint`,
  `_is_cjk_codepoint`, `_get_vert_alternates`, `_strip_extreme_glyphs`,
  `_add_default_ignorable_glyphs`,
  `_apply_tracking`, `_apply_vertical_tracking`, `_apply_glyph_spacing`, `_glyphs_for_codepoints`,
  `_split_cmap_codepoint_glyph`, explicit palt/ss09 spacing policy, vertical
  baseline-vhal and ss09/vhal retarget checks, final TTF integrity validation, and
  InterVariable edge-instance source selection for Thin / ExtraBold (each
  edge instance is built once per module and shared across assertions).
- **`src/font/verify_edge_instances.py`** — post-build verification for
  Thin / ExtraBold edge outputs. Confirms the generated InterVariable static
  instances keep the vendor static cmap / GSUB / GPOS surface, contain no
  variation tables, use the requested `wght` / `opsz` coordinates, and that
  final TTF metadata stays at public weights 100 / 800 without leaking
  InterVariable axis names. Legacy name IDs 1/2 are expected as
  `<Family> <Weight>` / `Regular`; IDs 16/17 carry the family / weight.
- **`tests/test_variable.py`** — the variable build on hand-built
  eight-master fonts: Noto design positions, InterVariable coordinates for
  every weight, anchor-only vs. every-master storage (linear, noisy,
  non-linear and Latin-named glyphs), named weights reproducing their
  masters, HVAR following the same masters as gvar, fvar / avar / STAT /
  name records, rejection of mismatched or incompatible masters, and the
  worker CLI.
- **`tests/test_proportional.py`** — `_read_palt`,
  `_shift_glyph_x`, `_remove_prop_features`, `make_proportional` (palt
  baking, reduced-palt base fraction for ss09 punctuation, non-palt metric
  preservation, palt_override precedence, CFF rejection, LangSys index
  validity post-removal), plus `ss09` construction and HarfBuzz shaping.
- **`tests/test_release.py`** — public distribution contracts: GitHub
  asset URL shape (referenced by the site download button), npm package
  layout including `files` glob, generated README, `cdn/*.css` entrypoints,
  and license metadata that jsDelivr / `npm publish` consume.
- **`tests/test_webfont_build.py`** — codepoint range merging, unicode-range
  formatting, Big5 row → codepoint mapping, subset plan non-overlap +
  per-bucket placement, Google-Traditional-Chinese strategy parsing including the
  closing-brace-inside-comment edge case.

| File | Tests | Verifies |
|---|---|---|
| `test_font_build.py` | 113 | CLI build selection, shared-bake / family-scoped intermediate paths, CJK vertical body scaling/tracking, UPM scaling policy, project-version metadata forwarding, glyph-name parsing, reverse-cmap kana / punctuation classification, CJK classification, GSUB/GPOS walk, baseline palt/vhal policy, bbox strip, default-ignorable zero-width glyph insertion, tracking, final TTF integrity validation, ss09/halt/vhal feature retargeting, final runtime feature scaling, InterVariable edge-instance compatibility |
| `test_proportional.py` | 30 | palt extraction, cumulative SinglePos lookup reading, glyph translation, GPOS feature removal including vkrn, reduced-palt base fraction, ss09 construction + shaping including vertical no-op coverage |
| `test_parallel.py` | 12 | Child-interpreter runner: SIGTERM to the parent, a signal mid-spawn, or a signal mid-cleanup still stops and reaps every child (incl. a SIGTERM-ignoring one); a failing child raises and stops its siblings; deferred SIGINT/SIGTERM re-raise on exit (winning over a block exception), restore handlers even when a signal lands mid-restore (directly or through another thread), roll back an interrupted setup, and are not shared with other threads |
| `test_release.py` | 7 | Version resolution (pushed tag vs. branch ref vs. pyproject), release zip file list (16 static + 2 variable TTFs), GitHub asset URL contract, npm package layout (files glob, license, README, self-host/CDN CSS entrypoints at root) |
| `test_variable.py` | 35 | Variable naming / paths, Noto design positions, sparse-master selection, instance fidelity, HVAR / gvar agreement, fvar / avar / STAT / name records, master validation, worker CLI |
| `test_webfont_build.py` | 43 | Range merge / dedup, unicode-range formatting incl. 5-digit, Big5 row mapping, subset plan placement / non-overlap / coverage, strategy parser edge cases |

## Commands

| Command | Purpose |
|---|---|
| `make font` | Build TTF for both families × all weights with `FONT_JOBS ?= 8` (one job per weight) |
| `make verify-edge-instances` | Build Thin / ExtraBold and verify InterVariable edge instance + final TTF metadata |
| `make variable` | Build the variable TTF of both families (builds its own masters; independent of `make font`) |
| `make verify-variable` | Build the variable TTFs and compare every named weight with its master |
| `make webfont` | Build unicode-range subsets (depends on `font`) |
| `make release` | Build GitHub zips + npm + Pages package (depends on `webfont` and `variable`) |
| `make webfont-benchmark` | Throttled fetch benchmark of slicing strategy (builds only normal Regular) |
| `make npm-pack` | Dry-run npm package inspection |
| `make npm-publish` | Publish to npm |
| `make site` | Build the demo site into `site/dist/` (local only; not deployed) |
| `make serve` | Local Vite dev server for the site |
| `make clean` | Remove `dist/` and `site/dist/` |
| `python3 -m font.build --jobs 8 [family] [weight ...]` | Build the full matrix or a slice in parallel (e.g. `normal Regular`) |
| `python3 -m font.verify_edge_instances` | Verify built Thin / ExtraBold edge outputs |
| `python3 -m font.variable --jobs 8 [family]` | Build the variable TTFs (`normal`, `display` or `all`) |
| `python3 -m font.verify_variable` | Verify built variable TTFs against their masters |
| `python3 -m pytest` | Run the test suite |

CI: `.github/workflows/release.yml` is the only workflow. Tests therefore
run in CI only as part of a release; run `python3 -m pytest` locally before
pushing other changes. It runs the tests, `make release`, and publishes
`GenInterfaceTC-<version>.zip` as a GitHub Release. A push to `main` ships
the `pyproject.toml` version when it has no release yet (and is a no-op
otherwise), so a version bump is all a release takes; a `v*` tag push or a
manual dispatch also publishes, and a tag that does not match the version
fails the run. See `src/release/README.md` for the same flow run locally
(`make release` + `gh release upload`).

## Dependencies

### Python

- `ofl-font-baker` (>= 0.4.11) — Composite font merge engine. Inherits
  base/sub identity records via `metadataMode`. Drives Stage 1 (bake)
  and Stage 3 (merge) of the build pipeline. 0.4.0 added
  `subFont.excludeCodepoints` and glyph-name collision rename, used by
  the merge step to keep CJK-conventional symbols on Noto. 0.4.1
  preserves vertical metrics (`vmtx` / `VORG`) and `vert` / `vrt2`
  GSUB mappings when glyphs are renamed or duplicated during the merge,
  so vertical typesetting of overridden glyphs continues to land at the
  base font's intended position. 0.4.5 adds `output.upm`, used by both
  the Noto bake and final merge stages to keep the pipeline on the 2048 UPM
  Inter grid. 0.4.6 scales layout tables when `output.upm` is applied, so
  the proportional and vertical positioning data consumed by this pipeline
  stays on the active build grid. 0.4.7 omits empty optional name records,
  avoiding macOS Font Book warnings for blank designer / designer URL
  metadata.
- `fonttools` (>= 4.67.0) — Font parsing, instancer, subsetter, GPOS / GSUB
  table editing.
- `brotli` (>= 1.2.1) — Explicit WOFF2 compression dependency.
- `pytest` (>= 9.1.1) — Test runner.
- `uharfbuzz` (>= 0.57.0) — Development dependency so shaping tests run rather than skip.

Version 0.4.11 is a performance release: it saves the merged font once
(probing only GPOS for the hb.repack kern fallback), skips a redundant deep
copy of Latin lookups, and removes quadratic glyph-order loops. All 16 TTFs
and 2048 WOFF2 subsets built with it are table-identical to 0.4.10 builds,
and `make font` dropped from ~58 s to ~45 s.
Version 0.4.10 requires patched Brotli 1.2.1 or later; the font generation code is unchanged from 0.4.9.
Version 0.4.9 adds guarded package export destinations and staged replacement with rollback to preserve existing exports on failure.

### Node.js (site only)

- `vite` — Build tool / dev server.
- The site has no dependency on the webfont source — it loads the
  published npm package via jsDelivr.

### Reproducible development environment

Python 3.15.1 (`.python-version`) and Node.js 24.22.1 LTS
(`.node-version`) are the development and CI runtimes. Python requires
3.11 or newer. Use uv 0.13.5 and `uv sync --frozen --extra dev`; `uv.lock`
locks the build and test dependencies. `make` prefers `.venv/bin/python`
when available. Activate that environment for direct Python commands.
An optional local Node runtime under `.venv-node/bin` is also preferred by
`make`; the user shell and system Node installation are unchanged.
Install site dependencies with `npm ci` under `site/` using the pinned Node
runtime. TypeScript remains on 6.0.3 because typescript-eslint 8.72.0
requires TypeScript <6.1. HarfBuzz.js 1.6.4 uses the public ESM API;
its generated composition shape data remains unchanged from 0.10.3.
CI uses the same runtime files and frozen Python/npm dependency sets.

For dependency upgrades, build both environments from the same source and
compare the complete TTF and WOFF2 trees with
`python scripts/compare_fonts.py BEFORE AFTER --output report.json`.
The comparison checks every decompressed SFNT table and ignores only
`head.created`, `head.modified`, and `head.checkSumAdjustment`.
It reports raw byte equality separately. For differing tables it compares
TTX data, unwrapping equivalent GSUB/GPOS Extension lookups; physical
offset/layout differences are recorded as `encoding_only`. It fails on
missing/added fonts or any remaining semantic difference. A difference requires investigation; it
is not automatically treated as a visual regression.

### October 2026 dependency verification

This verification was performed upstream on Gen Interface JP, before this
fork's first release; Gen Interface TC shares the same pipeline and locked
dependencies. The references below are to the upstream JP artifacts.

The reference is the published GitHub Release **v0.8.0** asset
`GenInterfaceJP-0.8.0.zip` (SHA-256
`7619cbc173941d0620d9f8c851c268c20f49237f3411369945e0aec50f222eb2`).
All 16 rebuilt TTFs match its outlines, metrics, cmap, name and layout
rules. Apart from timestamps/checksum adjustment, only `BASE` differs.
fontTools 4.64.0 added BASE instancing (#4137): variable BASE coordinates
are now resolved at the selected Noto weight and the variation store is
removed. For Regular, horizontal `icfb` changes from -137 to -166 and
`icft` from 1694 to 1722 (UPM 2048); `ideo` and `romn` stay unchanged.
This is a real metadata change, not a byte-identical rebuild. Applications
that use BASE alignment may behave differently. HarfBuzz shaping matches
in all 512 tested cases across 16 fonts, including the complete cmap,
Japanese/Latin samples, horizontal/vertical directions and ss09/halt/vhal.
The existing edge-instance verifier has stale legacy-name expectations:
it expects IDs 1/2 to contain the typographic family/weight, while both
the published and rebuilt fonts use style-linked legacy names (e.g.
`Gen Interface JP Thin` / `Regular`); IDs 16/17 carry the family/weight.
Its eight name failures predate this environment update.

## Maintaining This Document

Update this file whenever a change touches:

- the build pipeline shape (stage boundaries, file outputs, intermediate
  artefacts)
- the variable font build (masters, axis mapping, sparse-master tolerance,
  naming)
- the proportional / tracking / bbox-strip policy
- the webfont subsetting strategy or output layout
- the release packaging surface (zip names, npm package shape, manifest
  fields)
- test infrastructure (fixtures, file split)
- vendor dependencies or CI workflow steps

Keeping the doc in sync with the code is part of the change, not a
follow-up.

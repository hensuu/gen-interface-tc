# Gen Interface TC

<p>English | <strong><a href="https://github.com/hensuu/gen-interface-tc/blob/main/README.zh-Hant.md">繁體中文</a></strong></p>

Gen Interface TC is a typeface for digital interfaces that sets Latin and Traditional Chinese side by side. It combines [Inter](https://github.com/rsms/inter) for Latin with [Noto Sans TC](https://github.com/notofonts/noto-cjk) for Chinese, and tightens the CJK spacing so the two read as one face.

It is a fork of [Gen Interface JP](https://github.com/yamatoiizuka/gen-interface-jp) by Yamato Iizuka, with the Japanese source (Noto Sans JP) replaced by Noto Sans TC. The build pipeline and the design decisions behind it are upstream's.

## Download

Get `GenInterfaceTC-<version>.zip` from the [latest release](https://github.com/hensuu/gen-interface-tc/releases/latest), unzip it, and install the TTFs. The archive holds both families in every weight, plus `OFL.txt`.

## Families and weights

| Family | Intended use | CJK tracking |
|---|---|---|
| **Gen Interface TC** | Body text and UI | +30 / 1000 em (punctuation +45) |
| **Gen Interface TC Display** | Headings and display sizes | 0 |

Each family has eight weights: Thin 100, ExtraLight 200, Light 300, Regular 400, Medium 500, SemiBold 600, Bold 700, ExtraBold 800.

## OpenType features

All 43 of Inter's features are kept, and Latin text shapes the same as it does in Inter. They also apply to digits and punctuation inside Chinese text, so `tnum` lines up the numbers in `共 1,280 元`.

| Feature | Effect |
|---|---|
| `tnum` | Tabular numbers |
| `zero` | Slashed zero |
| `ss01` | Open digits |
| `ss02` | Disambiguation of `I`, `l`, `1`, `0`, `O` |
| `cv01`–`cv14` | Single-character alternates, such as `cv11` for a single-story `a` |
| `case` | Punctuation aligned to capitals |
| `frac` | Fractions |

The Chinese side adds:

| Feature | Effect |
|---|---|
| `ss09` | Half-width punctuation (半形標點) |
| `halt` / `vhal` | Punctuation squeezed to half width, horizontal and vertical. This is what CSS `text-spacing-trim` uses. |
| `vert` | Vertical forms, applied automatically in vertical text |

`ss05` and `ss06` (circled and squared characters) cover Latin capitals, digits and a few symbols. They do not enclose Chinese characters.

## Known limitations

- **Bold looks too wide in Java applications, including JetBrains IDEs.** Java pairs a bold file only with the family named `Gen Interface TC`, which is Regular. If you select `Gen Interface TC Medium` or any other weight as the UI font, bold text is synthesized by thickening the outlines, which also widens every character. Select `Gen Interface TC` to get the real Bold. Inter's static fonts behave the same way; it is more visible here because real bold Chinese characters never change width.
- **Inter's substitution features do not apply to Cyrillic or Greek text.** Kerning still works. Latin and Chinese text are unaffected.
- **Circled digits such as ① use the Noto glyphs**, so Inter's digit alternates do not change them.
- **Glyph palettes do not list alternates for Latin letters**, because `aalt` holds only Noto's entries. Turning on `ss` and `cv` features directly still works.

## Web fonts

There is no npm package or CDN for this fork yet. To use the fonts on the web, build the package and host it yourself:

```bash
make release
```

Copy `dist/release/webfonts/gen-interface-tc/` to your site and link the stylesheet you need:

```html
<link rel="stylesheet" href="/webfonts/gen-interface-tc/400.css" />
```

```css
body {
  font-family: "Gen Interface TC", sans-serif;
  font-weight: 400;
}
```

- `100.css` … `800.css`: one weight of Gen Interface TC
- `display-100.css` … `display-800.css`: one weight of Gen Interface TC Display
- `all.css`: all sixteen

Each weight is split into WOFF2 subsets by `unicode-range`, the same way Google Fonts serves Chinese, so a page downloads only the characters it uses. Use these plain `.css` files, which reference `./w/...` relatively. The files under `cdn/` point at a jsDelivr URL that does not exist until the package is published.

## Building

The toolchain is pinned: Python 3.15.1 (`.python-version`) and [uv](https://docs.astral.sh/uv/) 0.13.5.

```bash
uv sync --frozen --extra dev
```

```bash
make font
```

```bash
make release
```

`make font` writes the sixteen TTFs to `dist/ttf/`. `make release` also builds the web font subsets and the release zip. Run the tests with `uv run --frozen --extra dev pytest`.

```text
src/
  font/       # Font generation: bake, proportional metrics, merge
  webfont/    # Web font CSS and WOFF2 subsets
  release/    # Release zip and web font package
site/         # Demo site (builds locally; not deployed)
vendor/
  fonts/      # Inter and Noto Sans TC sources
  nam-files/  # googlefonts/nam-files slicing data
docs/
  ARCHITECTURE.md  # Build pipeline specification
```

The pipeline is documented in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Releasing

Change `version` in `pyproject.toml` and push to `main`. The [Release Fonts](.github/workflows/release.yml) workflow builds the fonts and publishes a GitHub Release when that version has no release yet. Pushes that leave the version alone publish nothing.

## Syncing with upstream

```bash
git remote add upstream https://github.com/yamatoiizuka/gen-interface-jp
```

```bash
git fetch --no-tags upstream main
```

```bash
git merge upstream/main
```

Fetch without tags: upstream uses the same tag names (`v0.8.1` and so on) for different commits. Conflicts are mostly naming, since upstream says JP where this fork says TC.

## License

The generated fonts are licensed under the [SIL Open Font License 1.1](https://openfontlicense.org). The source code in this repository is under the [MIT License](LICENSE). Files under `vendor/` keep the licenses they ship with.

## Credits

- [Gen Interface JP](https://github.com/yamatoiizuka/gen-interface-jp) by Yamato Iizuka, the upstream project
- [Inter](https://github.com/rsms/inter) by Rasmus Andersson
- [Noto Sans TC](https://github.com/notofonts/noto-cjk) by Adobe and Google

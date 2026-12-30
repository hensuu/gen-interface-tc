# Gen Interface TC

<p>English | <strong><a href="https://github.com/hensuu/gen-interface-tc/blob/main/README.zh-Hant.md">繁體中文</a></strong></p>

Gen Interface TC is a typeface designed for digital interfaces that aims to harmonize Latin script with Traditional Chinese. It blends Inter with Noto Sans TC.

This project is a fork of [Gen Interface JP](https://github.com/yamatoiizuka/gen-interface-jp) with the Japanese source (Noto Sans JP) replaced by Noto Sans TC.

## Overview

### 2 Families

- **Gen Interface TC**: Body & UI
- **Gen Interface TC Display**: Headings & display

### 8 Weights

- 100: Thin
- 200: ExtraLight
- 300: Light
- 400: Regular
- 500: Medium
- 600: SemiBold
- 700: Bold
- 800: ExtraBold

### Variable

Each family also comes as a single variable font with a `wght` axis (100–800), named **Gen Interface TC Variable** and **Gen Interface TC Display Variable** so it can be installed next to the static weights.

## Download

TTFs for both families and all weights, plus the two variable fonts, are available on the [Releases page](https://github.com/hensuu/gen-interface-tc/releases/latest) as `GenInterfaceTC-<version>.zip`.

## Build

Requires Python 3.15 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync --frozen --extra dev
make font     # Generate static fonts under dist/ttf/
make variable # Generate the variable fonts under dist/ttf/
make release  # Build all fonts, web font subsets and the release zip
```

Build pipeline details are in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Repository

```text
src/
  font/       # Core font generation
  webfont/    # Web font CSS + subset WOFF2
  release/    # Release packaging
site/         # Font preview site
vendor/
  fonts/      # Inter and Noto Sans TC source fonts
  nam-files/  # googlefonts/nam-files data for subsetting
docs/
  ARCHITECTURE.md  # Build pipeline spec
```

## License

Source code in this repository is under the [MIT License](LICENSE). The generated fonts are licensed under the [SIL Open Font License 1.1](https://openfontlicense.org).

Items under `vendor/` follow their bundled licenses.

## References

- [Gen Interface JP](https://github.com/yamatoiizuka/gen-interface-jp)
- [Inter](https://github.com/rsms/inter)
- [Noto Sans TC](https://github.com/notofonts/noto-cjk)

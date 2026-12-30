# Font Baking

This is the core pipeline for Gen Interface TC.

It builds the downloadable font families by merging Inter / Inter Display with
proportional Noto Sans TC, then applying the spacing and metric adjustments
defined for this project.

Source fonts are read from `vendor/fonts/`:

```text
vendor/fonts/
  Inter-4.1/
  Noto_Sans_TC/
```

Outputs:

```text
dist/ttf/
```

Use the Makefile entry point:

```bash
make font
```

Direct module execution:

```bash
PYTHONPATH=src python3 -m font.build
```

## Variable fonts

`variable.py` builds one variable TTF (`wght` 100-800) per family into
`dist/ttf/<Family> Variable/`. It builds its own interpolation masters with
the same pipeline as the static fonts, so it does not need `make font`.

```bash
make variable          # build
make verify-variable   # build, then compare every named weight with its master
```

```bash
PYTHONPATH=src python3 -m font.variable --jobs 8
PYTHONPATH=src python3 -m font.verify_variable
```

Generated outputs stay under `dist/` and are not committed.

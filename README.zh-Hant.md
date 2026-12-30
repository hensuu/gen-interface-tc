# Gen Interface TC

<p><strong><a href="https://github.com/hensuu/gen-interface-tc/blob/main/README.md">English</a></strong> | 繁體中文</p>

Gen Interface TC 是為數位介面設計的字型，追求西文與繁體中文的和諧共存。由 Inter 與 Noto Sans TC 組合而成。

本專案 fork 自 [Gen Interface JP](https://github.com/yamatoiizuka/gen-interface-jp)，並將日文來源（Noto Sans JP）替換為 Noto Sans TC。

## 概要

### 2 個字族

- **Gen Interface TC**：內文與介面
- **Gen Interface TC Display**：標題與展示

### 8 個字重

- 100: Thin
- 200: ExtraLight
- 300: Light
- 400: Regular
- 500: Medium
- 600: SemiBold
- 700: Bold
- 800: ExtraBold

### 可變字型

兩個字族各有一個可變字型（`wght` 軸，100–800），字族名稱為 **Gen Interface TC Variable** 與 **Gen Interface TC Display Variable**，可與靜態字重同時安裝。

## 下載

兩個字族、所有字重的 TTF 以及兩個可變字型發佈於 [Releases 頁面](https://github.com/hensuu/gen-interface-tc/releases/latest)，檔名為 `GenInterfaceTC-<version>.zip`。

## 建置

需要 Python 3.15 與 [uv](https://docs.astral.sh/uv/)。

```bash
uv sync --frozen --extra dev
make font     # 在 dist/ttf/ 產生靜態字型
make variable # 在 dist/ttf/ 產生可變字型
make release  # 建置所有字型、網頁字型子集與 release 壓縮檔
```

建置流程詳見 [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)。

## 儲存庫結構

```text
src/
  font/       # 核心字型產生
  webfont/    # 網頁字型 CSS 與子集 WOFF2
  release/    # Release 打包
site/         # 字型預覽網站
vendor/
  fonts/      # Inter 與 Noto Sans TC 來源字型
  nam-files/  # googlefonts/nam-files 子集化資料
docs/
  ARCHITECTURE.md  # 建置流程規格
```

## 授權

本儲存庫的原始碼採用 [MIT License](LICENSE)。產生的字型採用 [SIL Open Font License 1.1](https://openfontlicense.org)。

`vendor/` 之下的項目依其隨附的授權條款。

## 參考

- [Gen Interface JP](https://github.com/yamatoiizuka/gen-interface-jp)
- [Inter](https://github.com/rsms/inter)
- [Noto Sans TC](https://github.com/notofonts/noto-cjk)

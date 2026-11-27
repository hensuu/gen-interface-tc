# Gen Interface TC

<p><strong><a href="https://github.com/hensuu/gen-interface-tc/blob/main/README.md">English</a></strong> | 繁體中文</p>

[![](https://data.jsdelivr.com/v1/package/npm/gen-interface-tc/badge)](https://www.jsdelivr.com/package/npm/gen-interface-tc)

Gen Interface TC 是為數位介面而設計、追求西文與繁體中文和諧共存的字型。以清晰的 UI 字型 Inter 為基礎，搭配 Noto Sans TC 的漢字字形，在多語言環境中實現一致的易讀性。

本專案 fork 自 [Gen Interface JP](https://github.com/yamatoiizuka/gen-interface-jp)，並將和文（Noto Sans JP）來源替換為繁體中文（Noto Sans TC）。

## 概要

### 2 個字族

- **Gen Interface TC**：內文與 UI 用
- **Gen Interface TC Display**：標題與展示用

### 8 個字重

- 100: Thin
- 200: ExtraLight
- 300: Light
- 400: Regular
- 500: Medium
- 600: SemiBold
- 700: Bold
- 800: ExtraBold

### 下載

兩個字族、所有字重的桌面用 TTF 發布於
[Releases 頁面](https://github.com/hensuu/gen-interface-tc/releases/latest)，
檔名為 `GenInterfaceTC-<version>.zip`。

### 網頁字型

在網頁專案中，只需在 head 內載入樣式表即可使用網頁字型。
透過[與 Google Fonts 相同方式的子集化](https://developers.googleblog.com/google-fonts-launches-japanese-support/)，載入速度比單一完整字型檔更快。

#### Gen Interface TC

```html
<!-- 
 index.html 
 100.css ... 800.css
 -->
<head>
  <link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin />
  <link
    rel="stylesheet"
    href="https://cdn.jsdelivr.net/npm/gen-interface-tc@latest/cdn/400.css"
  />
</head>
```

```css
/* style.css */
body {
  font-family: "Gen Interface TC", sans-serif;
  font-weight: 400; /* 100–800 */
}
```

#### Gen Interface TC Display

```html
<!-- 
 index.html 
 display-100.css ... display-800.css
 -->
<head>
  <link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin />
  <link
    rel="stylesheet"
    href="https://cdn.jsdelivr.net/npm/gen-interface-tc@latest/cdn/display-800.css"
  />
</head>
```

```css
/* style.css */
h1,
h2 {
  font-family: "Gen Interface TC Display", sans-serif;
  font-weight: 800; /* 100–800 */
}
```

### CSS 一覽

- `all.css`：全部 16 個字重
- `400.css`：Gen Interface TC Regular (400)
- `display-400.css`：Gen Interface TC Display Regular (400)

直接從 jsDelivr 連結時請使用 `cdn/*.css`。透過 npm 安裝或自行架設時請使用一般的 `.css`，它們保留相對路徑的 `./w/...` WOFF2 參照。

## 儲存庫結構

```text
src/
  font/       # 核心字型產生
  webfont/    # 網頁字型 CSS 與子集 WOFF2
  release/    # GitHub Release / npm 打包
site/         # 官網與字型預覽網站
vendor/
  fonts/      # Inter 與 Noto Sans TC 來源字型
  nam-files/  # googlefonts/nam-files 子集化資料
docs/
  ARCHITECTURE.md  # 完整建構管線規格
```

本儲存庫的主要產物是由 `src/font/` 產生的字型家族。`src/webfont/` 與 `src/release/` 是下游打包階段。建構輸出位於 `dist/` 之下，不納入版本控制。

建構管線與內部規格詳見 [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)。

## 快速開始

```bash
make font     # 在 dist/ttf/ 產生字型
make site     # 建置網站（site/dist/）
make serve    # 網站本機開發伺服器
```

網頁字型子集化、發行打包、測試、npm 發布與完整指令清單，請見 [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) 的「Commands」章節。

## 授權

本儲存庫的原始碼採用 [MIT License](LICENSE)；產生的字型採用 [SIL Open Font License 1.1](https://scripts.sil.org/OFL)。

`vendor/` 之下的項目依其隨附授權條款。

## 參考

- [Noto Sans TC](https://github.com/notofonts/noto-cjk)
- [Inter](https://github.com/rsms/inter)
- [Gen Interface JP](https://github.com/yamatoiizuka/gen-interface-jp)（上游專案）

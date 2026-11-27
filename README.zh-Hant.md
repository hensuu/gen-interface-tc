# Gen Interface TC

<p><strong><a href="https://github.com/hensuu/gen-interface-tc/blob/main/README.md">English</a></strong> | 繁體中文</p>

Gen Interface TC 是為數位介面設計的字型，讓西文與繁體中文可以並排使用。西文採用 [Inter](https://github.com/rsms/inter)，中文採用 [Noto Sans TC](https://github.com/notofonts/noto-cjk)，並收緊中文的字距，讓兩者讀起來像同一套字。

本專案 fork 自 Yamato Iizuka 的 [Gen Interface JP](https://github.com/yamatoiizuka/gen-interface-jp)，把日文來源（Noto Sans JP）換成 Noto Sans TC。建置流程與背後的設計決策都來自上游。

## 下載

到[最新的 release](https://github.com/hensuu/gen-interface-tc/releases/latest) 下載 `GenInterfaceTC-<version>.zip`，解壓縮後安裝裡面的 TTF。壓縮檔包含兩個字族的所有字重，以及 `OFL.txt`。

## 字族與字重

| 字族 | 適用場合 | 中文字距 |
|---|---|---|
| **Gen Interface TC** | 內文與介面 | +30／1000 em（標點 +45） |
| **Gen Interface TC Display** | 標題與大字 | 0 |

每個字族有八個字重：Thin 100、ExtraLight 200、Light 300、Regular 400、Medium 500、SemiBold 600、Bold 700、ExtraBold 800。

## OpenType 特性

Inter 的 43 個特性全部保留，西文的排版結果與 Inter 相同。這些特性也會作用在中文段落裡的數字與標點上，所以 `tnum` 可以讓 `共 1,280 元` 裡的數字對齊。

| 特性 | 效果 |
|---|---|
| `tnum` | 等寬數字 |
| `zero` | 斜線零 |
| `ss01` | 開口數字 |
| `ss02` | 區分 `I`、`l`、`1`、`0`、`O` |
| `cv01`–`cv14` | 單一字元的替代字形，例如 `cv11` 是單層的 `a` |
| `case` | 配合大寫字母高度的標點 |
| `frac` | 分數 |

中文部分另外提供：

| 特性 | 效果 |
|---|---|
| `ss09` | 半形標點 |
| `halt`／`vhal` | 把標點擠壓成半形，分別用於橫排與直排。CSS 的 `text-spacing-trim` 用的就是它。 |
| `vert` | 直排字形，直排時自動套用 |

`ss05` 與 `ss06`（圓圈與方框字元）只涵蓋大寫拉丁字母、數字與少數符號，不會把中文字圈起來。

## 已知限制

- **在 Java 應用程式（包含 JetBrains IDE）裡，粗體會偏寬。** Java 只會替名為 `Gen Interface TC` 的字族（也就是 Regular）配對粗體檔。如果把介面字型選成 `Gen Interface TC Medium` 或其他字重，粗體是把筆畫加粗合成出來的，每個字也會跟著變寬。選 `Gen Interface TC` 才會用到真正的 Bold。Inter 的靜態字型也有同樣的行為，只是中文的真粗體寬度完全不變，所以在這裡特別明顯。
- **Inter 的替換類特性不會作用在西里爾與希臘字母上。** 字偶間距仍然正常。拉丁文字與中文不受影響。
- **①這類圈號數字使用 Noto 的字形**，Inter 的數字替代字形不會改變它們。
- **字形面板不會列出拉丁字母的替代字形**，因為 `aalt` 只包含 Noto 的內容。直接開啟 `ss`、`cv` 特性則不受影響。

## 網頁字型

這個 fork 目前沒有 npm 套件，也沒有 CDN。要在網頁上使用，需要自行建置並架設：

```bash
make release
```

把 `dist/release/webfonts/gen-interface-tc/` 複製到你的網站，再連結需要的樣式表：

```html
<link rel="stylesheet" href="/webfonts/gen-interface-tc/400.css" />
```

```css
body {
  font-family: "Gen Interface TC", sans-serif;
  font-weight: 400;
}
```

- `100.css` … `800.css`：Gen Interface TC 的單一字重
- `display-100.css` … `display-800.css`：Gen Interface TC Display 的單一字重
- `all.css`：全部十六個

每個字重都依 `unicode-range` 切成多個 WOFF2 子集，做法與 Google Fonts 提供中文字型的方式相同，頁面只會下載實際用到的字。請使用這些以相對路徑 `./w/...` 參照的 `.css`；`cdn/` 底下的檔案指向 jsDelivr，在套件發佈之前那個網址並不存在。

## 建置

工具鏈版本是固定的：Python 3.15.1（`.python-version`）與 [uv](https://docs.astral.sh/uv/) 0.13.5。

```bash
uv sync --frozen --extra dev
```

```bash
make font
```

```bash
make release
```

`make font` 會把十六個 TTF 輸出到 `dist/ttf/`。`make release` 還會建置網頁字型子集與 release 用的壓縮檔。測試用 `uv run --frozen --extra dev pytest` 執行。

```text
src/
  font/       # 字型產生：烘焙、比例寬度、合併
  webfont/    # 網頁字型 CSS 與 WOFF2 子集
  release/    # Release 壓縮檔與網頁字型套件
site/         # 展示網站（可在本機建置，未部署）
vendor/
  fonts/      # Inter 與 Noto Sans TC 來源字型
  nam-files/  # googlefonts/nam-files 的切分資料
docs/
  ARCHITECTURE.md  # 建置流程規格
```

建置流程的細節見 [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)。

## 發佈新版

修改 `pyproject.toml` 的 `version`，然後推到 `main`。當該版本還沒有對應的 release 時，[Release Fonts](.github/workflows/release.yml) workflow 會建置字型並發佈 GitHub Release。沒有更動版本的 push 不會發佈任何東西。

## 與上游同步

```bash
git remote add upstream https://github.com/yamatoiizuka/gen-interface-jp
```

```bash
git fetch --no-tags upstream main
```

```bash
git merge upstream/main
```

抓取時不要帶 tag：上游用相同的 tag 名稱（例如 `v0.8.1`）指向不同的 commit。衝突大多出在命名上，上游寫 JP 的地方這裡是 TC。

## 授權

產生的字型採用 [SIL Open Font License 1.1](https://openfontlicense.org)。本儲存庫的原始碼採用 [MIT License](LICENSE)。`vendor/` 底下的檔案沿用各自隨附的授權。

## 致謝

- [Gen Interface JP](https://github.com/yamatoiizuka/gen-interface-jp)，Yamato Iizuka 的上游專案
- [Inter](https://github.com/rsms/inter)，作者 Rasmus Andersson
- [Noto Sans TC](https://github.com/notofonts/noto-cjk)，由 Adobe 與 Google 開發

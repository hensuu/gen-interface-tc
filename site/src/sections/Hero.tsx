import { DOWNLOAD_LABEL, DOWNLOAD_URL } from "../config";

export const HERO_TITLE = "Gen Interface TC";
export const HERO_COPY_ZH =
  "Gen Interface TC 是為數位介面而設計、追求西文與繁體中文和諧共存的字型。以清晰的 UI 字型 Inter 為基礎，搭配 Noto Sans TC 的漢字字形，在多語言環境中實現一致的易讀性。";
export const HERO_COPY_EN =
  "Gen Interface TC is a typeface designed for digital interfaces that aims to harmonize Latin script with Traditional Chinese. Blending Inter with Noto Sans TC, it ensures consistent readability across multiple languages.";

export function Hero() {
  return (
    <section className="hero">
      <h1 className="hero__title">{HERO_TITLE}</h1>

      {/* `hero__row` + `hero__descs` are no-op containers at desktop (children are
          absolutely positioned), but at <=1100px they switch to flex layout so
          download sits next to a stacked description column. */}
      <div className="hero__row">
        <a className="hero__download" href={DOWNLOAD_URL}>
          <Download />
        </a>

        <div className="hero__descs">
          <p className="hero__desc hero__desc--zh">{HERO_COPY_ZH}</p>
          <p className="hero__desc hero__desc--en">{HERO_COPY_EN}</p>
        </div>
      </div>
    </section>
  );
}

export function Download() {
  return (
    <>
      <span className="download-icon-block">
        <DownloadIcon />
        <span className="download-icon-rule" aria-hidden="true" />
      </span>
      <span className="download-text-block">
        <span className="download-text">{DOWNLOAD_LABEL}</span>
        <span className="download-text-rule" aria-hidden="true" />
      </span>
    </>
  );
}

function DownloadIcon() {
  return (
    <svg
      className="download-icon"
      viewBox="0 0 24 27"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeMiterlimit="10"
      aria-hidden="true"
    >
      <path d="M11.707 0L11.707 25" />
      <path d="M0.707 14L11.707 25L22.707 14" />
    </svg>
  );
}

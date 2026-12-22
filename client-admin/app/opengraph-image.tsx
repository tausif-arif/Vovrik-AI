import { ImageResponse } from "next/og";

export const alt = "Vovrik AI — Autonomous AI Agent Platform";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

const TAGS = [
  "Website & Sitemap Crawl",
  "Dynamic Offerings Catalog",
  "1-Line Embed Widget",
  "WhatsApp & Lead Capture",
];

export default function OpenGraphImage() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          backgroundColor: "#f4f5f8",
          padding: "56px 64px",
          fontFamily: "system-ui, -apple-system, sans-serif",
        }}
      >
        <div
          style={{
            width: "100%",
            height: "100%",
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            backgroundColor: "#ffffff",
            border: "1px solid #e2e4e9",
            borderRadius: "24px",
            padding: "56px 64px",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: "18px" }}>
            <svg width="56" height="56" viewBox="0 0 128 128" fill="none">
              <path d="M14 22H49L64 52L58 64L42 34H33L60.5 89H67.5L74 102H54L14 22Z" fill="#171717" />
              <path d="M79 22H114L74 102L67.5 89L95 34H86L64.5 77L58 64L79 22Z" fill="#f97316" />
            </svg>
            <div style={{ display: "flex", fontSize: "38px", fontWeight: 800, letterSpacing: "-0.03em" }}>
              <span style={{ color: "#f97316" }}>V</span>
              <span style={{ color: "#171717" }}>ovrik AI</span>
            </div>
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: "18px" }}>
            <div style={{ fontSize: "54px", fontWeight: 700, lineHeight: 1.12, letterSpacing: "-0.03em", color: "#171717" }}>
              Turn website &amp; WhatsApp conversations into customers.
            </div>
            <div style={{ fontSize: "24px", lineHeight: 1.45, color: "#4d4d4d" }}>
              Autonomous multi-tenant AI agent grounded in your docs, brand theme, and live product catalog.
            </div>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: "12px", flexWrap: "wrap" }}>
            {TAGS.map((tag) => (
              <div
                key={tag}
                style={{
                  fontSize: "17px",
                  fontWeight: 600,
                  color: "#171717",
                  backgroundColor: "#f4f5f8",
                  border: "1px solid #e2e4e9",
                  borderRadius: "999px",
                  padding: "10px 20px",
                }}
              >
                {tag}
              </div>
            ))}
          </div>
        </div>
      </div>
    ),
    { ...size }
  );
}

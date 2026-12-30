import React from "react";
import { useCurrentFrame, interpolate } from "remotion";

export const BenchComp = () => {
  const frame = useCurrentFrame(); // 0..299 at 30fps
  const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" };

  const headerOpacity = interpolate(frame, [0, 30], [0, 1], clamp);
  const headerY = interpolate(frame, [0, 30], [40, 0], clamp);

  const w1 = interpolate(frame, [30, 150], [0, 92], clamp);
  const w2 = interpolate(frame, [45, 165], [0, 78], clamp);
  const w3 = interpolate(frame, [60, 180], [0, 74], clamp);
  const w4 = interpolate(frame, [75, 195], [0, 52], clamp);

  const angle = interpolate(frame, [0, 300], [0, 360], clamp);
  const prog = interpolate(frame, [0, 300], [0, 100], clamp);

  const bars = [
    { name: "Blood", pct: "92%", w: w1, color: "#ef4444" },
    { name: "Rust", pct: "78%", w: w2, color: "#f97316" },
    { name: "C", pct: "74%", w: w3, color: "#3b82f6" },
    { name: "Go", pct: "52%", w: w4, color: "#10b981" },
  ];

  return (
    <div
      style={{
        position: "relative",
        width: 1920,
        height: 1080,
        overflow: "hidden",
        background: "linear-gradient(135deg, #0b1120 0%, #111827 55%, #1e1b4b 100%)",
        fontFamily: '"DejaVu Sans", sans-serif',
        color: "#f8fafc",
        boxSizing: "border-box",
      }}
    >
      <div
        style={{
          position: "absolute",
          left: 110,
          top: 95,
          opacity: headerOpacity,
          transform: "translateY(" + headerY + "px)",
        }}
      >
        <div
          style={{
            display: "inline-block",
            padding: "8px 18px",
            borderRadius: 999,
            background: "rgba(239, 68, 68, 0.18)",
            border: "2px solid #ef4444",
            color: "#fca5a5",
            fontSize: 20,
            fontWeight: 700,
            letterSpacing: 2,
          }}
        >
          BLOOD-TESTS · BENCHMARK 07
        </div>
        <h1
          style={{
            margin: "24px 0 0 0",
            fontSize: 64,
            fontWeight: 700,
            color: "#ffffff",
            letterSpacing: -1,
          }}
        >
          HTML &amp; CSS Motion to 1080p30 MP4
        </h1>
        <div style={{ marginTop: 14, fontSize: 28, color: "#94a3b8" }}>
          10 seconds · 300 frames · 1920×1080 · Identical CSS, SVG &amp; Layout
        </div>
      </div>

      <div
        style={{
          position: "absolute",
          left: 110,
          top: 360,
          width: 1040,
          padding: "40px 44px",
          borderRadius: 24,
          background: "rgba(15, 23, 42, 0.85)",
          border: "2px solid #334155",
          boxSizing: "border-box",
        }}
      >
        <div style={{ fontSize: 24, fontWeight: 700, color: "#cbd5e1", marginBottom: 32 }}>
          THROUGHPUT INDEX (SYNTHETIC ANIMATION)
        </div>
        {bars.map((b, i) => (
          <div key={b.name} style={{ marginBottom: i === bars.length - 1 ? 0 : 28 }}>
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                fontSize: 24,
                fontWeight: 700,
                marginBottom: 10,
                color: "#e2e8f0",
              }}
            >
              <span>{b.name}</span>
              <span>{b.pct}</span>
            </div>
            <div style={{ width: "100%", height: 36, borderRadius: 10, background: "#1e293b", overflow: "hidden" }}>
              <div style={{ width: b.w + "%", height: "100%", borderRadius: 10, background: b.color }} />
            </div>
          </div>
        ))}
      </div>

      <div
        style={{
          position: "absolute",
          right: 110,
          top: 360,
          width: 560,
          height: 520,
          borderRadius: 24,
          background: "rgba(15, 23, 42, 0.85)",
          border: "2px solid #334155",
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          boxSizing: "border-box",
        }}
      >
        <div style={{ width: 340, height: 340, transform: "rotate(" + angle + "deg)" }}>
          <svg width="340" height="340" viewBox="0 0 340 340" xmlns="http://www.w3.org/2000/svg">
            <circle cx="170" cy="170" r="150" fill="none" stroke="#334155" strokeWidth="6" />
            <circle cx="170" cy="170" r="120" fill="none" stroke="#ef4444" strokeWidth="8" strokeDasharray="28 16" />
            <polygon
              points="170,35 287,102 287,238 170,305 53,238 53,102"
              fill="rgba(239,68,68,0.16)"
              stroke="#f87171"
              strokeWidth="6"
            />
            <circle cx="170" cy="170" r="42" fill="#ef4444" />
            <circle cx="170" cy="170" r="18" fill="#0b1120" />
          </svg>
        </div>
        <div style={{ marginTop: 24, fontSize: 22, color: "#94a3b8", letterSpacing: 1 }}>
          VECTOR SVG · 360° ROTATION
        </div>
      </div>

      <div
        style={{
          position: "absolute",
          left: 110,
          right: 110,
          bottom: 64,
          height: 14,
          borderRadius: 999,
          background: "#1e293b",
          overflow: "hidden",
        }}
      >
        <div
          style={{
            width: prog + "%",
            height: "100%",
            background: "linear-gradient(90deg, #ef4444, #f59e0b)",
          }}
        />
      </div>
    </div>
  );
};

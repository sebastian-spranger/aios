"use client";

import { useEffect, useRef } from "react";

interface HealthRingProps {
  score: number;  // 0-100
  size?: number;
}

const scoreColor = (s: number) =>
  s >= 90 ? "#22d3a5" : s >= 70 ? "#fbbf24" : "#f87171";

export default function HealthRing({ score, size = 100 }: HealthRingProps) {
  const r = 40;
  const circ = 2 * Math.PI * r;
  const offset = circ - (score / 100) * circ;
  const color = scoreColor(score);

  return (
    <div style={{ display: "flex", alignItems: "center", gap: 20 }}>
      <svg width={size} height={size} viewBox="0 0 100 100">
        <circle className="ring-bg" cx="50" cy="50" r={r} />
        <circle
          className="ring-fill"
          cx="50" cy="50" r={r}
          strokeDasharray={circ}
          strokeDashoffset={offset}
          stroke={color}
          style={{ transform: "rotate(-90deg)", transformOrigin: "50% 50%" }}
        />
        <text
          x="50" y="54"
          textAnchor="middle"
          fill={color}
          fontSize="22"
          fontWeight="800"
          fontFamily="Inter, sans-serif"
        >
          {score}
        </text>
      </svg>
      <div>
        <div className="ring-label" style={{ color }}>{score}/100</div>
        <div className="ring-sub">Global Health Score</div>
      </div>
    </div>
  );
}

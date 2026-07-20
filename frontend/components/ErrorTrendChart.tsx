"use client";

import { useState } from "react";
import type { DailyMetrics } from "@/types/profile";

interface ErrorTrendChartProps {
  trend: DailyMetrics[];
}

export default function ErrorTrendChart({ trend }: ErrorTrendChartProps) {
  const [hoveredIndex, setHoveredIndex] = useState<number | null>(null);

  if (!trend || trend.length === 0) {
    return (
      <div className="premium-panel rounded-2xl p-6 text-center text-sm text-[var(--on-surface-variant)]">
        Analyze more games to view your progress trend over time.
      </div>
    );
  }

  // Chart configuration
  const width = 600;
  const height = 240;
  const paddingLeft = 40;
  const paddingRight = 20;
  const paddingTop = 20;
  const paddingBottom = 40;

  const chartWidth = width - paddingLeft - paddingRight;
  const chartHeight = height - paddingTop - paddingBottom;

  // Find max value for Y scaling (ensure at least 1.0 to avoid division by zero/weird scales)
  const maxVal = Math.max(
    1,
    ...trend.flatMap((d) => [d.avg_inaccuracy, d.avg_mistake, d.avg_blunder])
  );
  // Round to nearest integer above maxVal
  const yMax = Math.ceil(maxVal * 1.2);

  // X coordinate calculation
  const getX = (index: number) => {
    if (trend.length <= 1) return paddingLeft + chartWidth / 2;
    return paddingLeft + (index / (trend.length - 1)) * chartWidth;
  };

  // Y coordinate calculation
  const getY = (val: number) => {
    return height - paddingBottom - (val / yMax) * chartHeight;
  };

  // Generate SVG path for a given metric key
  const getPathData = (key: "avg_inaccuracy" | "avg_mistake" | "avg_blunder") => {
    if (trend.length === 0) return "";
    return trend
      .map((d, index) => {
        const x = getX(index);
        const y = getY(d[key]);
        return `${index === 0 ? "M" : "L"} ${x} ${y}`;
      })
      .join(" ");
  };

  // Format date helper: "2026-06-28" -> "Jun 28"
  const formatDate = (dateStr: string) => {
    try {
      const date = new Date(dateStr + "T00:00:00");
      return date.toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
    } catch {
      return dateStr;
    }
  };

  return (
    <div className="premium-panel rounded-2xl p-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h3 className="text-lg font-bold text-[var(--on-surface)]">Error Trends Over Time</h3>
          <p className="text-xs text-[var(--on-surface-variant)]">
            Average mistakes per game, grouped by upload day
          </p>
        </div>
        {/* Legend */}
        <div className="flex items-center gap-4 text-xs font-medium">
          <div className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-yellow-400" />
            <span className="text-[var(--on-surface-variant)]">Inaccuracies</span>
          </div>
          <div className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-orange-400" />
            <span className="text-[var(--on-surface-variant)]">Mistakes</span>
          </div>
          <div className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-rose-500" />
            <span className="text-[var(--on-surface-variant)]">Blunders</span>
          </div>
        </div>
      </div>

      <div className="relative mt-6">
        <svg viewBox={`0 0 ${width} ${height}`} className="w-full overflow-visible">
          {/* Grid lines (horizontal) */}
          {[0, 0.25, 0.5, 0.75, 1].map((ratio) => {
            const val = yMax * ratio;
            const y = getY(val);
            return (
              <g key={ratio} className="opacity-20">
                <line
                  x1={paddingLeft}
                  y1={y}
                  x2={width - paddingRight}
                  y2={y}
                  stroke="var(--outline-variant)"
                  strokeWidth="1"
                  strokeDasharray="4 4"
                />
                <text
                  x={paddingLeft - 10}
                  y={y + 4}
                  textAnchor="end"
                  fill="var(--on-surface-variant)"
                  className="text-[10px] font-medium"
                >
                  {val.toFixed(1)}
                </text>
              </g>
            );
          })}

          {/* X Axis Labels */}
          {trend.map((d, index) => {
            // Show all labels if few, or filter to avoid overlap
            const total = trend.length;
            const shouldShow =
              total <= 6 ||
              index === 0 ||
              index === total - 1 ||
              (total > 6 && total <= 12 && index % 2 === 0) ||
              (total > 12 && index % Math.ceil(total / 5) === 0);

            if (!shouldShow) return null;

            return (
              <text
                key={index}
                x={getX(index)}
                y={height - paddingBottom + 20}
                textAnchor="middle"
                fill="var(--on-surface-variant)"
                className="text-[10px] font-medium"
              >
                {formatDate(d.date)}
              </text>
            );
          })}

          {/* Error Lines */}
          <path
            d={getPathData("avg_inaccuracy")}
            fill="none"
            stroke="#eab308"
            strokeWidth="3"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="transition-all duration-300"
          />
          <path
            d={getPathData("avg_mistake")}
            fill="none"
            stroke="#fb923c"
            strokeWidth="3"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="transition-all duration-300"
          />
          <path
            d={getPathData("avg_blunder")}
            fill="none"
            stroke="#f43f5e"
            strokeWidth="3"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="transition-all duration-300"
          />

          {/* Interactive Hover Guides & Circles */}
          {trend.map((d, index) => {
            const x = getX(index);
            const isHovered = hoveredIndex === index;

            return (
              <g key={index}>
                {/* Vertical hover line */}
                {isHovered && (
                  <line
                    x1={x}
                    y1={paddingTop}
                    x2={x}
                    y2={height - paddingBottom}
                    stroke="var(--outline)"
                    strokeWidth="1.5"
                    strokeDasharray="2 2"
                  />
                )}

                {/* Hotspot transparent overlay for easy hovering */}
                <rect
                  x={x - (chartWidth / Math.max(1, trend.length - 1)) / 2}
                  y={paddingTop}
                  width={chartWidth / Math.max(1, trend.length - 1)}
                  height={chartHeight}
                  fill="transparent"
                  className="cursor-pointer"
                  onMouseEnter={() => setHoveredIndex(index)}
                  onMouseLeave={() => setHoveredIndex(null)}
                />

                {/* Point markers */}
                <circle
                  cx={x}
                  cy={getY(d.avg_inaccuracy)}
                  r={isHovered ? 5.5 : 3.5}
                  fill="#eab308"
                  className="pointer-events-none transition-all duration-150"
                />
                <circle
                  cx={x}
                  cy={getY(d.avg_mistake)}
                  r={isHovered ? 5.5 : 3.5}
                  fill="#fb923c"
                  className="pointer-events-none transition-all duration-150"
                />
                <circle
                  cx={x}
                  cy={getY(d.avg_blunder)}
                  r={isHovered ? 5.5 : 3.5}
                  fill="#f43f5e"
                  className="pointer-events-none transition-all duration-150"
                />
              </g>
            );
          })}
        </svg>

        {/* Floating Tooltip */}
        {hoveredIndex !== null && trend[hoveredIndex] && (
          <div
            className="absolute z-10 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-3 text-xs shadow-xl shadow-emerald-950/15 transition-all duration-100"
            style={{
              left: `${Math.max(
                10,
                Math.min(
                  width - 160,
                  (getX(hoveredIndex) / width) * 100 * 0.95 + 2
                )
              )}%`,
              top: "-10px",
            }}
          >
            <p className="font-semibold text-[var(--on-surface)]">
              {formatDate(trend[hoveredIndex].date)}
            </p>
            <p className="mt-1 text-[var(--on-surface-variant)]">
              Games analyzed:{" "}
              <span className="font-medium text-[var(--on-surface)]">
                {trend[hoveredIndex].total_games}
              </span>
            </p>
            <div className="mt-2 space-y-1">
              <div className="flex items-center justify-between gap-4">
                <span className="text-yellow-400">Inaccuracies:</span>
                <span className="text-right font-semibold text-[var(--on-surface)]">
                  {trend[hoveredIndex].avg_inaccuracy.toFixed(1)}
                </span>
              </div>
              <div className="flex items-center justify-between gap-4">
                <span className="text-orange-400">Mistakes:</span>
                <span className="text-right font-semibold text-[var(--on-surface)]">
                  {trend[hoveredIndex].avg_mistake.toFixed(1)}
                </span>
              </div>
              <div className="flex items-center justify-between gap-4">
                <span className="text-rose-500">Blunders:</span>
                <span className="text-right font-semibold text-[var(--on-surface)]">
                  {trend[hoveredIndex].avg_blunder.toFixed(1)}
                </span>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

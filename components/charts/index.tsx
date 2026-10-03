"use client";

/**
 * Chart wrappers over Recharts. Thin, theme-aware components that pull colors
 * from the CSS chart tokens (`--chart-1..8`, `--chart-grid`, `--chart-axis`) so
 * they recolor automatically in dark mode, and accept a `valueFormat` so callers
 * inject number/currency formatting. JagaRupa data-viz styling: palette starting
 * with clay then teal, light horizontal gridlines, 12px axis text, no axis
 * lines, solid 15% area fills (no gradients), 6px top-rounded bars, a flat
 * overlay tooltip (popover surface, 1px strong line, 12px radius) and a
 * rounded-swatch legend. Animation is disabled under
 * `prefers-reduced-motion`. Each chart renders an `sr-only` data-table fallback
 * for screen readers (WCAG non-text content).
 */
import { type ReactElement, type ReactNode, useEffect, useState } from "react";

import {
  Area,
  Bar,
  CartesianGrid,
  Cell,
  Line,
  Pie,
  PieChart,
  AreaChart as RAreaChart,
  BarChart as RBarChart,
  ReferenceLine,
  ResponsiveContainer,
  LineChart as RLineChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { cn } from "@/lib/utils";

export const CHART_COLORS = [
  "hsl(var(--chart-1))",
  "hsl(var(--chart-2))",
  "hsl(var(--chart-3))",
  "hsl(var(--chart-4))",
  "hsl(var(--chart-5))",
  "hsl(var(--chart-6))",
  "hsl(var(--chart-7))",
  "hsl(var(--chart-8))",
];

/** Solid area fill opacity (flat data-viz: no gradients). */
export const CHART_AREA_OPACITY = 0.15;

/** Bar corner radius in px (top corners, or the outer end when horizontal). */
export const CHART_BAR_RADIUS = 6;

export const CHART_GRID = "hsl(var(--chart-grid))";
export const CHART_AXIS = "hsl(var(--chart-axis))";

type Formatter = (n: number) => string;
const identity: Formatter = (n) => String(n);

const axisProps = {
  stroke: CHART_AXIS,
  tick: { fill: CHART_AXIS, fontSize: 12 },
  fontSize: 12,
  tickLine: false,
  axisLine: false,
  tickMargin: 8,
} as const;

const ANIMATION_MS = 300;

export type ChartPoint = Record<string, number | string>;
/** `color` optionally overrides the palette slot for this series. */
export type Series = { key: string; name: string; color?: string };

function colorAt(i: number, series?: Series, palette = CHART_COLORS) {
  return series?.color ?? palette[i % palette.length];
}

/** Tracks `prefers-reduced-motion: reduce` so Recharts animation can be disabled. */
export function usePrefersReducedMotion() {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    if (typeof window === "undefined" || !window.matchMedia) return;
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const update = () => setReduced(mq.matches);
    update();
    mq.addEventListener("change", update);
    return () => mq.removeEventListener("change", update);
  }, []);
  return reduced;
}

/* ----------------------------- Tooltip ----------------------------- */

type TooltipEntry = {
  name?: string | number;
  value?: number | string | (number | string)[];
  color?: string;
  payload?: { fill?: string } & Record<string, unknown>;
};

export function ChartTooltipContent({
  active,
  payload,
  label,
  valueFormat = identity,
  hideLabel = false,
}: {
  active?: boolean;
  payload?: readonly TooltipEntry[];
  label?: ReactNode;
  valueFormat?: Formatter;
  hideLabel?: boolean;
}) {
  if (!active || !payload?.length) return null;
  return (
    <div className="min-w-36 rounded-md border border-border-strong bg-popover px-3 py-2.5 text-caption text-popover-foreground">
      {!hideLabel && label !== undefined && label !== "" ? (
        <p className="mb-1.5 max-w-56 truncate font-semibold text-neutral-fg1">
          {label}
        </p>
      ) : null}
      <ul className="space-y-1">
        {payload.map((entry, i) => (
          <li
            key={`${entry.name}-${i}`}
            className="flex items-center justify-between gap-4"
          >
            <span className="flex min-w-0 items-center gap-1.5 text-neutral-fg2">
              <span
                aria-hidden
                className="size-2.5 shrink-0 rounded-[3px]"
                style={{
                  backgroundColor: entry.payload?.fill ?? entry.color,
                }}
              />
              <span className="max-w-40 truncate">{entry.name}</span>
            </span>
            <span className="metric font-semibold text-neutral-fg1">
              {valueFormat(Number(entry.value ?? 0))}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function tooltipFor(valueFormat: Formatter, hideLabel = false) {
  return (
    <Tooltip
      content={(props) => (
        <ChartTooltipContent
          active={props.active}
          payload={props.payload as readonly TooltipEntry[] | undefined}
          label={props.label as ReactNode}
          valueFormat={valueFormat}
          hideLabel={hideLabel}
        />
      )}
      cursor={{ stroke: CHART_GRID, strokeWidth: 1 }}
      wrapperStyle={{ outline: "none" }}
    />
  );
}

/* ----------------------------- Helpers ----------------------------- */

function SrTable({
  caption,
  labels,
  series,
  format = identity,
}: {
  caption: string;
  labels: string[];
  series: { name: string; values: number[] }[];
  format?: Formatter;
}) {
  return (
    <table className="sr-only">
      <caption>{caption}</caption>
      <thead>
        <tr>
          <th>Category</th>
          {series.map((s) => (
            <th key={s.name}>{s.name}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {labels.map((label, i) => (
          <tr key={label + i}>
            <th>{label}</th>
            {series.map((s) => {
              const value = s.values[i];
              return (
                <td key={s.name}>
                  {value === undefined || Number.isNaN(value)
                    ? "-"
                    : format(value)}
                </td>
              );
            })}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Frame({
  height = 260,
  children,
  sr,
  caption,
  className,
  overlay,
}: {
  height?: number;
  children: ReactNode;
  sr: ReactNode;
  caption?: string;
  className?: string;
  overlay?: ReactNode;
}) {
  return (
    <div
      role="img"
      aria-label={caption}
      className={cn(
        "relative w-full min-w-0 text-xs [&_.recharts-surface]:outline-none [&_.recharts-wrapper]:outline-none",
        className,
      )}
    >
      <ResponsiveContainer width="100%" height={height}>
        {children as ReactElement}
      </ResponsiveContainer>
      {overlay}
      {sr}
    </div>
  );
}

/** Missing points stay missing (NaN renders as "-") instead of reading as zero. */
function srSeries(data: ChartPoint[], series: Series[]) {
  return series.map((s) => ({
    name: s.name,
    values: data.map((d) =>
      d[s.key] === undefined ? Number.NaN : Number(d[s.key]),
    ),
  }));
}

function Legend({ series }: { series: Series[] }) {
  if (series.length < 2) return null;
  return (
    <ul
      aria-hidden
      className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-caption text-neutral-fg2"
    >
      {series.map((s, i) => (
        <li key={s.key} className="flex items-center gap-1.5">
          <span
            className="size-2.5 shrink-0 rounded-[3px]"
            style={{ backgroundColor: colorAt(i, s) }}
          />
          {s.name}
        </li>
      ))}
    </ul>
  );
}

type CartesianCommon = {
  data: ChartPoint[];
  xKey: string;
  series: Series[];
  valueFormat?: Formatter;
  height?: number;
  caption?: string;
  className?: string;
  /** Show value-axis gridlines. Defaults to true. */
  showGrid?: boolean;
  /** Render a small series legend under multi-series charts. Defaults to true. */
  showLegend?: boolean;
  /** Hide the value axis (tick labels) for compact layouts. */
  hideValueAxis?: boolean;
};

/* ------------------------------ Area ------------------------------ */

export function ChartArea({
  data,
  xKey,
  series,
  valueFormat = identity,
  height,
  caption = "Area chart",
  className,
  showGrid = true,
  showLegend = true,
  hideValueAxis = false,
  stacked = false,
  curve = "monotone",
}: CartesianCommon & {
  stacked?: boolean;
  curve?: "monotone" | "linear" | "step";
}) {
  const reduced = usePrefersReducedMotion();
  return (
    <>
      <Frame
        height={height}
        caption={caption}
        className={className}
        sr={
          <SrTable
            caption={caption}
            labels={data.map((d) => String(d[xKey]))}
            series={srSeries(data, series)}
            format={valueFormat}
          />
        }
      >
        <RAreaChart
          data={data}
          margin={{ top: 8, right: 8, bottom: 0, left: 0 }}
        >
          {showGrid ? (
            <CartesianGrid vertical={false} stroke={CHART_GRID} />
          ) : null}
          <XAxis dataKey={xKey} {...axisProps} minTickGap={16} />
          <YAxis
            {...axisProps}
            hide={hideValueAxis}
            width={56}
            tickFormatter={(v) => valueFormat(Number(v))}
          />
          {tooltipFor(valueFormat)}
          {series.map((s, i) => (
            <Area
              key={s.key}
              type={curve}
              dataKey={s.key}
              name={s.name}
              stackId={stacked ? "stack" : undefined}
              stroke={colorAt(i, s)}
              strokeWidth={2}
              fill={colorAt(i, s)}
              fillOpacity={CHART_AREA_OPACITY}
              activeDot={{ r: 4, strokeWidth: 2, stroke: "hsl(var(--card))" }}
              isAnimationActive={!reduced}
              animationDuration={ANIMATION_MS}
              animationEasing="ease-in-out"
            />
          ))}
        </RAreaChart>
      </Frame>
      {showLegend ? <Legend series={series} /> : null}
    </>
  );
}

/* ------------------------------ Line ------------------------------ */

/** Horizontal marker at a value (e.g. the 60 and 75 slop thresholds), drawn in the axis color. */
export type ChartReferenceLine = { y: number; label?: string };

export function ChartLine({
  data,
  xKey,
  series,
  valueFormat = identity,
  height,
  caption = "Line chart",
  className,
  showGrid = true,
  showLegend = true,
  hideValueAxis = false,
  referenceLines = [],
  yDomain,
  connectNulls = false,
}: CartesianCommon & {
  referenceLines?: ChartReferenceLine[];
  /** Fixed value axis range, e.g. `[0, 100]` for scores or `[0, 1]` for rates. */
  yDomain?: [number, number];
  /** Draw across missing points instead of leaving a gap. */
  connectNulls?: boolean;
}) {
  const reduced = usePrefersReducedMotion();
  return (
    <>
      <Frame
        height={height}
        caption={caption}
        className={className}
        sr={
          <SrTable
            caption={caption}
            labels={data.map((d) => String(d[xKey]))}
            series={srSeries(data, series)}
            format={valueFormat}
          />
        }
      >
        <RLineChart
          data={data}
          margin={{ top: 8, right: 8, bottom: 0, left: 0 }}
        >
          {showGrid ? (
            <CartesianGrid vertical={false} stroke={CHART_GRID} />
          ) : null}
          <XAxis dataKey={xKey} {...axisProps} minTickGap={16} />
          <YAxis
            {...axisProps}
            hide={hideValueAxis}
            width={56}
            domain={yDomain}
            tickFormatter={(v) => valueFormat(Number(v))}
          />
          {tooltipFor(valueFormat)}
          {referenceLines.map((line) => (
            <ReferenceLine
              key={line.y}
              y={line.y}
              stroke={CHART_AXIS}
              strokeDasharray="4 4"
              ifOverflow="extendDomain"
              label={
                line.label
                  ? {
                      value: line.label,
                      position: "insideTopRight",
                      fill: CHART_AXIS,
                      fontSize: 12,
                    }
                  : undefined
              }
            />
          ))}
          {series.map((s, i) => (
            <Line
              connectNulls={connectNulls}
              key={s.key}
              type="monotone"
              dataKey={s.key}
              name={s.name}
              stroke={colorAt(i, s)}
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4, strokeWidth: 2, stroke: "hsl(var(--card))" }}
              isAnimationActive={!reduced}
              animationDuration={ANIMATION_MS}
              animationEasing="ease-in-out"
            />
          ))}
        </RLineChart>
      </Frame>
      {showLegend ? <Legend series={series} /> : null}
    </>
  );
}

/* ------------------------------ Bar ------------------------------- */

export function ChartBar({
  data,
  xKey,
  series,
  stacked = false,
  layout = "vertical",
  valueFormat = identity,
  height,
  caption = "Bar chart",
  className,
  showGrid = true,
  showLegend = true,
  hideValueAxis = false,
  categoryWidth = 120,
  barSize,
}: CartesianCommon & {
  stacked?: boolean;
  /** "vertical" = upright bars (default); "horizontal" = bars along the x-axis. */
  layout?: "vertical" | "horizontal";
  /** Width reserved for category labels in the horizontal layout. */
  categoryWidth?: number;
  /** Fixed bar thickness in px. */
  barSize?: number;
}) {
  const reduced = usePrefersReducedMotion();
  const horizontal = layout === "horizontal";
  const radius = CHART_BAR_RADIUS;
  return (
    <>
      <Frame
        height={height}
        caption={caption}
        className={className}
        sr={
          <SrTable
            caption={caption}
            labels={data.map((d) => String(d[xKey]))}
            series={srSeries(data, series)}
            format={valueFormat}
          />
        }
      >
        <RBarChart
          data={data}
          layout={horizontal ? "vertical" : "horizontal"}
          margin={{ top: 8, right: 8, bottom: 0, left: 0 }}
          barCategoryGap={horizontal ? "24%" : "28%"}
        >
          {showGrid ? (
            <CartesianGrid
              vertical={horizontal}
              horizontal={!horizontal}
              stroke={CHART_GRID}
            />
          ) : null}
          {horizontal ? (
            <>
              <XAxis
                type="number"
                {...axisProps}
                hide={hideValueAxis}
                tickFormatter={(v) => valueFormat(Number(v))}
              />
              <YAxis
                type="category"
                dataKey={xKey}
                {...axisProps}
                width={categoryWidth}
                tickFormatter={(v: string) =>
                  v.length > 18 ? `${v.slice(0, 17)}\u2026` : v
                }
              />
            </>
          ) : (
            <>
              <XAxis dataKey={xKey} {...axisProps} minTickGap={8} />
              <YAxis
                {...axisProps}
                hide={hideValueAxis}
                width={56}
                tickFormatter={(v) => valueFormat(Number(v))}
              />
            </>
          )}
          <Tooltip
            content={(props) => (
              <ChartTooltipContent
                active={props.active}
                payload={props.payload as readonly TooltipEntry[] | undefined}
                label={props.label as ReactNode}
                valueFormat={valueFormat}
              />
            )}
            cursor={{ fill: "hsl(var(--subtle-hover))" }}
            wrapperStyle={{ outline: "none" }}
          />
          {series.map((s, i) => {
            const last = i === series.length - 1;
            const rounded =
              !stacked || last
                ? horizontal
                  ? ([0, radius, radius, 0] as [number, number, number, number])
                  : ([radius, radius, 0, 0] as [number, number, number, number])
                : 0;
            return (
              <Bar
                key={s.key}
                dataKey={s.key}
                name={s.name}
                stackId={stacked ? "stack" : undefined}
                fill={colorAt(i, s)}
                radius={rounded}
                barSize={barSize}
                maxBarSize={horizontal ? 28 : 48}
                isAnimationActive={!reduced}
                animationDuration={ANIMATION_MS}
                animationEasing="ease-in-out"
              />
            );
          })}
        </RBarChart>
      </Frame>
      {showLegend ? <Legend series={series} /> : null}
    </>
  );
}

/* ------------------------------ Donut ----------------------------- */

export function ChartDonut({
  data,
  colors,
  valueFormat = identity,
  height = 240,
  caption = "Donut chart",
  className,
  centerLabel,
  centerValue,
}: {
  data: { name: string; value: number }[];
  colors?: string[];
  valueFormat?: Formatter;
  height?: number;
  caption?: string;
  className?: string;
  /** Small caption rendered in the donut hole (e.g. "Total"). */
  centerLabel?: ReactNode;
  /** Headline value rendered in the donut hole. */
  centerValue?: ReactNode;
}) {
  const reduced = usePrefersReducedMotion();
  const palette = colors ?? CHART_COLORS;
  const hasCenter = centerLabel !== undefined || centerValue !== undefined;
  return (
    <Frame
      height={height}
      caption={caption}
      className={className}
      overlay={
        hasCenter ? (
          <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center">
            {centerValue !== undefined ? (
              <span className="max-w-[45%] truncate font-display metric text-title3 text-neutral-fg1">
                {centerValue}
              </span>
            ) : null}
            {centerLabel !== undefined ? (
              <span className="max-w-[45%] truncate text-caption text-neutral-fg3">
                {centerLabel}
              </span>
            ) : null}
          </div>
        ) : null
      }
      sr={
        <SrTable
          caption={caption}
          labels={data.map((d) => d.name)}
          series={[{ name: "Value", values: data.map((d) => d.value) }]}
          format={valueFormat}
        />
      }
    >
      <PieChart>
        <Pie
          data={data}
          dataKey="value"
          nameKey="name"
          innerRadius="62%"
          outerRadius="86%"
          paddingAngle={data.length > 1 ? 1 : 0}
          cornerRadius={0}
          stroke="hsl(var(--card))"
          strokeWidth={2}
          isAnimationActive={!reduced}
          animationDuration={ANIMATION_MS}
          animationEasing="ease-in-out"
        >
          {data.map((_, i) => (
            <Cell key={i} fill={palette[i % palette.length]} />
          ))}
        </Pie>
        <Tooltip
          content={(props) => (
            <ChartTooltipContent
              active={props.active}
              payload={props.payload as readonly TooltipEntry[] | undefined}
              valueFormat={valueFormat}
              hideLabel
            />
          )}
          wrapperStyle={{ outline: "none" }}
        />
      </PieChart>
    </Frame>
  );
}

/* ---------------------------- Sparkline --------------------------- */

/**
 * Tiny axis-less area chart for StatCard `sparkline` slots. Uses
 * `currentColor` by default so it inherits the StatCard tone color.
 */
export function ChartSparkline({
  data,
  dataKey = "value",
  color = "currentColor",
  height = 32,
  caption = "Trend",
}: {
  data: ChartPoint[];
  dataKey?: string;
  color?: string;
  height?: number;
  caption?: string;
}) {
  const reduced = usePrefersReducedMotion();
  return (
    <div role="img" aria-label={caption} className="w-full">
      <ResponsiveContainer width="100%" height={height}>
        <RAreaChart
          data={data}
          margin={{ top: 2, right: 0, bottom: 0, left: 0 }}
        >
          <Area
            type="monotone"
            dataKey={dataKey}
            stroke={color}
            strokeWidth={1.5}
            fill={color}
            fillOpacity={CHART_AREA_OPACITY}
            dot={false}
            activeDot={false}
            isAnimationActive={!reduced}
            animationDuration={ANIMATION_MS}
          />
        </RAreaChart>
      </ResponsiveContainer>
    </div>
  );
}

/**
 * Hourly rainfall bars with threshold lines, drawn with uPlot (a small canvas chart library).
 *
 * How the kinds of data look different (never by colour alone):
 *   observed (weather model)  solid teal bars, left of the "Now" line
 *   forecast                  hatched teal bars with a dashed outline, in the grey "forecast" area
 *   SIMULATED (demo)          narrower purple bars with a white outline, on top; legend says DEMO
 * Threshold lines use the severity colours and carry their level and value as text.
 * Teal and purple were checked with the dataviz palette validator (colour-blind safe on white).
 */
import 'uplot/dist/uPlot.min.css'

import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import uPlot from 'uplot'

import { useLanguage } from '@/i18n'
import { formatNumber } from '@/lib/format'

import { CHART_COLORS as COLORS, hourLabel, LINE_COLORS, type ChartColumns, type ThresholdLine } from './rainfall'

/** A diagonal-stripe fill for forecast bars (texture = a second cue besides colour). */
function hatch(ctx: CanvasRenderingContext2D): CanvasPattern | string {
  const tile = document.createElement('canvas')
  tile.width = tile.height = 8
  const c = tile.getContext('2d')
  if (!c) return COLORS.forecastFill
  c.fillStyle = COLORS.forecastFill
  c.fillRect(0, 0, 8, 8)
  c.strokeStyle = COLORS.observed
  c.lineWidth = 1.5
  c.beginPath()
  c.moveTo(0, 8)
  c.lineTo(8, 0)
  c.stroke()
  return ctx.createPattern(tile, 'repeat') ?? COLORS.forecastFill
}

interface Props {
  columns: ChartColumns
  lines: ThresholdLine[]
  yMax: number
  label: string
}

export function RainfallChart({ columns, lines, yMax, label }: Props) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const box = useRef<HTMLDivElement>(null)
  const [tip, setTip] = useState<{ left: number; top: number; index: number } | null>(null)

  useEffect(() => {
    const element = box.current
    if (!element) return
    const height = () => (element.clientWidth < 640 ? 260 : 340)
    const mm = (v: number) => formatNumber(v, language)

    // One bar per hour, ending at the hour's end (align -1). min 3 px so a single hour stays visible.
    const bars = (size: number) => uPlot.paths.bars!({ size: [size, 40, 3 * uPlot.pxRatio], align: -1, radius: 0.15 })
    const opts: uPlot.Options = {
      width: element.clientWidth,
      height: height(),
      legend: { show: false }, // our own legend (HTML) is under the chart
      tzDate: (ts) => uPlot.tzDate(new Date(ts * 1000), 'Asia/Kathmandu'),
      cursor: { points: { show: false }, drag: { x: false, y: false } },
      scales: { x: { time: true }, y: { range: [0, yMax] } },
      padding: [12, 12, 0, 0],
      axes: [
        {
          stroke: COLORS.muted,
          grid: { show: false },
          ticks: { stroke: COLORS.grid },
          space: 56,
          incrs: [3600 * 3, 3600 * 6, 3600 * 12, 86400, 2 * 86400],
          values: (_u, splits) => splits.map((s) => hourLabel(s, language)),
          font: '12px "Noto Sans Devanagari Variable", sans-serif',
        },
        {
          stroke: COLORS.muted,
          grid: { stroke: COLORS.grid, width: 1 },
          ticks: { show: false },
          size: 44,
          values: (_u, splits) => splits.map(mm),
          font: '12px "Noto Sans Devanagari Variable", sans-serif',
          label: t('dashboard.rainfall.unit'),
          labelFont: '12px "Noto Sans Devanagari Variable", sans-serif',
          labelSize: 18,
        },
      ],
      series: [
        {},
        { label: 'observed', fill: COLORS.observed, stroke: COLORS.observed, width: 0, paths: bars(0.9), points: { show: false } },
        {
          label: 'forecast',
          fill: (u) => hatch(u.ctx),
          stroke: COLORS.observed,
          width: 1,
          dash: [4, 3],
          paths: bars(0.9),
          points: { show: false },
        },
        // Drawn last (on top). A 1 px white edge separates it from an observed bar in the same hour.
        { label: 'simulated', fill: COLORS.simulated, stroke: '#ffffff', width: 1, paths: bars(1), points: { show: false } },
      ],
      hooks: {
        drawClear: [
          (u) => {
            // Grey background for the forecast hours, right of "now".
            const { ctx, bbox } = u
            const x = Math.round(u.valToPos(columns.now, 'x', true))
            ctx.save()
            ctx.fillStyle = COLORS.forecastArea
            ctx.fillRect(x, bbox.top, bbox.left + bbox.width - x, bbox.height)
            ctx.restore()
          },
        ],
        draw: [
          (u) => {
            const { ctx, bbox } = u
            const dpr = uPlot.pxRatio
            ctx.save()
            ctx.font = `${12 * dpr}px "Noto Sans Devanagari Variable", sans-serif`
            ctx.textBaseline = 'alphabetic'
            const right = bbox.left + bbox.width
            // Threshold lines: dashed, in the severity colour, labelled with level + value at
            // the LEFT end, over the oldest hours, so the label never hides the latest rain.
            // (uPlot leaves textAlign at "right" after drawing the y axis, so set it here.)
            for (const line of lines) {
              const y = Math.round(u.valToPos(line.mm, 'y', true))
              ctx.strokeStyle = LINE_COLORS[line.level]
              ctx.lineWidth = 2 * dpr
              ctx.setLineDash([6 * dpr, 4 * dpr])
              ctx.beginPath()
              ctx.moveTo(bbox.left, y)
              ctx.lineTo(bbox.left + bbox.width, y)
              ctx.stroke()
              const text = t('dashboard.rainfall.thresholdLabel', { level: t(`level.${line.level}`), mm: mm(line.mm) })
              const width = ctx.measureText(text).width
              ctx.fillStyle = 'rgba(255,255,255,0.92)'
              ctx.fillRect(bbox.left + 2 * dpr, y - 17 * dpr, width + 8 * dpr, 15 * dpr)
              ctx.fillStyle = COLORS.text
              ctx.textAlign = 'left'
              ctx.fillText(text, bbox.left + 6 * dpr, y - 5 * dpr)
            }
            // "Now" line with a label.
            const x = Math.round(u.valToPos(columns.now, 'x', true))
            ctx.setLineDash([])
            ctx.strokeStyle = COLORS.now
            ctx.lineWidth = 1.5 * dpr
            ctx.beginPath()
            ctx.moveTo(x, bbox.top)
            ctx.lineTo(x, bbox.top + bbox.height)
            ctx.stroke()
            // "Now → Forecast" right of the line, or "Now" left of it if there is no room.
            ctx.fillStyle = COLORS.text
            const label = `${t('dashboard.rainfall.now')} → ${t('dashboard.rainfall.forecast')}`
            if (x + 6 * dpr + ctx.measureText(label).width <= right) {
              ctx.textAlign = 'left'
              ctx.fillText(label, x + 6 * dpr, bbox.top + 14 * dpr)
            } else {
              ctx.textAlign = 'right'
              ctx.fillText(`${t('dashboard.rainfall.now')} →`, x - 6 * dpr, bbox.top + 14 * dpr)
            }
            ctx.restore()
          },
        ],
        setCursor: [
          (u) => {
            const index = u.cursor.idx
            if (index === null || index === undefined || u.cursor.left === undefined || u.cursor.left < 0) {
              setTip(null)
              return
            }
            setTip({ left: u.cursor.left, top: u.cursor.top ?? 0, index })
          },
        ],
      },
    }
    const data: uPlot.AlignedData = [columns.hours, columns.observed, columns.forecast, columns.simulated]
    const plot = new uPlot(opts, data, element)
    const resize = new ResizeObserver(() => plot.setSize({ width: element.clientWidth, height: height() }))
    resize.observe(element)
    return () => {
      resize.disconnect()
      plot.destroy()
    }
  }, [columns, lines, yMax, language, t])

  return (
    <div className="relative" onMouseLeave={() => setTip(null)}>
      <div ref={box} role="img" aria-label={label} data-testid="rainfall-chart" />
      {tip && <Tooltip columns={columns} {...tip} />}
    </div>
  )
}

/** The values of the hour under the pointer. */
function Tooltip({ columns, left, top, index }: { columns: ChartColumns; left: number; top: number; index: number }) {
  const { t } = useTranslation()
  const { language } = useLanguage()
  const end = columns.hours[index]
  const rows = [
    ['observed', columns.observed[index], COLORS.observed],
    ['forecast', columns.forecast[index], COLORS.observed],
    ['simulated', columns.simulated[index], COLORS.simulated],
  ] as const
  const shown = rows.filter(([, value]) => value !== null)
  return (
    <div
      aria-hidden="true"
      className="pointer-events-none absolute z-10 min-w-44 rounded-md border border-border bg-card p-2 text-sm shadow-lg"
      style={{ left: Math.min(left + 56, (typeof window !== 'undefined' ? window.innerWidth : 9999) - 220), top: Math.max(0, top - 10) }}
    >
      <p className="font-semibold">
        {hourLabel(end - 3600, language, true)}–{hourLabel(end, language)}
      </p>
      {shown.length === 0 ? (
        <p className="text-muted-foreground">{t('dashboard.rainfall.noValue')}</p>
      ) : (
        shown.map(([key, value, color]) => (
          <p key={key} className="flex items-center justify-between gap-3">
            <span className="flex items-center gap-1.5">
              <span className="inline-block size-2.5 rounded-sm" style={{ background: color }} />
              {t(`dashboard.rainfall.${key}`)}
            </span>
            <strong>{formatNumber(value!, language)} mm</strong>
          </p>
        ))
      )}
    </div>
  )
}

import React, { useState } from 'react';

interface TrendPoint {
  date: string;
  total: number;
  high_critical: number;
}

export const TrendLineChart: React.FC<{ data: TrendPoint[] }> = ({ data }) => {
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);

  if (!data || data.length === 0) {
    return (
      <div className="h-56 flex items-center justify-center text-sm text-[#8E8B82]">
        No trend data available
      </div>
    );
  }

  const width = 760;
  const height = 220;
  const padL = 36;
  const padR = 16;
  const padT = 16;
  const padB = 28;
  const plotW = width - padL - padR;
  const plotH = height - padT - padB;

  const maxY = Math.max(4, ...data.map((d) => d.total));
  const stepX = data.length > 1 ? plotW / (data.length - 1) : plotW;

  const pointsTotal = data.map((d, i) => ({
    x: padL + i * stepX,
    y: padT + plotH - (d.total / maxY) * plotH,
    ...d,
  }));

  const pointsCrit = data.map((d, i) => ({
    x: padL + i * stepX,
    y: padT + plotH - (d.high_critical / maxY) * plotH,
  }));

  const pathTotal = pointsTotal.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x} ${p.y}`).join(' ');
  const areaTotal = `${pathTotal} L ${pointsTotal[pointsTotal.length - 1].x} ${padT + plotH} L ${pointsTotal[0].x} ${padT + plotH} Z`;
  const pathCrit = pointsCrit.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x} ${p.y}`).join(' ');

  const midY = Math.round(maxY / 2);
  const yTicks = [0, midY, maxY];

  const lastIdx = pointsTotal.length - 1;

  return (
    <div className="relative w-full">
      <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-56 overflow-visible">
        {yTicks.map((tick) => {
          const y = padT + plotH - (tick / maxY) * plotH;
          return (
            <g key={tick}>
              <line x1={padL} y1={y} x2={width - padR} y2={y} className="stroke-[#ECEAE3] dark:stroke-[#2D322E]" />
              <text x={padL - 10} y={y + 4} textAnchor="end" className="fill-[#8E8B82] text-[11px]">
                {tick}
              </text>
            </g>
          );
        })}

        <path d={areaTotal} className="fill-[#E6E4DC] dark:fill-[#1E5B45]" fillOpacity="0.38" />
        <path d={pathTotal} fill="none" className="stroke-[#165B43] dark:stroke-[#45C48F]" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
        <path d={pathCrit} fill="none" stroke="#C95B34" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />

        {pointsTotal.map((p, i) => {
          const showEndDot = i === lastIdx || hoverIdx === i;
          return (
            <g key={p.date}>
              {(i === 0 || i === lastIdx || i === 4 || i === 8) && (
                <text x={p.x} y={height - 6} textAnchor="middle" className="fill-[#8E8B82] text-[10px]">
                  {p.date.slice(5)}
                </text>
              )}
              {showEndDot && (
                <>
                  <circle cx={p.x} cy={p.y} r={4.5} fill="#165B43" stroke="#FFFFFF" strokeWidth="1.5" />
                  <circle cx={pointsCrit[i].x} cy={pointsCrit[i].y} r={4} fill="#C95B34" stroke="#FFFFFF" strokeWidth="1.5" />
                </>
              )}
              <rect
                x={p.x - stepX / 2}
                y={padT}
                width={Math.max(stepX, 16)}
                height={plotH}
                fill="transparent"
                onMouseEnter={() => setHoverIdx(i)}
                onMouseLeave={() => setHoverIdx(null)}
              />
            </g>
          );
        })}
      </svg>

      {hoverIdx !== null && pointsTotal[hoverIdx] && (
        <div className="absolute top-2 right-4 bg-white border border-[#E6E4DC] rounded-xl px-3.5 py-2.5 text-xs shadow-md pointer-events-none">
          <div className="font-mono text-[#75726A] mb-1">{pointsTotal[hoverIdx].date}</div>
          <div className="flex items-center justify-between gap-4 text-[#1C1B18]">
            <span className="flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-[#165B43]" /> Total
            </span>
            <span className="font-bold tabular-nums">{pointsTotal[hoverIdx].total}</span>
          </div>
          <div className="flex items-center justify-between gap-4 text-[#1C1B18] mt-0.5">
            <span className="flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-[#C95B34]" /> High / Critical
            </span>
            <span className="font-bold tabular-nums">{pointsTotal[hoverIdx].high_critical}</span>
          </div>
        </div>
      )}
    </div>
  );
};

const BAR_COLORS = [
  'bg-[#165B43]',
  'bg-[#C95B34]',
  'bg-[#B59438]',
  'bg-[#6E7B8B]',
  'bg-[#1C1B18] dark:bg-[#9CA3AF]',
];

export const CategoryProgressList: React.FC<{
  items: { name: string; count: number }[];
  total: number;
}> = ({ items, total }) => {
  const denom = Math.max(1, total);
  return (
    <div className="space-y-4">
      {items.map((item, idx) => {
        const pct = Math.round((item.count / denom) * 100);
        const color = BAR_COLORS[idx % BAR_COLORS.length];
        return (
          <div key={item.name} className="space-y-1.5">
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium text-[#1C1B18]">{item.name}</span>
              <span className="text-[#75726A] tabular-nums">
                {item.count} · {pct}%
              </span>
            </div>
            <div className="h-1.5 bg-[#EFECE4] rounded-full overflow-hidden">
              <div
                className={`h-full rounded-full ${color}`}
                style={{ width: `${Math.max(4, pct)}%` }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
};

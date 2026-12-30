export const html = window.htm.bind(window.React.createElement);
const { useEffect, useRef } = window.React;

export function StatusBadge({ status, label }) {
  const safe = String(status || "neutral").toLowerCase();
  return html`<span class="badge badge-${safe}">${label || status}</span>`;
}

export function DemoBadge({ text = "DEMO DATA" }) {
  return html`<span class="badge badge-demo">${text}</span>`;
}

export function ChartCanvas({ type = "bar", data, options = {}, height = 260 }) {
  const canvasRef = useRef(null);
  const chartRef = useRef(null);

  useEffect(() => {
    if (!canvasRef.current || !window.Chart) return;
    if (chartRef.current) {
      chartRef.current.destroy();
    }
    const ctx = canvasRef.current.getContext("2d");
    chartRef.current = new window.Chart(ctx, {
      type,
      data,
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: "bottom", labels: { boxWidth: 12, font: { size: 11 } } },
        },
        ...options,
      },
    });
    return () => {
      if (chartRef.current) {
        chartRef.current.destroy();
        chartRef.current = null;
      }
    };
  }, [type, JSON.stringify(data), JSON.stringify(options)]);

  return html`<div class="chart-box" style=${{ height: `${height}px` }}>
    <canvas ref=${canvasRef}></canvas>
  </div>`;
}

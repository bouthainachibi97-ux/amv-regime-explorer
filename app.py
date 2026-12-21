<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>EXC2-03 AMV Explorer</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 900px; margin: 2rem auto; padding: 0 1rem; color: #0f172a; }
    .bar { display: flex; flex-wrap: wrap; gap: 1rem; align-items: end; margin-bottom: 1rem; }
    label { display: flex; flex-direction: column; gap: 0.25rem; font-size: 0.9rem; }
    button { padding: 0.55rem 1rem; background: #0f766e; color: #fff; border: 0; border-radius: 6px; cursor: pointer; }
    canvas { width: 100%; border: 1px solid #cbd5e1; border-radius: 8px; background: #fff; }
    .meta { margin: 0.75rem 0; font-weight: 600; }
    .note { font-size: 0.85rem; color: #475569; margin-top: 0.5rem; }
  </style>
</head>
<body>
  <h2>EXC2-03 AMV Sensitivity Explorer (Client-Side MVP)</h2>
  <div class="bar">
    <label>Period (yr) <input id="period" type="number" value="65" min="20" max="140" /></label>
    <label>Warming Gain <input id="gain" type="number" value="0.45" min="0" max="2" step="0.05" /></label>
    <label>Seed <input id="seed" type="number" value="42" min="1" max="9999" /></label>
    <button onclick="render()">Update</button>
    <button onclick="downloadCSV()" style="background:#1d4ed8;">Download CSV</button>
  </div>
  <div class="meta" id="summary"></div>
  <canvas id="chart" width="900" height="360"></canvas>
  <p class="note">Synthetic AR(1) + multidecadal sensitivity prototype for EXC2-03 (not CMIP/PMIP or reanalysis data).</p>

  <script>
    let lastRows = [];

    function mulberry32(a) {
      return function() {
        let t = a += 0x6D2B79F5;
        t = Math.imul(t ^ t >>> 15, t | 1);
        t ^= t + Math.imul(t ^ t >>> 7, t | 61);
        return ((t ^ t >>> 14) >>> 0) / 4294967296;
      };
    }

    function randn(rng) {
      const u = Math.max(1e-7, rng()), v = rng();
      return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v);
    }

    function render() {
      const period = Number(document.getElementById("period").value) || 65;
      const gain = Number(document.getElementById("gain").value) || 0.45;
      const seed = Number(document.getElementById("seed").value) || 42;
      const rng = mulberry32(seed);

      const N = 400;
      let ar = 0;
      const sst = [];
      for (let t = 0; t < N; t++) {
        const regime = 1 / (1 + Math.exp(-(t - N * 0.55) / 25));
        const amp = 0.22 * (1 + gain * regime);
        const forced = 0.35 * regime;
        ar = 0.85 * ar + 0.12 * randn(rng);
        const val = amp * Math.sin((2 * Math.PI * t) / period + 0.25 * Math.sin((2 * Math.PI * t) / 200)) + forced + ar;
        sst.push(val);
      }

      const roll = sst.map((_, i) => {
        const s = Math.max(0, i - 15), e = Math.min(N, i + 15);
        const slice = sst.slice(s, e);
        return slice.reduce((a, b) => a + b, 0) / slice.length;
      });

      lastRows = sst.map((v, i) => ({ year: 1627 + i, sst_c: v.toFixed(4), rolling_30yr_c: roll[i].toFixed(4) }));

      const std = arr => {
        const m = arr.reduce((a, b) => a + b, 0) / arr.length;
        return Math.sqrt(arr.reduce((a, b) => a + (b - m) ** 2, 0) / arr.length);
      };
      const ratio = (std(sst.slice(200)) / Math.max(1e-6, std(sst.slice(0, 200)))).toFixed(3);
      document.getElementById("summary").textContent = `Input Period: ${period} yr | Late/Early STD Ratio: ${ratio}`;

      const c = document.getElementById("chart");
      const ctx = c.getContext("2d");
      ctx.clearRect(0, 0, c.width, c.height);

      const pad = 40, w = c.width - pad * 2, h = c.height - pad * 2;
      const minV = Math.min(...sst) - 0.1, maxV = Math.max(...sst) + 0.1;
      const yMap = v => pad + h - ((v - minV) / (maxV - minV)) * h;

      ctx.strokeStyle = "#94a3b8"; ctx.lineWidth = 1;
      ctx.beginPath();
      sst.forEach((v, i) => {
        const x = pad + (i / (N - 1)) * w, y = yMap(v);
        i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      });
      ctx.stroke();

      ctx.strokeStyle = "#0f766e"; ctx.lineWidth = 2.5;
      ctx.beginPath();
      roll.forEach((v, i) => {
        const x = pad + (i / (N - 1)) * w, y = yMap(v);
        i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      });
      ctx.stroke();
    }

    function downloadCSV() {
      const csv = ["year,sst_c,rolling_30yr_c", ...lastRows.map(r => `${r.year},${r.sst_c},${r.rolling_30yr_c}`)].join("\n");
      const blob = new Blob([csv], { type: "text/csv" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "amv_synthetic.csv";
      a.click();
    }

    render();
  </script>
</body>
</html>

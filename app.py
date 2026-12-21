from pathlib import Path
import gradio as gr
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def run_amv(period_yr: float = 65.0, warming_gain: float = 0.45, seed: int = 42):
    years = 400
    rng = np.random.default_rng(int(seed))
    t = np.arange(years, dtype=float)

    regime = 1.0 / (1.0 + np.exp(-(t - years * 0.55) / 25.0))
    amp = 0.22 * (1.0 + warming_gain * regime)
    forced = 0.35 * regime

    eps = rng.normal(0.0, 0.12, size=years)
    ar1 = np.zeros(years)
    for i in range(1, years):
        ar1[i] = 0.85 * ar1[i - 1] + eps[i]

    sst = amp * np.sin(2.0 * np.pi * t / period_yr + 0.25 * np.sin(2.0 * np.pi * t / 200.0)) + forced + ar1
    df = pd.DataFrame({
        "year": np.arange(1627, 1627 + years),
        "sst_anomaly_c": sst,
        "rolling_30yr_c": pd.Series(sst).rolling(30, center=True, min_periods=1).mean(),
    })

    centered = sst - sst.mean()
    freqs = np.fft.rfftfreq(years, d=1.0)
    power = np.abs(np.fft.rfft(centered)) ** 2
    mask = freqs > 0
    periods = 1.0 / freqs[mask]
    power = power[mask]
    band = (periods >= 15.0) & (periods <= 180.0)
    peak_period = float(periods[band][int(np.argmax(power[band]))])

    half = years // 2
    var_ratio = float(df["sst_anomaly_c"].iloc[half:].std() / df["sst_anomaly_c"].iloc[:half].std())

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9, 5), constrained_layout=True)
    ax1.plot(df["year"], df["sst_anomaly_c"], color="#64748b", lw=0.7, alpha=0.7, label="Synthetic annual")
    ax1.plot(df["year"], df["rolling_30yr_c"], color="#0f766e", lw=2.0, label="30-yr mean")
    ax1.legend(frameon=False)
    ax2.plot(periods[band], power[band], color="#1d4ed8", lw=1.5)
    ax2.axvline(peak_period, color="#dc2626", ls="--", label=f"Peak ~ {peak_period:.1f} yr")
    ax2.legend(frameon=False)

    out_csv = Path("summary_amv.csv")
    pd.DataFrame([{
        "peak_period_yr": round(peak_period, 2),
        "variance_ratio": round(var_ratio, 4),
    }]).to_csv(out_csv, index=False)

    return fig, f"Peak: {peak_period:.1f} yr | Ratio: {var_ratio:.3f}", str(out_csv)


demo = gr.Interface(
    fn=run_amv,
    inputs=[
        gr.Slider(20, 140, value=65, step=1, label="Period (yr)"),
        gr.Slider(0, 2, value=0.45, step=0.05, label="Warming Gain"),
        gr.Number(value=42, label="Seed"),
    ],
    outputs=[gr.Plot(), gr.Textbox(label="Summary"), gr.File(label="CSV")],
    title="EXC2-03 AMV Sensitivity MVP (Synthetic)",
    description="Synthetic testbed for sensitivity checks only; not CMIP/PMIP data.",
)

if __name__ == "__main__":
    demo.launch()

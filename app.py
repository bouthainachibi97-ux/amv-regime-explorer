from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(page_title="EXC2-03 AMV Explorer", layout="wide")


def simulate_amv(
    years: int = 400,
    period_yr: float = 65.0,
    warming_gain: float = 0.45,
    red_noise_phi: float = 0.85,
    seed: int = 42,
) -> pd.DataFrame:
    rng = np.random.default_rng(int(seed))
    t = np.arange(years, dtype=float)

    # Synthetic regime shift for sensitivity testing (not CMIP/PMIP output)
    regime = 1.0 / (1.0 + np.exp(-(t - years * 0.55) / 25.0))
    amplitude = 0.22 * (1.0 + float(warming_gain) * regime)
    forced_trend = 0.35 * regime

    phi = float(np.clip(red_noise_phi, 0.0, 0.98))
    eps = rng.normal(0.0, 0.12, size=years)
    ar1 = np.zeros(years)
    for i in range(1, years):
        ar1[i] = phi * ar1[i - 1] + eps[i]

    phase = 2.0 * np.pi * t / float(period_yr) + 0.25 * np.sin(2.0 * np.pi * t / 200.0)
    sst = amplitude * np.sin(phase) + forced_trend + ar1

    return pd.DataFrame({
        "year": np.arange(1627, 1627 + years),
        "sst_anomaly_c": sst,
        "rolling_30yr_c": pd.Series(sst).rolling(30, center=True, min_periods=1).mean(),
        "regime_weight": regime,
    })


def compute_spectrum(sst: np.ndarray):
    centered = sst - np.mean(sst)
    freqs = np.fft.rfftfreq(len(centered), d=1.0)
    power = np.abs(np.fft.rfft(centered)) ** 2
    mask = freqs > 0
    periods = 1.0 / freqs[mask]
    power = power[mask]
    band = (periods >= 15.0) & (periods <= 180.0)
    peak_period = float(periods[band][int(np.argmax(power[band]))])
    return periods[band], power[band], peak_period


st.title("EXC2-03 AMV Sensitivity Explorer (Streamlit MVP)")
st.caption(
    "Synthetic AR(1) and multidecadal sensitivity diagnostic for EXC2-03 (A199-26). "
    "Not CMIP/PMIP model output or reanalysis data."
)

with st.sidebar:
    period_yr = st.slider("Input Period (yr)", 20.0, 140.0, 65.0, 1.0)
    warming_gain = st.slider("Warming Gain", 0.0, 2.0, 0.45, 0.05)
    red_noise_phi = st.slider("AR(1) Persistence (phi)", 0.0, 0.95, 0.85, 0.05)
    seed = st.number_input("Random Seed", min_value=1, max_value=9999, value=42, step=1)

df = simulate_amv(
    period_yr=period_yr,
    warming_gain=warming_gain,
    red_noise_phi=red_noise_phi,
    seed=int(seed),
)
periods, power, peak_period = compute_spectrum(df["sst_anomaly_c"].to_numpy())

half = len(df) // 2
std_early = float(df["sst_anomaly_c"].iloc[:half].std())
std_late = float(df["sst_anomaly_c"].iloc[half:].std())
var_ratio = std_late / std_early if std_early > 0 else 0.0

c1, c2, c3 = st.columns(3)
c1.metric("Dominant Period", f"{peak_period:.1f} yr")
c2.metric("Variance Ratio (Late/Early)", f"{var_ratio:.3f}")
c3.metric("Late STD", f"{std_late:.3f} °C")

fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 5.8), constrained_layout=True)
ax1.plot(df["year"], df["sst_anomaly_c"], color="#64748b", lw=0.75, alpha=0.7, label="Annual (synthetic)")
ax1.plot(df["year"], df["rolling_30yr_c"], color="#0f766e", lw=2.1, label="30-yr rolling mean")
ax1.set_ylabel("SST Anomaly (°C)")
ax1.set_title("Synthetic AMV Regime & Smoothing")
ax1.legend(frameon=False)

ax2.plot(periods, power, color="#1d4ed8", lw=1.6)
ax2.axvline(peak_period, color="#dc2626", ls="--", lw=1.2, label=f"Peak ~ {peak_period:.1f} yr")
ax2.set_xlabel("Period (years)")
ax2.set_ylabel("FFT Power")
ax2.legend(frameon=False)

st.pyplot(fig)

out_dir = Path("outputs")
out_dir.mkdir(parents=True, exist_ok=True)
png_path = out_dir / "amv_diagnostics.png"
fig.savefig(png_path, dpi=150)
plt.close(fig)

summary_df = pd.DataFrame([{
    "period_input_yr": period_yr,
    "warming_gain": warming_gain,
    "red_noise_phi": red_noise_phi,
    "seed": int(seed),
    "early_std_c": round(std_early, 4),
    "late_std_c": round(std_late, 4),
    "variance_ratio_late_early": round(var_ratio, 4),
    "dominant_period_yr": round(peak_period, 2),
}])

st.download_button(
    "Download Summary CSV",
    data=summary_df.to_csv(index=False).encode("utf-8"),
    file_name="summary_amv.csv",
    mime="text/csv",
)
st.download_button(
    "Download Diagnostic PNG",
    data=png_path.read_bytes(),
    file_name="amv_diagnostics.png",
    mime="image/png",
)

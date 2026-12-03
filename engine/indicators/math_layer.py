import numpy as np
import pandas as pd
from typing import Tuple

def wilder_rma(series: pd.Series, period: int) -> pd.Series:
    values = series.to_numpy(dtype=float)
    n = len(values)
    out = np.full(n, np.nan, dtype=float)
    if n < period: return pd.Series(out, index=series.index)
    out[period - 1] = np.nanmean(values[:period])
    for i in range(period, n):
        out[i] = (out[i - 1] * (period - 1) + values[i]) / period
    return pd.Series(out, index=series.index)

def compute_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    close = close.astype(float).reset_index(drop=True)
    delta = close.diff()
    gain  = delta.clip(lower=0.0).iloc[1:].reset_index(drop=True)
    loss  = (-delta).clip(lower=0.0).iloc[1:].reset_index(drop=True)
    avg_gain = wilder_rma(gain, period)
    avg_loss = wilder_rma(loss, period)
    rs  = avg_gain / avg_loss
    rsi = 100.0 - (100.0 / (1.0 + rs))
    rsi = rsi.mask((avg_loss == 0) & (avg_gain > 0), 100.0)
    rsi = rsi.mask((avg_loss == 0) & (avg_gain == 0), 50.0)
    rsi.index = rsi.index + 1
    return rsi.reindex(close.index)

def compute_adx(df: pd.DataFrame, period: int = 14) -> Tuple[pd.Series, pd.Series, pd.Series]:
    high  = df["highPrice"].astype(float).reset_index(drop=True)
    low   = df["lowPrice"].astype(float).reset_index(drop=True)
    close = df["closePrice"].astype(float).reset_index(drop=True)
    prev_close = close.shift(1)
    tr = pd.concat([high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1).max(axis=1)
    up_move   = high - high.shift(1)
    down_move = low.shift(1) - low
    plus_dm  = pd.Series(np.where((up_move > down_move) & (up_move > 0), up_move, 0.0), index=df.index)
    minus_dm = pd.Series(np.where((down_move > up_move) & (down_move > 0), down_move, 0.0), index=df.index)
    plus_dm.iloc[0], minus_dm.iloc[0] = np.nan, np.nan
    tr_c, plus_dm_c, minus_dm_c = tr.iloc[1:].reset_index(drop=True), plus_dm.iloc[1:].reset_index(drop=True), minus_dm.iloc[1:].reset_index(drop=True)
    tr_s, plus_dm_s, minus_dm_s = wilder_rma(tr_c, period), wilder_rma(plus_dm_c, period), wilder_rma(minus_dm_c, period)
    plus_di  = 100.0 * plus_dm_s  / tr_s.replace(0, np.nan)
    minus_di = 100.0 * minus_dm_s / tr_s.replace(0, np.nan)
    dx = 100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    adx_c = wilder_rma(dx.dropna(), period)
    plus_di.index = plus_di.index + 1
    minus_di.index = minus_di.index + 1
    adx_c.index = adx_c.index + 1
    return adx_c.reindex(df.index), plus_di.reindex(df.index), minus_di.reindex(df.index)

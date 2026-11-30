# Iqana research report

## Executive summary
Recent activity measures reinforce the reported contraction in sampled quote volume, although a spike and wide spread show that bursts persist; the latest reading is below the recent median. This supports an activity-only conclusion, not a directional trading signal.

## Context
This run describes activity, variability, spikes, contractions, and regime shifts in BTCUSDT futures quote volume; it can support conclusions about sampled activity, not price direction. The file has 747 observations from 2020-01-01 through 2022-01-16, retaining the last hourly value observed each day rather than daily totals. The reported regime is down, with no unavailable fragments or stated date gaps.

## Metrics
All selected metrics are available. median_30d: 342.305M USDT — compare typical activity across historical windows; volume_trend_slope_30d: -0.011 — assess within-window activity direction; volume_sma_ratio_7d: -0.133 — compare short-horizon activity after spikes; volume_sma_ratio_30d: -0.420 — provide the longer-horizon activity comparison; volume_spike_count_30d: 1 — count high readings in the window; range_30d: 1.242B USDT — compare sampled-value spread; latest_value: 234.846M USDT — identify the final sample for recent-distribution comparison; volume_percentile_30d: 1.0 — rank the final sample within its preceding window.

## Prediction and signal
Directional bias: unknown; research signal: unknown (buy: false). Uncalibrated evidence-strength score: 0.35, based on a 0.50 starting score reduced by 0.15 for lacking independent price evidence. Caveat: volume data alone cannot establish price direction.

## Analysis
Negative short- and longer-window activity comparisons align with the negative trend slope, making the weakness look broader than a single low final reading. A spike and wide spread coexist with that subdued pattern, so bursts have not necessarily displaced the weaker baseline; the available window does not show whether the recent spike persisted through the following week. Historical notes describe sharp readings followed by much lower next-day samples, but do not establish week-long aftermaths. The reported percentile of 1.0 conflicts with the latest value being below the median, so it cannot reliably characterize the latest sample’s rank.

## Risks and limitations
- One hourly sample per day can miss intraday activity and is not a daily volume total.
- Current-window metrics do not establish historical baseline persistence or the duration of activity after past spikes.
- The percentile convention is unspecified and its reported value conflicts with the latest value and median.
- No price series is available for directional assessment.

## Follow-up
- Compare median and range across comparable 30-day windows from early 2020 through January 2022.
- Inspect sampled readings during the week after the recent and cited historical spikes.
- Verify the calculation and ranking convention for the 30-day percentile.

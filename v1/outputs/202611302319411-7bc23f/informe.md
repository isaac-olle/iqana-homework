# Iqana research report

## Executive summary
Sampled BTCUSDT quote-volume activity shifted to a higher scale after early 2020, remained bursty, and was generally smaller in later periods; the latest sample is below recent reference levels. The sharp retracement after a 2024 burst and the recent mix of spikes and contractions show that activity is uneven, so these observations describe sampled activity—not daily totals or price direction.

## Context
This run describes changes and instability in BTCUSDT futures quote-volume activity, using the last hourly observation sampled each day. The 2,208 observations cover 2020-01-01 through 2026-01-16; the objective supports conclusions about sampled activity, not price direction, price volatility, or trading signals. The regime is sideways; qualitative market risk is high for activity instability only, with medium confidence. No unavailable chunks are reported. The column is unclassified in the document profile, with no registered metrics.

## Metrics
All selected metrics are available. mean_30d: 280,729,010.9787 USDT — compare average sampled activity across historical 30-day episodes. median_30d: 243,889,325.5875 USDT — compare typical levels with less influence from bursts. volume_spike_count_30d: 1 — compare burst frequency across episodes. volume_contraction_count_30d: 3 — compare sharp-decline frequency as a measure of instability. volume_return_7d: -0.1599 — assess sampled-activity change over the week after bursts, not a price return. volume_zscore_30d: -0.9562 — compare unusually large readings against local activity patterns. latest_value: 100,648,845.3603 USDT on 2026-01-16 — identify the final sample, not daily total volume. volume_percentile_30d: 1.0 — place the final sample within the recent distribution.



## Analysis
The reported 2024-05-20 sample of about 3.06 billion USDT fell to about 375 million the next day, illustrating that a large burst need not persist. Reported 2025 bursts of about 5.97 billion and 4.20 billion coexist with generally smaller readings from July onward, but comparable period counts and follow-up samples are missing, so changes in burst frequency and post-burst behavior cannot be established. In the latest window, the final sample is below the mean and median, with a negative z-score and a negative 7-day measure consistent with lower recent activity; however, the reported percentile of 1.0 conflicts with that picture and should not be used to rank the sample reliably.

## Risks and limitations
- One last-hour observation per day is not daily total quote volume.
- Historical-window statistics are insufficient to quantify changes in typical scale or burst frequency across the requested periods.
- The 30-day percentile convention is unspecified and its value is inconsistent with other recent measures.
- The profiled raw-column maximum, about 14.48 billion, is not reconciled with the sampled-series reports' largest burst, about 5.97 billion.

## Follow-up
- Verify the percentile definition and reconcile the raw-column maximum with the reported sampled-series bursts.
- Provide matched historical-period distributions and burst counts for early 2020, late 2020/2021, late 2022, late 2024/early 2025, and July 2025 through 2026-01-16.
- Provide daily follow-up samples after the reported 2025 bursts to assess how quickly activity retreated.

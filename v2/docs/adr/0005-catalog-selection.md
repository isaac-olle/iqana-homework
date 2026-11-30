# ADR-005: Select sources using the objective and dictionary

Status: Accepted

## Context

BTCUSDT identifies a contract in both Binance files. The file definitions distinguish its closing price from its traded quote volume.

## Alternatives

- Always analyze every CSV.
- Select initial files and columns using catalog metadata.

## Decision

Run the Contexter first. Resolve the objective, asset, dates and interests against descriptions, column coverage and the dictionary. Record missing information.

## Consequences

- Initial scans focus on the request.
- A selection is a starting point and the Analyzer may need additional sources.

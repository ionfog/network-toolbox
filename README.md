# Network Toolbox

[简体中文](README_CN.md)

Compare Windows network conditions using small, repeatable observations.

## Quick start

Open a terminal in the repository root. Requires Python 3.11+. Tested on Windows with Python 3.13. No pip packages required.

```sh
python toolbox.py --demo normal --compare congestion
```

The sample goes from 12 to 125 ms mean RTT with 20% simulated loss. [Open the report](examples/report.md).

## Usage and settings

Synthetic cases include normal, latency, loss, dns and congestion. Use --local for aggregate adapter, IPv4, default route, gateway, DNS and Wi-Fi measurements. Add --target 127.0.0.1 --count 2 to try loopback. Use --port for one authorized TCP service and --ab to prompt for phase B. No active traffic by default. The local resolver can use its cache.

## Design, limits and next steps

Python aggregates observations from a Windows PowerShell helper and writes Markdown, JSON and CSV under reports. Set --out to change the folder. Existing report files are replaced. See [measurement details](docs/measurement.md). Windows live mode uses IPv4 and recognizes English and Chinese radio labels. Missing fields stay unknown. Future work includes more locales.

## Tests

```sh
python -B -m unittest discover -s tests
```

See [Security](SECURITY.md). This update used AI assistance. No open-source license has been selected. Python and system tools retain their own terms.

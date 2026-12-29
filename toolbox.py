"""Privacy-preserving Windows link diagnostics and two-phase comparisons."""
import argparse
import csv
import json
import math
import os
import re
import socket
import statistics
import subprocess
import sys

from pathlib import Path

CASES = {
    "normal": [12, 14, 12, 11, 11],
    "latency": [190, 215, 173, 160, 220],
    "loss": [21, None, 17, None, 25],
    "dns": [],
    "congestion": [75, 120, None, 195, 110],
}
ROOT = Path(__file__).resolve().parent


def metrics(samples):
    good = [v for v in samples if v is not None]
    gaps = [abs(b - a) for a, b in zip(samples, samples[1:])
            if a is not None and b is not None]
    return {
        "sent": len(samples), "received": len(good),
        "loss_pct": round(100 * (1 - len(good) / len(samples)), 2) if samples else None,
        "mean_ms": round(statistics.mean(good), 2) if good else None,
        "p95_ms": sorted(good)[math.ceil(len(good) * .95) - 1] if good else None,
        "jitter_ms": round(statistics.mean(gaps), 2) if gaps else None,
    }


def diagnose(row):
    notes = []
    if row.get("up") == 0:
        notes.append("No active adapter reported")
    if row.get("routes") == 0:
        notes.append("No IPv4 default route reported")
    if row.get("resolution") == "failed":
        notes.append("Name resolution failed or timed out")
    if row.get("tcp") == "failed":
        notes.append("Service connection failed or timed out")
    if row["loss_pct"]:
        notes.append("ICMP replies missing; filtering is possible")
    if (row["mean_ms"] or 0) >= 100:
        notes.append("Mean round trip reached 100 ms")
    if (row.get("signal_pct") is not None and row["signal_pct"] < 50):
        notes.append("Weak reported signal")
    return " / ".join(notes) or "No rule triggered within available observations"


def demo(case):
    crowded = case == "congestion"
    row = dict(source="synthetic", scenario=case, up=1, ipv4=1, gateways=1,
               routes=1, dns_configured=True, wifi="connected",
               signal_pct=44 if crowded else 86, channel=36,
               rx_mbps=144 if crowded else 866, tx_mbps=144 if crowded else 866,
               resolution="failed" if case == "dns" else "ok",
               tcp="skipped" if case == "dns" else "ok", **metrics(CASES[case]))
    return dict(row, finding=diagnose(row))


def system_tool(name):
    return str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / name)


def snapshot():
    fields = ("up", "ipv4", "gateways", "routes", "dns_configured",
              "wifi", "signal_pct", "channel", "rx_mbps", "tx_mbps")
    try:
        args = [system_tool("WindowsPowerShell/v1.0/powershell.exe"),
                "-NoLogo", "-NonInteractive", "-NoProfile", "-Command",
                (ROOT / "snapshot.ps1").read_text(encoding="utf-8")]
        obj = json.loads(subprocess.check_output(args, timeout=12, stderr=subprocess.DEVNULL))
        return {k: v if (type(v) in (int, float, bool) and math.isfinite(v))
                or (k == "wifi" and v in ("connected", "unknown")) else None
                for k in fields for v in [obj.get(k)]}
    except (OSError, subprocess.SubprocessError, ValueError, AttributeError):
        return dict.fromkeys(fields)


def resolve(host):
    # Bound the OS resolver in a child so a stuck DNS provider cannot stall the CLI.
    code = ("import socket,sys;print(socket.getaddrinfo(sys.argv[1],None,"
            "socket.AF_INET,socket.SOCK_STREAM)[0][4][0])")
    try:
        return subprocess.check_output([sys.executable, "-I", "-c", code, host],
                                       timeout=5, stderr=subprocess.DEVNULL, text=True).strip()
    except (OSError, subprocess.SubprocessError):
        return None


def probe(address, count):
    # .NET returns numeric timings independent of the Windows display language.
    socket.inet_pton(socket.AF_INET, address)
    cmd = ("$p=New-Object Net.NetworkInformation.Ping; $a=for($i=0;$i -lt "
           + str(count) + ";$i++){try{$r=$p.Send('" + address + "',900);"
           "if($r.Status -eq 'Success'){[int]$r.RoundtripTime}else{-1}}"
           "catch{-1};Start-Sleep -Milliseconds 1000};$p.Dispose();"
           "ConvertTo-Json -InputObject @($a) -Compress")
    try:
        raw = subprocess.check_output([system_tool("WindowsPowerShell/v1.0/powershell.exe"),
                                       "-NoProfile", "-NonInteractive", "-Command", cmd],
                                      timeout=2 * count + 6, stderr=subprocess.DEVNULL)
        vals = json.loads(raw)
        if len(vals) == count and all(type(x) is int for x in vals):
            return [v if v >= 0 else None for v in vals]
    except (OSError, subprocess.SubprocessError, TypeError, ValueError):
        pass
    return []


def live(host, port, count):
    row = dict(source="local", scenario="snapshot", **snapshot(),
               resolution="skipped", tcp="skipped")
    samples = []
    if host:
        ip = resolve(host)
        row["resolution"] = "ok" if ip else "failed"
        if ip:
            if port:
                try:
                    with socket.create_connection((ip, port), timeout=2):
                        row["tcp"] = "ok"
                except OSError:
                    row["tcp"] = "failed"
            samples = probe(ip, count)
    row.update(metrics(samples))
    row["finding"] = diagnose(row)
    if host and row["resolution"] == "ok" and not samples:
        row["finding"] = "ICMP measurement unavailable / " + row["finding"]
    return row


def difference(a, b):
    keys = ("mean_ms", "p95_ms", "jitter_ms", "loss_pct", "signal_pct", "rx_mbps", "tx_mbps")
    return {k: round(b[k] - a[k], 2) if None not in (a[k], b[k]) else None for k in keys}


def report(rows, folder):
    delta = difference(*rows) if len(rows) == 2 else {}
    columns = list(rows[0])
    header = ["# Network Toolbox", "", "Source — " + rows[0]["source"], "",
              "| Measure | A |" + (" B | B − A |" if delta else ""),
              "|---|---|" + ("---|---|" if delta else "")]
    for key in columns:
        cells = [key, *(r[key] for r in rows)]
        if delta:
            cells.append(delta.get(key))
        header.append("| " + " | ".join("—" if v is None else str(v) for v in cells) + " |")
    header += ["", "Missing values are unknown. Loss and signal changes are percentage points.",
               "A timing change alone cannot establish wireless congestion."]
    folder.mkdir(parents=True, exist_ok=True)
    if any((folder / name).is_symlink() for name in ("report.md", "report.json", "report.csv")):
        raise PermissionError("Refusing symlink output")
    (folder / "report.md").write_text("\n".join(header) + "\n", encoding="utf-8")
    (folder / "report.json").write_text(json.dumps({"phases": rows, "delta": delta},
                                                  indent=2) + "\n", encoding="utf-8")
    with (folder / "report.csv").open("w", encoding="utf-8-sig", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=["phase", *columns])
        writer.writeheader()
        for phase, row in zip("AB", rows):
            writer.writerow(dict(phase=phase, **row))
    return "\n".join(header)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--demo", choices=CASES, default=None)
    mode.add_argument("--local", action="store_true", help="Read Windows configuration counts")
    p.add_argument("--compare", choices=CASES, help="Second synthetic phase")
    p.add_argument("--target", help="One authorized IPv4 address or DNS name")
    p.add_argument("--port", type=int, help="One TCP service on the target")
    p.add_argument("--count", type=int, default=5)
    p.add_argument("--ab", action="store_true", help="Prompt before a second local phase")
    p.add_argument("--out", type=Path, default=Path("reports"))
    args = p.parse_args(argv)
    if not 1 <= args.count <= 10 or (args.port is not None and
                                    (not args.target or not 1 <= args.port <= 65535)):
        p.error("Use 1–10 samples and an optional port 1–65535 with --target")
    if args.target is not None and not re.fullmatch(
            r"(?=.{1,253}$)[a-zA-Z0-9](?:[a-zA-Z0-9.-]*[a-zA-Z0-9])?", args.target):
        p.error("Expected a single DNS name or IPv4 address")
    if not args.local and (args.target or args.ab):
        p.error("Active checks require --local")
    if args.local and (args.compare or os.name != "nt" or (args.ab and not args.target)):
        p.error("Local mode requires Windows; --ab requires --target and excludes --compare")
    try:
        if args.out.resolve() == (ROOT / "examples").resolve() and args.local:
            p.error("Keep live output outside the synthetic examples directory")
        if args.local:
            rows = [live(args.target, args.port, args.count)]
            if args.ab and input("Change one condition. Type B to sample again: ").strip() == "B":
                rows.append(live(args.target, args.port, args.count))
        else:
            rows = [demo(args.demo or "normal")]
            if args.compare:
                rows.append(demo(args.compare))
        output = report(rows, args.out)
        print(output.replace("−", "-").replace("—", "-"))
    except (OSError, EOFError):
        p.error("Check input availability and output folder permissions")


if __name__ == "__main__":
    main()

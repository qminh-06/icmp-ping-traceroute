"""Plot per-hop RTT values from traceroute's CSV output."""

import argparse
import csv
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt


def plot_rtt(csv_path: str, output_path: str) -> None:
    values: dict[int, list[float]] = defaultdict(list)
    observed_hops: set[int] = set()
    target = "traceroute target"
    with Path(csv_path).open(newline="", encoding="utf-8") as csv_file:
        for row in csv.DictReader(csv_file):
            target = row.get("target") or target
            observed_hops.add(int(row["hop"]))
            if row.get("rtt_ms"):
                values[int(row["hop"])].append(float(row["rtt_ms"]))
    if not values:
        raise SystemExit("No RTT samples found in the CSV file; all probes may have timed out.")

    hops = sorted(observed_hops)
    averages = [sum(values[hop]) / len(values[hop]) if values[hop] else float("nan") for hop in hops]
    valid = [(hop, values[hop]) for hop in hops if values[hop]]
    valid_means = [sum(samples) / len(samples) for _, samples in valid]
    errors = [
        [mean - min(samples) for mean, (_, samples) in zip(valid_means, valid)],
        [max(samples) - mean for mean, (_, samples) in zip(valid_means, valid)],
    ]

    figure, axis = plt.subplots(figsize=(9, 5))
    axis.plot(hops, averages, "o-", label="Mean RTT")
    axis.errorbar([hop for hop, _ in valid], valid_means, yerr=errors, fmt="none",
                  capsize=4, label="Min–max range")
    axis.set(title=f"Traceroute RTT by hop: {target}", xlabel="Hop", ylabel="Round-trip time (ms)")
    axis.set_xticks(hops)
    axis.grid(True, alpha=0.3)
    axis.legend()
    figure.tight_layout()
    figure.savefig(output_path, dpi=160)
    plt.close(figure)
    print(f"RTT chart written to {output_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Plot RTT measurements from traceroute CSV output.")
    parser.add_argument("csv_file", help="CSV produced by src/traceroute.py --csv")
    parser.add_argument("-o", "--output", default="docs/results/traceroute_rtt.png",
                        help="Output image path (default: docs/results/traceroute_rtt.png)")
    args = parser.parse_args()
    plot_rtt(args.csv_file, args.output)


if __name__ == "__main__":
    main()

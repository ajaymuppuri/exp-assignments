"""Send simulated visitors through the running app, with a known lift."""

import argparse
import random
import re

import httpx

RATES = {"control": 0.10, "try_it_free": 0.13}


def simulate(client: httpx.Client, visitors: int, seed: int = 42) -> dict:
    """Visit /pricing as each visitor and start a trial with the variant's rate."""
    rng = random.Random(seed)
    summary = {variant: {"visitors": 0, "trials": 0} for variant in RATES}
    for i in range(1, visitors + 1):
        client.cookies.set("visitor_id", f"sim-{seed}-{i}")
        html = client.get("/pricing").text
        variant = re.search(r'data-variant="([^"]*)"', html).group(1)
        summary[variant]["visitors"] += 1
        if rng.random() < RATES[variant]:
            client.post("/trial")
            summary[variant]["trials"] += 1
    print_table(summary)
    return summary


def print_table(summary: dict) -> None:
    print(f"{'variant':<12} {'visitors':>8} {'trials':>7} {'rate':>7}")
    for variant, counts in summary.items():
        rate = counts["trials"] / counts["visitors"] if counts["visitors"] else 0
        print(f"{variant:<12} {counts['visitors']:>8} {counts['trials']:>7} {rate:>7.1%}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--visitors", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--app-url", default="http://localhost:8002")
    args = parser.parse_args()
    with httpx.Client(base_url=args.app_url) as client:
        simulate(client, args.visitors, args.seed)


if __name__ == "__main__":
    main()

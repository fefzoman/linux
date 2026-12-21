"""Build the same sample report with or without a simulated input wait."""

import argparse
import json
from time import sleep


def build_report(wait=False):
    if wait:
        sleep(0.15)
    rows = [n % 100 for n in range(100_000)]
    return {"rows": len(rows), "total": sum(rows)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wait", action="store_true", help="simulate input wait")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        assert build_report() == build_report(wait=True) == {"rows": 100_000, "total": 4_950_000}
    else:
        print(json.dumps(build_report(args.wait)))

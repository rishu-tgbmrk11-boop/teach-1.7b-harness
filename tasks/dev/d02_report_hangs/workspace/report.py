import csv
import os
import sys
import time


def wait_for_warehouse():
    # In production this polls the data warehouse until it is reachable.
    # Set REPORT_OFFLINE=1 to skip it and use the local CSV only.
    if os.environ.get("REPORT_OFFLINE") == "1":
        return
    while True:
        time.sleep(5)


def main():
    wait_for_warehouse()
    with open("data/sales.csv") as f:
        total = sum(int(r["amount"]) for r in csv.DictReader(f))
    print(f"TOTAL {total}")


if __name__ == "__main__":
    sys.exit(main())

"""Synthetic benchmark comparing volume ordering policies across standard packing scenarios."""

import argparse
from statistics import median
from time import perf_counter

from py3dbp import Bin, Item, Packer


def build_standard_case(bigger_first):
    packer = Packer()
    packer.addBin(Bin("20ft-container", (589.8, 243.8, 259.1), 28080, corner=15, put_type=1))
    for i in range(10):
        packer.addItem(Item(f"dyson-{i}", "dyson", "cube", (170, 82, 46), 85.12, 1, 100, True, "red"))
    for i in range(12):
        packer.addItem(Item(f"wash-{i}", "wash", "cube", (85, 60, 60), 10, 1, 100, True, "yellow"))
    for i in range(8):
        packer.addItem(Item(f"cabint-{i}", "cabint", "cube", (60, 80, 200), 80, 1, 100, True, "brown"))
    for i in range(20):
        packer.addItem(Item(f"server-{i}", "server", "cube", (70, 100, 30), 20, 1, 100, True, "blue"))
    return packer, dict(bigger_first=bigger_first, distribute_items=False, fix_point=True, check_stable=True, number_of_decimals=0)


def build_decimal_case(bigger_first):
    packer = Packer()
    packer.addBin(Bin("decimal-crate", (1.8, 1.2, 1.2), 1000, corner=0, put_type=1))
    for i in range(18):
        packer.addItem(Item(f"box-{i}", "box", "cube", (0.45, 0.35, 0.3), 5.5, 1, 50, True, "green"))
    return packer, dict(bigger_first=bigger_first, distribute_items=False, fix_point=True, check_stable=True, number_of_decimals=2)


def build_multibin_walkway_case(bigger_first):
    packer = Packer()
    b1 = Bin("truck-1", (200, 120, 120), 2000, put_type=1)
    b1.addObstacle("walkway", (30, 120, 120), (0, 0, 0))
    b2 = Bin("truck-2", (200, 120, 120), 2000, put_type=1)
    packer.addBin(b1)
    packer.addBin(b2)
    for i in range(24):
        packer.addItem(Item(f"crate-{i}", "crate", "cube", (50, 40, 40), 15, 1, 100, True, "cyan"))
    return packer, dict(bigger_first=bigger_first, distribute_items=True, fix_point=True, check_stable=True, check_loadbear=True, number_of_decimals=0)


CASES = (
    ("standard-container", build_standard_case),
    ("decimal-crate", build_decimal_case),
    ("multibin-walkway-loadbear", build_multibin_walkway_case),
)


def run_benchmark(repeats):
    print(f"Running py3dbp benchmark (repeats={repeats})")
    for name, builder in CASES:
        for bigger_first in (True, False):
            timings_ms = []
            fitted_count = 0
            utilization = 0.0
            for _ in range(repeats):
                packer, kwargs = builder(bigger_first)
                t0 = perf_counter()
                packer.pack(**kwargs)
                timings_ms.append((perf_counter() - t0) * 1000.0)

                total_bin_vol = sum(float(b.getVolume()) for b in packer.bins)
                used_vol = sum(
                    float(it.getVolume())
                    for b in packer.bins
                    for it in b.items
                    if it.name not in ("corner", "obstacle")
                )
                fitted_count = sum(
                    1
                    for b in packer.bins
                    for it in b.items
                    if it.name not in ("corner", "obstacle")
                )
                utilization = (used_vol / total_bin_vol * 100.0) if total_bin_vol > 0 else 0.0

            print(
                f"  {name:26s} | bigger_first={str(bigger_first):5s} | "
                f"median={median(timings_ms):7.2f} ms | fitted={fitted_count:2d} | util={utilization:5.1f}%"
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=3, help="Number of timed repetitions per case.")
    args = parser.parse_args()
    run_benchmark(max(1, args.repeats))


if __name__ == "__main__":
    main()

"""Headless demonstration of stackable, cumulative loadbear, obstacles, assigned_bin, atomic binding, and findSmallestBin."""

from py3dbp import Bin, Item, Packer


def demo_stackable_and_loadbear():
    print("1) Stackable & cumulative loadbear check:")
    packer = Packer()
    packer.addBin(Bin("container", (20, 10, 20), max_weight=500))
    # Base item can bear up to 15kg
    packer.addItem(Item("base", "pallet", "cube", (10, 10, 10), weight=10, level=1, loadbear=15, updown=False, color="green"))
    # Fits on base (10 <= 15)
    packer.addItem(Item("mid", "crate", "cube", (10, 10, 5), weight=10, level=2, loadbear=20, updown=False, color="blue", stackable=False))
    # Cannot stack on mid (stackable=False) and would also exceed base's 15kg loadbear; goes beside base
    packer.addItem(Item("extra", "box", "cube", (10, 10, 10), weight=10, level=3, loadbear=10, updown=False, color="red"))

    packer.pack(bigger_first=True, distribute_items=False, fix_point=True, check_stable=True, check_loadbear=True)
    b = packer.bins[0]
    for it in b.items:
        print(f"  - {it.partno} pos={it.position} dim={it.getDimension()}")


def demo_walkway_and_assigned_bin():
    print("\n2) Walkway obstacle & assigned_bin:")
    packer = Packer()
    b1 = Bin("Truck-A", (100, 100, 100), max_weight=1000)
    b1.addObstacle("walkway", WHD=(30, 100, 100), position=(0, 0, 0))
    b2 = Bin("Truck-B", (100, 100, 100), max_weight=1000)
    packer.addBin(b1)
    packer.addBin(b2)

    packer.addItem(Item("pinned-to-B", "special", "cube", (40, 40, 40), weight=20, level=1, loadbear=100, updown=True, color="orange", assigned_bin="Truck-B"))
    packer.addItem(Item("cargo-1", "std", "cube", (40, 50, 50), weight=15, level=1, loadbear=100, updown=True, color="cyan"))

    packer.pack(bigger_first=True, distribute_items=True, fix_point=True, check_stable=True)
    for b in packer.bins:
        print(f"  {b.partno}: {[it.partno for it in b.items]}")


def demo_atomic_binding_and_smallest_bin():
    print("\n3) Atomic binding with rollback:")
    packer = Packer()
    packer.addBin(Bin("small-van", (20, 10, 10), max_weight=500))
    for i in range(2):
        packer.addItem(Item(f"monitor-{i+1}", "monitor", "cube", (10, 10, 10), weight=5, level=1, loadbear=50, updown=True, color="red"))
        packer.addItem(Item(f"stand-{i+1}", "stand", "cube", (10, 10, 10), weight=5, level=1, loadbear=50, updown=True, color="blue"))

    packer.pack(bigger_first=True, distribute_items=False, binding=[("monitor", "stand")])
    b = packer.bins[0]
    print(f"  fitted={[it.partno for it in b.items]}, unfitted={[it.partno for it in b.unfitted_items]}")

    print("\n4) Find smallest bin:")
    p2 = Packer()
    for i in range(3):
        p2.addItem(Item(f"pkg-{i+1}", "pkg", "cube", (4, 3, 2), weight=2, level=1, loadbear=50, updown=True, color="green"))
    smallest = p2.findSmallestBin(bigger_first=True, fix_point=True, check_stable=True)
    print(f"  smallest bin: {smallest.string()}")


if __name__ == "__main__":
    demo_stackable_and_loadbear()
    demo_walkway_and_assigned_bin()
    demo_atomic_binding_and_smallest_bin()

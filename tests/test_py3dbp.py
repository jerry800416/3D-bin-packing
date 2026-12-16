import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from py3dbp import Bin, Item, Packer
from py3dbp.auxiliary_methods import intersect
from py3dbp.constants import PutType
import api as packing_api


class TestPy3dbp(unittest.TestCase):
    def assertValidBinPacking(self, bin_obj):
        eps = 1e-9
        bw, bh, bd = float(bin_obj.width), float(bin_obj.height), float(bin_obj.depth)
        for item in bin_obj.items:
            x, y, z = [float(v) for v in item.position]
            w, h, d = [float(v) for v in item.getDimension()]
            self.assertGreaterEqual(x, -eps, f"{item.partno} x < 0")
            self.assertGreaterEqual(y, -eps, f"{item.partno} y < 0")
            self.assertGreaterEqual(z, -eps, f"{item.partno} z < 0")
            self.assertLessEqual(x + w, bw + eps, f"{item.partno} exceeds width")
            self.assertLessEqual(y + h, bh + eps, f"{item.partno} exceeds height")
            self.assertLessEqual(z + d, bd + eps, f"{item.partno} exceeds depth")

        for i in range(len(bin_obj.items)):
            for j in range(i + 1, len(bin_obj.items)):
                self.assertFalse(
                    intersect(bin_obj.items[i], bin_obj.items[j]),
                    f"{bin_obj.items[i].partno} intersects {bin_obj.items[j].partno}",
                )

    def test_issue_37_decimal_dimensions(self):
        for check_stable in (False, True):
            packer = Packer()
            packer.addBin(Bin('dec-bin', (0.9, 0.9, 0.9), 100, corner=0, put_type=PutType.GENERAL))
            for i in range(3):
                packer.addItem(Item(f'c{i}', 'cube', 'cube', (0.3, 0.3, 0.3), 1, 1, 100, True, 'red'))
            packer.pack(
                bigger_first=True,
                distribute_items=False,
                fix_point=True,
                check_stable=check_stable,
                support_surface_ratio=0.75,
                number_of_decimals=2,
            )
            b = packer.bins[0]
            self.assertEqual(len(b.items), 3)
            self.assertValidBinPacking(b)
            positions = [tuple(float(v) for v in it.position) for it in b.items]
            self.assertEqual(len(set(positions)), 3)
            self.assertNotEqual(positions[1], (0.0, 0.0, 0.0))
            self.assertNotEqual(positions[2], (0.0, 0.0, 0.0))
            self.assertAlmostEqual(sum(b.gravity), 100.0, delta=0.1)

    def test_issue_11_and_18_empty_bin_gravity_no_zero_division(self):
        packer = Packer()
        packer.addBin(Bin('Bin1', (5, 5, 5), 100, 0, PutType.GENERAL))
        packer.addBin(Bin('Bin2', (3, 3, 5), 100, 0, PutType.GENERAL))
        packer.addBin(Bin('Bin3', (5, 8, 10), 100, 0, PutType.GENERAL))
        for i in range(4):
            packer.addItem(Item(f'b{i}', 'box', 'cube', (2, 2, 2), 5, 1, 100, True, 'blue'))
        packer.pack(
            bigger_first=True,
            distribute_items=True,
            fix_point=True,
            check_stable=True,
            support_surface_ratio=0.75,
            number_of_decimals=0,
        )
        # At least one bin is empty when distributing 4 small boxes into biggest bin first
        empty_bins = [b for b in packer.bins if not b.items]
        self.assertTrue(len(empty_bins) >= 1)
        for b in empty_bins:
            self.assertEqual(b.gravity, [0, 0, 0, 0])
        for b in packer.bins:
            self.assertValidBinPacking(b)
            if b.items:
                self.assertAlmostEqual(sum(b.gravity), 100.0, delta=0.1)

    def test_gravity_center_cross_quadrant_item(self):
        packer = Packer()
        b = Bin('center-bin', (10, 10, 10), 100)
        packer.addBin(b)
        packer.addItem(Item('center', 'box', 'cube', (4, 4, 2), 10, 1, 100, True, 'red'))
        # Place manually across center (3..7, 3..7) -> equal 25% in each quadrant
        b.items.append(packer.items[0])
        b.items[0].position = [3, 3, 0]
        g = packer.gravityCenter(b)
        self.assertEqual(g, [25.0, 25.0, 25.0, 25.0])

    def test_issue_8_rotation_fits_all_three_cubes(self):
        packer = Packer()
        packer.addBin(Bin('bin', (400, 220, 220), 1000))
        for i in range(3):
            packer.addItem(Item(f'c{i}', 'cube', 'cube', (210, 110, 180), 10, 1, 100, True, 'red'))
        packer.pack(
            bigger_first=True,
            distribute_items=False,
            fix_point=True,
            check_stable=True,
            number_of_decimals=0,
        )
        b = packer.bins[0]
        self.assertEqual(len(b.items), 3)
        self.assertEqual(len(b.unfitted_items), 0)
        self.assertValidBinPacking(b)

    def test_issue_14_multi_condition_sorting(self):
        packer = Packer()
        packer.addBin(Bin('bin', (100, 100, 100), 1000))
        packer.addItem(Item('lvl2_heavy', 'a', 'cube', (2, 2, 2), 1, level=2, loadbear=200, updown=True, color='red'))
        packer.addItem(Item('lvl1_light', 'b', 'cube', (5, 5, 5), 1, level=1, loadbear=10, updown=True, color='blue'))
        packer.addItem(Item('lvl1_heavy_small', 'c', 'cube', (2, 2, 2), 1, level=1, loadbear=100, updown=True, color='green'))
        packer.addItem(Item('lvl1_heavy_big', 'd', 'cube', (4, 4, 4), 1, level=1, loadbear=100, updown=True, color='yellow'))
        packer.pack(bigger_first=True, distribute_items=False, fix_point=True, check_stable=True)
        order = [it.partno for it in packer.bins[0].items]
        self.assertEqual(order, ['lvl1_heavy_big', 'lvl1_heavy_small', 'lvl1_light', 'lvl2_heavy'])

        packer2 = Packer()
        packer2.addBin(Bin('bin', (100, 100, 100), 1000))
        packer2.addItem(Item('lvl1_heavy_big', 'd', 'cube', (4, 4, 4), 1, level=1, loadbear=100, updown=True, color='yellow'))
        packer2.addItem(Item('lvl1_heavy_small', 'c', 'cube', (2, 2, 2), 1, level=1, loadbear=100, updown=True, color='green'))
        packer2.pack(bigger_first=False, distribute_items=False, fix_point=True, check_stable=True)
        order2 = [it.partno for it in packer2.bins[0].items]
        self.assertEqual(order2, ['lvl1_heavy_small', 'lvl1_heavy_big'])

    def test_issue_35_binding_tuple_flat_and_multi_groups(self):
        # List of tuples
        p1 = Packer()
        p1.addBin(Bin('b', (50, 50, 50), 1000))
        for i in range(3):
            p1.addItem(Item(f's{i}', 'server', 'cube', (5, 5, 5), 1, 1, 100, True, 'red'))
        for i in range(2):
            p1.addItem(Item(f'c{i}', 'cabint', 'cube', (5, 5, 5), 1, 1, 100, True, 'blue'))
        p1.addItem(Item('w0', 'wash', 'cube', (5, 5, 5), 1, 1, 100, True, 'green'))
        p1.pack(bigger_first=True, distribute_items=False, binding=[('server', 'cabint', 'wash')])
        b1 = p1.bins[0]
        self.assertEqual(len(b1.items), 3)
        self.assertEqual(sorted(it.name for it in b1.items), ['cabint', 'server', 'wash'])
        self.assertEqual(len(b1.unfitted_items), 3)
        self.assertValidBinPacking(b1)

        # Flat list of strings
        p2 = Packer()
        p2.addBin(Bin('b', (50, 50, 50), 1000))
        for i in range(2):
            p2.addItem(Item(f's{i}', 'server', 'cube', (5, 5, 5), 1, 1, 100, True, 'red'))
        p2.addItem(Item('c0', 'cabint', 'cube', (5, 5, 5), 1, 1, 100, True, 'blue'))
        p2.pack(bigger_first=True, distribute_items=False, binding=['server', 'cabint'])
        b2 = p2.bins[0]
        self.assertEqual(len(b2.items), 2)
        self.assertEqual(sorted(it.name for it in b2.items), ['cabint', 'server'])
        self.assertValidBinPacking(b2)

        # Multiple binding groups + unbound item (no duplicates)
        p3 = Packer()
        p3.addBin(Bin('b', (50, 50, 50), 1000))
        p3.addItem(Item('free1', 'free', 'cube', (5, 5, 5), 1, 1, 100, True, 'gray'))
        for name in ('a', 'a', 'b', 'c', 'd'):
            p3.addItem(Item(f'{name}_{len(p3.items)}', name, 'cube', (5, 5, 5), 1, 1, 100, True, 'red'))
        p3.pack(bigger_first=True, distribute_items=False, binding=[('a', 'b'), ('c', 'd')])
        b3 = p3.bins[0]
        names = [it.name for it in b3.items]
        self.assertEqual(names.count('free'), 1)
        self.assertEqual(names.count('a'), 1)
        self.assertEqual(names.count('b'), 1)
        self.assertEqual(names.count('c'), 1)
        self.assertEqual(names.count('d'), 1)
        self.assertValidBinPacking(b3)

    def test_issue_36_put_type_ordering(self):
        p_gen = Packer()
        p_gen.addBin(Bin('gen', (20, 20, 20), 1000, put_type=PutType.GENERAL))
        for i in range(4):
            p_gen.addItem(Item(f'i{i}', 'box', 'cube', (10, 10, 10), 1, 1, 100, True, 'red'))
        p_gen.pack(bigger_first=True, distribute_items=False)
        pos_gen = [tuple(float(v) for v in it.position) for it in p_gen.bins[0].items]
        self.assertEqual(
            pos_gen,
            sorted(pos_gen, key=lambda p: (p[0], p[2], p[1])),
        )

        p_top = Packer()
        p_top.addBin(Bin('top', (20, 20, 20), 1000, put_type=PutType.OPEN_TOP))
        for i in range(4):
            p_top.addItem(Item(f'i{i}', 'box', 'cube', (10, 10, 10), 1, 1, 100, True, 'red'))
        p_top.pack(bigger_first=True, distribute_items=False)
        pos_top = [tuple(float(v) for v in it.position) for it in p_top.bins[0].items]
        self.assertEqual(
            pos_top,
            sorted(pos_top, key=lambda p: (p[2], p[1], p[0])),
        )

    def test_issue_23_non_stackable_items(self):
        packer = Packer()
        # Height only allows stacking vertically in (10, 10, 20)
        packer.addBin(Bin('tall', (10, 10, 20), 1000))
        packer.addItem(Item('base_nonstack', 'fragile', 'cube', (10, 10, 10), 5, 1, 100, True, 'red', stackable=False))
        packer.addItem(Item('top_item', 'normal', 'cube', (10, 10, 10), 5, 2, 100, True, 'blue', stackable=True))
        packer.pack(bigger_first=True, distribute_items=False, fix_point=True, check_stable=True)
        b = packer.bins[0]
        self.assertEqual(len(b.items), 1)
        self.assertEqual(b.items[0].partno, 'base_nonstack')
        self.assertEqual(len(b.unfitted_items), 1)
        self.assertValidBinPacking(b)

        # Wide bin allows side-by-side placement, and non-stackable item can sit on top of stackable item
        packer2 = Packer()
        packer2.addBin(Bin('wide', (20, 10, 20), 1000))
        packer2.addItem(Item('stack_base', 'base', 'cube', (10, 10, 10), 5, 1, 100, True, 'green', stackable=True))
        packer2.addItem(Item('fragile_top', 'fragile', 'cube', (10, 10, 10), 5, 2, 100, True, 'red', stackable=False))
        packer2.addItem(Item('side_item', 'side', 'cube', (10, 10, 10), 5, 3, 100, True, 'blue', stackable=True))
        packer2.pack(bigger_first=True, distribute_items=False, fix_point=True, check_stable=True)
        b2 = packer2.bins[0]
        self.assertEqual(len(b2.items), 3)
        self.assertValidBinPacking(b2)
        fragile = next(it for it in b2.items if it.partno == 'fragile_top')
        fx, fy, fz = [float(v) for v in fragile.position]
        fw, fh, fd = [float(v) for v in fragile.getDimension()]
        for other in b2.items:
            if other is fragile:
                continue
            ox, oy, oz = [float(v) for v in other.position]
            ow, oh, od = [float(v) for v in other.getDimension()]
            xy_overlap = (min(fx + fw, ox + ow) - max(fx, ox) > 1e-9) and (min(fy + fh, oy + oh) - max(fy, oy) > 1e-9)
            if xy_overlap:
                self.assertLess(oz, fz + fd - 1e-9)

    def test_issue_22_obstacles_walkway_and_mid_bin(self):
        # Walkway at origin
        packer = Packer()
        b = Bin('container', (100, 100, 100), 1000)
        b.addObstacle('walkway', (30, 100, 100), (0, 0, 0))
        packer.addBin(b)
        for i in range(4):
            packer.addItem(Item(f'box{i}', 'box', 'cube', (35, 50, 50), 5, 1, 100, True, 'blue'))
        packer.pack(bigger_first=True, distribute_items=False, fix_point=True, check_stable=True)
        packed_bin = packer.bins[0]
        self.assertValidBinPacking(packed_bin)
        cargo = [it for it in packed_bin.items if it.name != 'obstacle']
        self.assertEqual(len(cargo), 4)
        for it in cargo:
            self.assertGreaterEqual(float(it.position[0]), 30.0 - 1e-9)

        # Mid-bin obstacle keeps origin (0,0,0) usable
        packer2 = Packer()
        b2 = Bin('mid-obs', (100, 50, 50), 1000)
        b2.addObstacle('pillar', (20, 50, 50), (40, 0, 0))
        packer2.addBin(b2)
        packer2.addItem(Item('first', 'box', 'cube', (40, 50, 50), 5, 1, 100, True, 'green'))
        packer2.addItem(Item('second', 'box', 'cube', (40, 50, 50), 5, 1, 100, True, 'yellow'))
        packer2.pack(bigger_first=True, distribute_items=False, fix_point=True, check_stable=True)
        packed_bin2 = packer2.bins[0]
        self.assertValidBinPacking(packed_bin2)
        cargo2 = [it for it in packed_bin2.items if it.name != 'obstacle']
        self.assertEqual(len(cargo2), 2)
        xs = sorted(float(it.position[0]) for it in cargo2)
        self.assertEqual(xs, [0.0, 60.0])

        with self.assertRaises(ValueError):
            b2.addObstacle('bad', (20, 20, 20), (90, 0, 0))

    def test_issue_29_find_smallest_bin(self):
        # Mode 1: Select from candidate bins
        packer = Packer()
        packer.addBin(Bin('small', (5, 5, 5), 100))
        packer.addBin(Bin('medium', (10, 10, 10), 100))
        packer.addBin(Bin('large', (20, 20, 20), 100))
        for i in range(4):
            packer.addItem(Item(f'i{i}', 'box', 'cube', (5, 5, 5), 2, 1, 100, True, 'red'))
        best = packer.findSmallestBin()
        self.assertIsNotNone(best)
        self.assertEqual(best.partno, 'medium')
        self.assertEqual(len(best.items), 4)
        self.assertEqual(len(best.unfitted_items), 0)
        self.assertValidBinPacking(best)

        # Mode 2: Auto-calculate smallest box dimensions
        packer2 = Packer()
        packer2.addItem(Item('a', 'box', 'cube', (4, 3, 2), 2, 1, 100, True, 'red'))
        packer2.addItem(Item('b', 'box', 'cube', (4, 3, 2), 2, 1, 100, True, 'blue'))
        packer2.addItem(Item('c', 'box', 'cube', (4, 3, 2), 2, 1, 100, True, 'green'))
        best2 = packer2.findSmallestBin()
        self.assertIsNotNone(best2)
        self.assertEqual(len(best2.items), 3)
        self.assertEqual(len(best2.unfitted_items), 0)
        self.assertValidBinPacking(best2)
        self.assertGreaterEqual(float(best2.getVolume()), 72.0)
        self.assertLessEqual(float(best2.getVolume()), 125.0)

    def test_issue_19_and_18_api_endpoint(self):
        client = packing_api.app.test_client()
        payload = {
            "box": [
                {
                    "name": "api-box",
                    "WHD": [589.8, 243.8, 259.1],
                    "weight": 28080,
                    "openTop": [1],
                    "corner": 15,
                }
            ],
            "item": [
                {
                    "name": "Dyson",
                    "WHD": [170, 82, 46],
                    "count": 3,
                    "updown": True,
                    "type": 1,
                    "level": 1,
                    "loadbear": 100,
                    "weight": 85.12,
                    "color": "1",
                },
                {
                    "name": "OddBox",
                    "WHD": [15, 11, 9],
                    "count": 2,
                    "updown": True,
                    "type": 1,
                    "level": 3,
                    "loadbear": 100,
                    "weight": 5,
                    "color": "2",
                },
                {
                    "name": "TooBig",
                    "WHD": [999, 999, 999],
                    "count": 1,
                    "updown": True,
                    "type": 1,
                    "level": 1,
                    "loadbear": 100,
                    "weight": 10,
                    "color": "3",
                },
            ],
        }
        resp = client.post('/calPacking', data=json.dumps(payload), content_type='application/json')
        self.assertEqual(resp.status_code, 200)
        body = resp.get_json()
        self.assertTrue(body['Success'])
        fit_items = body['data']['fitItem']
        unfit_items = body['data']['unfitItem']
        self.assertEqual(len(unfit_items), 1)
        self.assertEqual(unfit_items[0]['position'], [0.0, 0.0, 0.0])
        self.assertEqual(unfit_items[0]['originPosition'], [0.0, 0.0, 0.0])

        odd = [it for it in fit_items if it['name'] == 'OddBox'][0]
        for idx in range(3):
            self.assertAlmostEqual(
                odd['position'][idx],
                odd['originPosition'][idx] + odd['WHD'][idx] / 2.0,
                places=6,
            )

        # Compare API fitted items against direct Packer call
        direct = Packer()
        direct.addBin(Bin('api-box', (589.8, 243.8, 259.1), 28080, corner=15, put_type=1))
        for i in range(3):
            direct.addItem(Item(f'Dyson-{i+1}', 'Dyson', 'cube', (170, 82, 46), 85.12, 1, 100, True, 'red'))
        for i in range(2):
            direct.addItem(Item(f'OddBox-{i+1}', 'OddBox', 'cube', (15, 11, 9), 5, 3, 100, True, 'blue'))
        direct.addItem(Item('TooBig-1', 'TooBig', 'cube', (999, 999, 999), 10, 1, 100, True, 'green'))
        direct.pack(bigger_first=True, distribute_items=False, fix_point=True, check_stable=True, number_of_decimals=0)
        self.assertEqual(
            [tuple(float(v) for v in it.position) for it in direct.bins[0].items],
            [tuple(it['originPosition']) for it in fit_items],
        )

        # Invalid JSON must fail gracefully without eval()
        bad_resp = client.post('/calPacking', data='__import__("os")', content_type='application/json')
        self.assertEqual(bad_resp.status_code, 200)
        self.assertFalse(bad_resp.get_json()['Success'])


if __name__ == '__main__':
    unittest.main()

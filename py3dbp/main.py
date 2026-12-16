from .constants import RotationType, Axis
from .auxiliary_methods import intersect, set2Decimal
import numpy as np
# required to plot a representation of Bin and contained items 
from matplotlib.patches import Rectangle,Circle
import matplotlib.pyplot as plt
import mpl_toolkits.mplot3d.art3d as art3d
from collections import Counter
import copy
import math
DEFAULT_NUMBER_OF_DECIMALS = 0
START_POSITION = [0, 0, 0]



class Item:

    def __init__(self, partno,name,typeof, WHD, weight, level, loadbear, updown, color, stackable=True, assigned_bin=None):
        ''' '''
        self.partno = partno
        self.name = name
        self.typeof = typeof
        self.width = WHD[0]
        self.height = WHD[1]
        self.depth = WHD[2]
        self.weight = weight
        # Packing Priority level ,choose 1-3
        self.level = level
        # loadbear
        self.loadbear = loadbear
        # Upside down? True or False
        self.updown = updown if typeof == 'cube' else False
        # Draw item color
        self.color = color
        self.stackable = bool(stackable)
        self.assigned_bin = assigned_bin
        self.rotation_type = 0
        self.position = list(START_POSITION)
        self.number_of_decimals = DEFAULT_NUMBER_OF_DECIMALS


    def formatNumbers(self, number_of_decimals):
        ''' '''
        self.width = set2Decimal(self.width, number_of_decimals)
        self.height = set2Decimal(self.height, number_of_decimals)
        self.depth = set2Decimal(self.depth, number_of_decimals)
        self.weight = set2Decimal(self.weight, number_of_decimals)
        self.number_of_decimals = number_of_decimals


    def string(self):
        ''' '''
        return "%s(%sx%sx%s, weight: %s) pos(%s) rt(%s) vol(%s)" % (
            self.partno, self.width, self.height, self.depth, self.weight,
            self.position, self.rotation_type, self.getVolume()
        )


    def getVolume(self):
        ''' '''
        return set2Decimal(self.width * self.height * self.depth, self.number_of_decimals)


    def getMaxArea(self):
        ''' '''
        a = sorted([self.width,self.height,self.depth],reverse=True) if self.updown == True else [self.width,self.height,self.depth]
    
        return set2Decimal(a[0] * a[1] , self.number_of_decimals)


    def getDimension(self):
        ''' rotation type '''
        if self.rotation_type == RotationType.RT_WHD:
            dimension = [self.width, self.height, self.depth]
        elif self.rotation_type == RotationType.RT_HWD:
            dimension = [self.height, self.width, self.depth]
        elif self.rotation_type == RotationType.RT_HDW:
            dimension = [self.height, self.depth, self.width]
        elif self.rotation_type == RotationType.RT_DHW:
            dimension = [self.depth, self.height, self.width]
        elif self.rotation_type == RotationType.RT_DWH:
            dimension = [self.depth, self.width, self.height]
        elif self.rotation_type == RotationType.RT_WDH:
            dimension = [self.width, self.depth, self.height]
        else:
            dimension = []

        return dimension



class Bin:

    def __init__(self, partno, WHD, max_weight,corner=0,put_type=1):
        ''' '''
        self.partno = partno
        self.width = WHD[0]
        self.height = WHD[1]
        self.depth = WHD[2]
        self.max_weight = max_weight
        self.corner = corner
        self.items = []
        self.obstacles = []
        self.fit_items = np.array([[0, float(WHD[0]), 0, float(WHD[1]), 0, 0]], dtype=float)
        self.unfitted_items = []
        self.number_of_decimals = DEFAULT_NUMBER_OF_DECIMALS
        self.fix_point = False
        self.check_stable = False
        self.check_loadbear = False
        self.support_surface_ratio = 0
        self.put_type = put_type
        # used to put gravity distribution
        self.gravity = []


    def _snapshot(self):
        '''Capture a rollback snapshot of items, fit_items, and unfitted_items.'''
        return (
            copy.deepcopy(self.items),
            self.fit_items.copy(),
            copy.deepcopy(self.unfitted_items),
        )


    def _restore(self, snapshot):
        '''Restore bin state from a snapshot captured by _snapshot().'''
        self.items, self.fit_items, self.unfitted_items = snapshot


    def formatNumbers(self, number_of_decimals):
        ''' '''
        self.width = set2Decimal(self.width, number_of_decimals)
        self.height = set2Decimal(self.height, number_of_decimals)
        self.depth = set2Decimal(self.depth, number_of_decimals)
        self.max_weight = set2Decimal(self.max_weight, number_of_decimals)
        self.number_of_decimals = number_of_decimals
        self.fit_items = np.array([[0, float(self.width), 0, float(self.height), 0, 0]], dtype=float)
        for obs in self.obstacles:
            obs.formatNumbers(number_of_decimals)
            obs.position = [set2Decimal(p, number_of_decimals) for p in obs.position]


    def string(self):
        ''' '''
        return "%s(%sx%sx%s, max_weight:%s) vol(%s)" % (
            self.partno, self.width, self.height, self.depth, self.max_weight,
            self.getVolume()
        )


    def getVolume(self):
        ''' '''
        return set2Decimal(
            self.width * self.height * self.depth, self.number_of_decimals
        )


    def getTotalWeight(self):
        ''' '''
        total_weight = 0

        for item in self.items:
            total_weight += item.weight

        return set2Decimal(total_weight, self.number_of_decimals)


    def _checkStackable(self, item, x, y, z, w, h, d):
        '''Check whether placing item at (x, y, z) violates stackable constraints.'''
        eps = 1e-9
        for existing in self.items:
            ex, ey, ez = [float(v) for v in existing.position]
            ew, eh, ed = [float(v) for v in existing.getDimension()]
            x_overlap = min(x + w, ex + ew) - max(x, ex) > eps
            y_overlap = min(y + h, ey + eh) - max(y, ey) > eps
            if x_overlap and y_overlap:
                if not existing.stackable and z >= ez + ed - eps:
                    return False
                if not item.stackable and ez >= z + d - eps:
                    return False
        return True


    def _checkLoadbear(self, candidate_item):
        '''Verify cumulative top-down weight supported by each item does not exceed its loadbear.'''
        eps = 1e-9
        all_items = self.items + [candidate_item]
        n = len(all_items)
        tops = [float(it.position[2]) + float(it.getDimension()[2]) for it in all_items]
        order = sorted(range(n), key=lambda idx: tops[idx], reverse=True)
        load_on = [0.0] * n

        for idx in order:
            u = all_items[idx]
            ux, uy, uz = [float(v) for v in u.position]
            uw, uh, _ = [float(v) for v in u.getDimension()]
            total_down = float(u.weight) + load_on[idx]
            if uz <= eps or total_down <= eps:
                continue

            supporters = []
            for v_idx in range(n):
                if v_idx == idx or abs(uz - tops[v_idx]) > eps:
                    continue
                v = all_items[v_idx]
                vx, vy, _ = [float(val) for val in v.position]
                vw, vh, _ = [float(val) for val in v.getDimension()]
                ox = min(ux + uw, vx + vw) - max(ux, vx)
                oy = min(uy + uh, vy + vh) - max(uy, vy)
                if ox > eps and oy > eps:
                    supporters.append((v_idx, ox * oy))

            total_area = sum(area for _, area in supporters)
            if total_area > eps:
                for v_idx, area in supporters:
                    load_on[v_idx] += total_down * (area / total_area)

        for idx, it in enumerate(all_items):
            if it.name in ('corner', 'obstacle'):
                continue
            if load_on[idx] > float(it.loadbear) + eps:
                return False
        return True


    def putItem(self, item, pivot,axis=None):
        ''' put item in bin '''
        valid_item_position = item.position
        item.position = pivot
        rotate = RotationType.ALL if item.updown == True else RotationType.Notupdown
        for rot in rotate:
            item.rotation_type = rot
            dimension = item.getDimension()
            # rotatate
            if (
                self.width < pivot[0] + dimension[0] or
                self.height < pivot[1] + dimension[1] or
                self.depth < pivot[2] + dimension[2]
            ):
                continue

            fit = True
            for current_item_in_bin in self.items:
                if intersect(current_item_in_bin, item):
                    fit = False
                    break

            if not fit:
                continue

            # cal total weight
            if self.getTotalWeight() + item.weight > self.max_weight:
                item.position = valid_item_position
                return False

            [w, h, d] = dimension
            [x, y, z] = [float(pivot[0]), float(pivot[1]), float(pivot[2])]

            # fix point float prob
            if self.fix_point == True:
                for _ in range(3):
                    # fix height
                    y = self.checkHeight([x, x + float(w), y, y + float(h), z, z + float(d)])
                    # fix width
                    x = self.checkWidth([x, x + float(w), y, y + float(h), z, z + float(d)])
                    # fix depth
                    z = self.checkDepth([x, x + float(w), y, y + float(h), z, z + float(d)])

                candidate_pos = [
                    set2Decimal(x, self.number_of_decimals),
                    set2Decimal(y, self.number_of_decimals),
                    set2Decimal(z, self.number_of_decimals),
                ]
                item.position = candidate_pos
                if (
                    self.width < candidate_pos[0] + dimension[0] or
                    self.height < candidate_pos[1] + dimension[1] or
                    self.depth < candidate_pos[2] + dimension[2] or
                    any(intersect(current_item_in_bin, item) for current_item_in_bin in self.items)
                ):
                    item.position = pivot
                    continue
                [x, y, z] = [float(candidate_pos[0]), float(candidate_pos[1]), float(candidate_pos[2])]

            if not self._checkStackable(item, x, y, z, float(w), float(h), float(d)):
                item.position = pivot
                continue

            if self.check_loadbear and not self._checkLoadbear(item):
                item.position = pivot
                continue

            # check stability on item
            # rule :
            # 1. Define a support ratio, if the ratio below the support surface does not exceed this ratio, compare the second rule.
            # 2. If there is no support under any vertices of the bottom of the item, then fit = False.
            if self.fix_point == True and self.check_stable == True:
                eps = 1e-9
                # Cal the surface area of item.
                item_area_lower = float(w) * float(h)
                # Cal the surface area of the underlying support.
                support_area_upper = 0.0
                for fit_box in self.fit_items:
                    # Verify that the lower support surface area is greater than the upper support surface area * support_surface_ratio.
                    if abs(z - float(fit_box[5])) <= eps:
                        ox = max(0.0, min(x + float(w), float(fit_box[1])) - max(x, float(fit_box[0])))
                        oy = max(0.0, min(y + float(h), float(fit_box[3])) - max(y, float(fit_box[2])))
                        support_area_upper += ox * oy

                # If not , get four vertices of the bottom of the item.
                if item_area_lower > 0 and (support_area_upper / item_area_lower) + eps < self.support_surface_ratio:
                    four_vertices = [[x, y], [x + float(w), y], [x, y + float(h)], [x + float(w), y + float(h)]]
                    # If any vertices is not supported, try next rotation.
                    c = [False, False, False, False]
                    for fit_box in self.fit_items:
                        if abs(z - float(fit_box[5])) <= eps:
                            for jdx, vertex in enumerate(four_vertices):
                                if (float(fit_box[0]) - eps <= vertex[0] <= float(fit_box[1]) + eps) and (
                                    float(fit_box[2]) - eps <= vertex[1] <= float(fit_box[3]) + eps
                                ):
                                    c[jdx] = True
                    if False in c:
                        item.position = pivot
                        continue

            if self.fix_point == True:
                self.fit_items = np.append(
                    self.fit_items,
                    np.array([[x, x + float(w), y, y + float(h), z, z + float(d)]], dtype=float),
                    axis=0,
                )
                item.position = candidate_pos

            self.items.append(copy.deepcopy(item))
            return True

        item.position = valid_item_position
        return False


    def _findLowestGap(self, intervals, item_span, current_pos):
        '''Find the lowest non-overlapping coordinate along an axis up to current_pos.'''
        eps = 1e-9
        intervals.sort(key=lambda iv: (iv[0], iv[1]))
        max_end = 0.0
        for start, end in intervals:
            if max_end > current_pos + eps:
                break
            if start - max_end >= item_span - eps:
                return max_end
            if end > max_end:
                max_end = end
        return current_pos


    def checkDepth(self,unfix_point):
        ''' fix item position z '''
        eps = 1e-9
        z_ = [[0.0, 0.0], [float(self.depth), float(self.depth)]]
        for j in self.fit_items:
            x_overlap = min(float(j[1]), float(unfix_point[1])) - max(float(j[0]), float(unfix_point[0]))
            y_overlap = min(float(j[3]), float(unfix_point[3])) - max(float(j[2]), float(unfix_point[2]))
            if x_overlap > eps and y_overlap > eps:
                z_.append([float(j[4]), float(j[5])])
        top_depth = float(unfix_point[5] - unfix_point[4])
        return self._findLowestGap(z_, top_depth, float(unfix_point[4]))


    def checkWidth(self,unfix_point):
        ''' fix item position x '''
        eps = 1e-9
        x_ = [[0.0, 0.0], [float(self.width), float(self.width)]]
        for j in self.fit_items:
            z_overlap = min(float(j[5]), float(unfix_point[5])) - max(float(j[4]), float(unfix_point[4]))
            y_overlap = min(float(j[3]), float(unfix_point[3])) - max(float(j[2]), float(unfix_point[2]))
            if z_overlap > eps and y_overlap > eps:
                x_.append([float(j[0]), float(j[1])])
        top_width = float(unfix_point[1] - unfix_point[0])
        return self._findLowestGap(x_, top_width, float(unfix_point[0]))


    def checkHeight(self,unfix_point):
        '''fix item position y '''
        eps = 1e-9
        y_ = [[0.0, 0.0], [float(self.height), float(self.height)]]
        for j in self.fit_items:
            x_overlap = min(float(j[1]), float(unfix_point[1])) - max(float(j[0]), float(unfix_point[0]))
            z_overlap = min(float(j[5]), float(unfix_point[5])) - max(float(j[4]), float(unfix_point[4]))
            if x_overlap > eps and z_overlap > eps:
                y_.append([float(j[2]), float(j[3])])
        top_height = float(unfix_point[3] - unfix_point[2])
        return self._findLowestGap(y_, top_height, float(unfix_point[2]))


    def addObstacle(self, partno, WHD, position, color='#000000', stackable=False):
        '''Register a fixed-position obstacle (e.g. walkway or pillar) inside the bin.'''
        w, h, d = [float(v) for v in WHD]
        x, y, z = [float(v) for v in position]
        if (
            w <= 0 or h <= 0 or d <= 0 or
            x < 0 or y < 0 or z < 0 or
            x + w > float(self.width) or
            y + h > float(self.height) or
            z + d > float(self.depth)
        ):
            raise ValueError('Obstacle position and dimensions must fit within the bin bounds.')

        obs = Item(
            partno=partno,
            name='obstacle',
            typeof='cube',
            WHD=WHD,
            weight=0,
            level=0,
            loadbear=0,
            updown=False,
            color=color,
            stackable=stackable,
        )
        obs.position = list(position)
        self.obstacles.append(obs)
        return obs


    def putObstacle(self, obstacle):
        '''Place a pre-configured obstacle into the bin at its fixed coordinates.'''
        obs = copy.deepcopy(obstacle)
        obs.formatNumbers(self.number_of_decimals)
        obs.position = [set2Decimal(p, self.number_of_decimals) for p in obs.position]
        self.items.append(obs)
        ox, oy, oz = [float(p) for p in obs.position]
        ow, oh, od = [float(v) for v in obs.getDimension()]
        self.fit_items = np.append(
            self.fit_items,
            np.array([[ox, ox + ow, oy, oy + oh, oz, oz + od]], dtype=float),
            axis=0,
        )


    def addCorner(self):
        '''add container coner '''
        if self.corner != 0 :
            corner = set2Decimal(self.corner, self.number_of_decimals)
            corner_list = []
            for i in range(8):
                a = Item(
                    partno='corner{}'.format(i),
                    name='corner', 
                    typeof='cube',
                    WHD=(corner,corner,corner), 
                    weight=0, 
                    level=0, 
                    loadbear=0, 
                    updown=True, 
                    color='#000000')
                a.formatNumbers(self.number_of_decimals)

                corner_list.append(a)
            return corner_list


    def putCorner(self,info,item):
        '''put coner in bin '''
        x = set2Decimal(self.width - self.corner, self.number_of_decimals)
        y = set2Decimal(self.height - self.corner, self.number_of_decimals)
        z = set2Decimal(self.depth - self.corner, self.number_of_decimals)
        pos = [[0,0,0],[0,0,z],[0,y,z],[0,y,0],[x,y,0],[x,0,0],[x,0,z],[x,y,z]]
        item.position = pos[info]
        self.items.append(item)

        corner = [float(item.position[0]),float(item.position[0])+float(self.corner),float(item.position[1]),float(item.position[1])+float(self.corner),float(item.position[2]),float(item.position[2])+float(self.corner)]

        self.fit_items = np.append(self.fit_items,np.array([corner], dtype=float),axis=0)
        return


    def clearBin(self):
        ''' clear item which in bin '''
        self.items = []
        self.fit_items = np.array([[0, float(self.width), 0, float(self.height), 0, 0]], dtype=float)
        return


class Packer:

    def __init__(self):
        ''' '''
        self.bins = []
        self.items = []
        self.unfit_items = []
        self.total_items = 0
        self.binding = []
        self._unbound_front = []
        self._binding_sets = []
        self._unbound_back = []
        self._binding_excess = []
        # self.apex = []


    def addBin(self, bin):
        ''' '''
        return self.bins.append(bin)


    def addItem(self, item):
        ''' '''
        self.total_items = len(self.items) + 1

        return self.items.append(item)


    def _canAssignToBin(self, item, bin):
        '''Return True if item has no bin restriction or matches the given bin.'''
        return item.assigned_bin is None or item.assigned_bin == bin.partno or item.assigned_bin is bin


    def pack2Bin(self, bin, item,fix_point,check_stable,support_surface_ratio, check_loadbear=False):
        ''' pack item to bin '''
        fitted = False
        bin.fix_point = fix_point
        bin.check_stable = check_stable
        bin.check_loadbear = check_loadbear
        bin.support_surface_ratio = support_surface_ratio
        item.position = [set2Decimal(0, bin.number_of_decimals)] * 3
        item.rotation_type = 0

        # first put corners and pre-configured obstacles into bin if bin is currently empty
        if not bin.items:
            if bin.corner != 0:
                corner_lst = bin.addCorner()
                for i in range(len(corner_lst)):
                    bin.putCorner(i, corner_lst[i])

            for obs in bin.obstacles:
                bin.putObstacle(obs)

            if not bin.items:
                response = bin.putItem(item, item.position)
                if not response:
                    bin.unfitted_items.append(item)
                    return False
                return True

        if bin.putItem(item, list(item.position)):
            return True

        for axis in range(0, 3):
            items_in_bin = bin.items
            for ib in items_in_bin:
                pivot = [0, 0, 0]
                w, h, d = ib.getDimension()
                if axis == Axis.WIDTH:
                    pivot = [ib.position[0] + w,ib.position[1],ib.position[2]]
                elif axis == Axis.HEIGHT:
                    pivot = [ib.position[0],ib.position[1] + h,ib.position[2]]
                elif axis == Axis.DEPTH:
                    pivot = [ib.position[0],ib.position[1],ib.position[2] + d]
                    
                if bin.putItem(item, pivot, axis):
                    fitted = True
                    break
            if fitted:
                break
        if not fitted:
            bin.unfitted_items.append(item)
            return False
        return True


    def _mergeBindingGroups(self, binding):
        '''Merge overlapping binding groups via Union-Find while preserving first-seen order.'''
        if not binding:
            return []
        if all(isinstance(entry, str) for entry in binding):
            raw_groups = [tuple(binding)]
        else:
            raw_groups = [tuple(entry) for entry in binding if len(entry) > 0]
        if not raw_groups:
            return []

        parent = {}
        order = []

        def _find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        def _union(a, b):
            ra, rb = _find(a), _find(b)
            if ra != rb:
                parent[rb] = ra

        for group in raw_groups:
            first = None
            for name in group:
                if name not in parent:
                    parent[name] = name
                    order.append(name)
                if first is None:
                    first = name
                else:
                    _union(first, name)

        components = {}
        for name in order:
            root = _find(name)
            components.setdefault(root, []).append(name)
        return [tuple(names) for names in components.values()]


    def sortBinding(self, bin=None, bigger_first=False):
        ''' sorted by merged binding sets '''
        groups = self._mergeBindingGroups(self.binding)
        if not groups:
            self._unbound_front = list(self.items)
            self._binding_sets = []
            self._unbound_back = []
            self._binding_excess = []
            return

        bound_names = {name for group in groups for name in group}
        front, back = [], []
        seen_bound = False
        for item in self.items:
            if item.name in bound_names:
                seen_bound = True
            elif not seen_bound:
                front.append(item)
            else:
                back.append(item)

        binding_sets = []
        used_ids = set()
        for group in groups:
            buckets = [
                [item for item in self.items if item.name == name and id(item) not in used_ids]
                for name in group
            ]
            min_c = min(len(bucket) for bucket in buckets) if buckets else 0
            for idx in range(min_c):
                group_set = [bucket[idx] for bucket in buckets]
                group_set.sort(
                    key=lambda item: (
                        item.level,
                        -float(item.loadbear),
                        -float(item.getVolume()) if bigger_first else float(item.getVolume()),
                    )
                )
                binding_sets.append(group_set)
                for chosen in group_set:
                    used_ids.add(id(chosen))

        excess = [
            item for item in self.items
            if item.name in bound_names and id(item) not in used_ids
        ]
        self._unbound_front = front
        self._binding_sets = binding_sets
        self._unbound_back = back
        self._binding_excess = excess
        self.unfit_items.extend(excess)
        self.items = front + [it for gs in binding_sets for it in gs] + back
        return


    def _packGroup(self, bin, group_items, fix_point, check_stable, support_surface_ratio, check_loadbear=False):
        '''Atomically pack a binding group into bin; roll back all items in the group on failure.'''
        if any(not self._canAssignToBin(it, bin) for it in group_items):
            bin.unfitted_items.extend(group_items)
            return False

        snap = bin._snapshot()
        for it in group_items:
            if not self.pack2Bin(bin, it, fix_point, check_stable, support_surface_ratio, check_loadbear):
                bin._restore(snap)
                bin.unfitted_items.extend(group_items)
                return False
        return True


    def putOrder(self):
        '''Arrange the order of items '''
        r = []
        for i in self.bins:
            # open top container
            if i.put_type == 2:
                i.items.sort(key=lambda item: item.position[0], reverse=False)
                i.items.sort(key=lambda item: item.position[1], reverse=False)
                i.items.sort(key=lambda item: item.position[2], reverse=False)
            # general container
            elif i.put_type == 1:
                i.items.sort(key=lambda item: item.position[1], reverse=False)
                i.items.sort(key=lambda item: item.position[2], reverse=False)
                i.items.sort(key=lambda item: item.position[0], reverse=False)
            else :
                pass
        return


    def gravityCenter(self,bin):
        ''' 
        Deviation Of Cargo gravity distribution
        ''' 
        if not bin.items:
            return [0, 0, 0, 0]

        w = float(bin.width)
        h = float(bin.height)
        mid_x = w / 2.0
        mid_y = h / 2.0
        quadrants = [
            (0.0, mid_x, 0.0, mid_y),
            (mid_x, w, 0.0, mid_y),
            (0.0, mid_x, mid_y, h),
            (mid_x, w, mid_y, h),
        ]
        weights = [0.0, 0.0, 0.0, 0.0]

        for item in bin.items:
            item_weight = float(item.weight)
            if item_weight == 0.0:
                continue
            dim = item.getDimension()
            iw, ih = float(dim[0]), float(dim[1])
            item_area = iw * ih
            if item_area <= 0.0:
                continue
            x0 = float(item.position[0])
            y0 = float(item.position[1])
            x1 = x0 + iw
            y1 = y0 + ih
            for q_idx, (qx0, qx1, qy0, qy1) in enumerate(quadrants):
                ox = max(0.0, min(x1, qx1) - max(x0, qx0))
                oy = max(0.0, min(y1, qy1) - max(y0, qy0))
                if ox > 0.0 and oy > 0.0:
                    weights[q_idx] += (ox * oy / item_area) * item_weight

        total_weight = sum(weights)
        if total_weight == 0.0:
            return [0, 0, 0, 0]

        return [round(val / total_weight * 100, 2) for val in weights]


    def _sortItems(self, bigger_first):
        '''Sort items by priority level (asc), loadbear (desc), and volume.'''
        self.items.sort(
            key=lambda item: (
                item.level,
                -float(item.loadbear),
                -float(item.getVolume()) if bigger_first else float(item.getVolume()),
            )
        )


    def pack(self, bigger_first=False,distribute_items=True,fix_point=True,check_stable=True,support_surface_ratio=0.75,binding=[],number_of_decimals=DEFAULT_NUMBER_OF_DECIMALS, check_loadbear=False):
        '''pack master func '''
        self.unfit_items = []
        self._unbound_front = []
        self._binding_sets = []
        self._unbound_back = []
        self._binding_excess = []

        # set decimals
        for bin in self.bins:
            bin.formatNumbers(number_of_decimals)

        for item in self.items:
            item.formatNumbers(number_of_decimals)
        # add binding attribute
        self.binding = binding
        # Bin : sorted by volumn
        self.bins.sort(key=lambda bin: bin.getVolume(), reverse=bigger_first)
        # Item : sorted by level (asc) -> loadbear (desc) -> volume -> binding
        self._sortItems(bigger_first)
        # sorted by binding
        if binding != []:
            self.sortBinding(bigger_first=bigger_first)

        already_packed_ids = set()
        for idx, bin in enumerate(self.bins):
            bin_packed_ids = set()

            if binding != []:
                def _pack_single(it):
                    if distribute_items and id(it) in already_packed_ids:
                        return
                    if not self._canAssignToBin(it, bin):
                        if not distribute_items:
                            bin.unfitted_items.append(it)
                        return
                    if self.pack2Bin(bin, it, fix_point, check_stable, support_surface_ratio, check_loadbear):
                        bin_packed_ids.add(id(it))

                for item in self._unbound_front:
                    _pack_single(item)

                for group_set in self._binding_sets:
                    if distribute_items and any(id(it) in already_packed_ids for it in group_set):
                        continue
                    if self._packGroup(bin, group_set, fix_point, check_stable, support_surface_ratio, check_loadbear):
                        bin_packed_ids.update(id(it) for it in group_set)

                for item in self._unbound_back:
                    _pack_single(item)

                if self._binding_excess:
                    bin.unfitted_items.extend(self._binding_excess)
            else:
                for item in self.items:
                    if not self._canAssignToBin(item, bin):
                        if not distribute_items:
                            bin.unfitted_items.append(item)
                        continue
                    if self.pack2Bin(bin, item, fix_point, check_stable, support_surface_ratio, check_loadbear):
                        bin_packed_ids.add(id(item))

            # Deviation Of Cargo Gravity Center
            self.bins[idx].gravity = self.gravityCenter(bin)

            if distribute_items:
                already_packed_ids.update(bin_packed_ids)
                self.items = [it for it in self.items if id(it) not in bin_packed_ids]

        # put order of items
        self.putOrder()

        if self.items or self._binding_excess:
            seen_unfit = {id(it) for it in self.unfit_items}
            for it in self.items:
                if id(it) not in seen_unfit:
                    self.unfit_items.append(copy.deepcopy(it))
                    seen_unfit.add(id(it))
            self.items = []


    def findSmallestBin(
        self,
        partno='smallest_bin',
        max_weight=None,
        corner=0,
        put_type=1,
        bigger_first=True,
        fix_point=True,
        check_stable=True,
        support_surface_ratio=0.75,
        binding=[],
        number_of_decimals=DEFAULT_NUMBER_OF_DECIMALS,
        check_loadbear=False,
    ):
        '''Find the smallest bin that fits all items in self.items.'''
        if not self.items:
            raise ValueError('No items added to packer.')

        def _pack_copy(candidate_bin):
            trial_packer = Packer()
            trial_bin = Bin(
                candidate_bin.partno,
                (candidate_bin.width, candidate_bin.height, candidate_bin.depth),
                candidate_bin.max_weight,
                corner=candidate_bin.corner,
                put_type=candidate_bin.put_type,
            )
            for obs in candidate_bin.obstacles:
                trial_bin.obstacles.append(copy.deepcopy(obs))
            trial_packer.addBin(trial_bin)
            for it in self.items:
                trial_packer.addItem(copy.deepcopy(it))
            trial_packer.pack(
                bigger_first=bigger_first,
                distribute_items=True,
                fix_point=fix_point,
                check_stable=check_stable,
                support_surface_ratio=support_surface_ratio,
                binding=binding,
                number_of_decimals=number_of_decimals,
                check_loadbear=check_loadbear,
            )
            packed = trial_packer.bins[0]
            if len(packed.unfitted_items) == 0 and len(trial_packer.unfit_items) == 0:
                return packed
            return None

        if self.bins:
            candidates = sorted(
                self.bins,
                key=lambda b: float(b.width) * float(b.height) * float(b.depth),
            )
            for candidate in candidates:
                packed = _pack_copy(candidate)
                if packed is not None:
                    self.bins = [packed]
                    return packed
            return None

        if max_weight is None:
            max_weight = sum(float(it.weight) for it in self.items) + 1

        step = 10 ** (-number_of_decimals) if number_of_decimals > 0 else 1.0
        max_item_dim = max(
            max(float(it.width), float(it.height), float(it.depth))
            for it in self.items
        )
        total_vol = sum(
            float(it.width) * float(it.height) * float(it.depth)
            for it in self.items
        )
        lo_side = max(max_item_dim, total_vol ** (1.0 / 3.0))
        hi_side = sum(
            max(float(it.width), float(it.height), float(it.depth))
            for it in self.items
        ) + 2.0 * float(corner)
        if hi_side < lo_side:
            hi_side = lo_side

        def _to_units(val, round_up=False):
            q = val / step
            return int(math.ceil(q - 1e-9)) if round_up else int(math.floor(q + 1e-9))

        def _from_units(u):
            return set2Decimal(u * step, number_of_decimals)

        def _try_box(w_val, h_val, d_val):
            candidate = Bin(
                partno,
                (w_val, h_val, d_val),
                max_weight,
                corner=corner,
                put_type=put_type,
            )
            return _pack_copy(candidate)

        lo_u = max(1, _to_units(lo_side, round_up=False))
        hi_u = max(lo_u, _to_units(hi_side, round_up=True))

        best_bin = _try_box(_from_units(hi_u), _from_units(hi_u), _from_units(hi_u))
        if best_bin is None:
            return None

        l_u, r_u = lo_u, hi_u
        while l_u <= r_u:
            mid_u = (l_u + r_u) // 2
            side = _from_units(mid_u)
            res = _try_box(side, side, side)
            if res is not None:
                best_bin = res
                r_u = mid_u - 1
            else:
                l_u = mid_u + 1

        if best_bin.items:
            occ = [0.0, 0.0, 0.0]
            for it in best_bin.items:
                dim = it.getDimension()
                for ax in range(3):
                    occ[ax] = max(occ[ax], float(it.position[ax]) + float(dim[ax]))
            occ_dims = [_from_units(_to_units(v, round_up=True)) for v in occ]
            if all(float(v) > 0 for v in occ_dims):
                tight_res = _try_box(*occ_dims)
                if tight_res is not None and float(tight_res.getVolume()) <= float(best_bin.getVolume()):
                    best_bin = tight_res

        dims = [best_bin.width, best_bin.height, best_bin.depth]
        min_item_span = min(
            min(float(it.width), float(it.height), float(it.depth))
            for it in self.items
        )
        min_axis_bound = max(min_item_span, 2.0 * float(corner)) if float(corner) > 0 else min_item_span
        min_axis_u = max(1, _to_units(min_axis_bound, round_up=False))

        for ax in sorted(range(3), key=lambda k: float(dims[k]), reverse=True):
            l_u = min_axis_u
            r_u = _to_units(float(dims[ax]), round_up=False)
            while l_u <= r_u:
                mid_u = (l_u + r_u) // 2
                trial_dims = list(dims)
                trial_dims[ax] = _from_units(mid_u)
                res = _try_box(*trial_dims)
                if res is not None:
                    best_bin = res
                    dims[ax] = trial_dims[ax]
                    r_u = mid_u - 1
                else:
                    l_u = mid_u + 1

        self.bins = [best_bin]
        return best_bin



class Painter:

    def __init__(self,bins):
        ''' '''
        self.items = bins.items
        self.width = bins.width
        self.height = bins.height
        self.depth = bins.depth


    def _plotCube(self, ax, x, y, z, dx, dy, dz, color='red',mode=2,linewidth=1,text="",fontsize=15,alpha=0.5):
        """ Auxiliary function to plot a cube. code taken somewhere from the web.  """
        xx = [x, x, x+dx, x+dx, x]
        yy = [y, y+dy, y+dy, y, y]
        
        kwargs = {'alpha': 1, 'color': color,'linewidth':linewidth }
        if mode == 1 :
            ax.plot3D(xx, yy, [z]*5, **kwargs)
            ax.plot3D(xx, yy, [z+dz]*5, **kwargs)
            ax.plot3D([x, x], [y, y], [z, z+dz], **kwargs)
            ax.plot3D([x, x], [y+dy, y+dy], [z, z+dz], **kwargs)
            ax.plot3D([x+dx, x+dx], [y+dy, y+dy], [z, z+dz], **kwargs)
            ax.plot3D([x+dx, x+dx], [y, y], [z, z+dz], **kwargs)
        else :
            p = Rectangle((x,y),dx,dy,fc=color,ec='black',alpha = alpha)
            p2 = Rectangle((x,y),dx,dy,fc=color,ec='black',alpha = alpha)
            p3 = Rectangle((y,z),dy,dz,fc=color,ec='black',alpha = alpha)
            p4 = Rectangle((y,z),dy,dz,fc=color,ec='black',alpha = alpha)
            p5 = Rectangle((x,z),dx,dz,fc=color,ec='black',alpha = alpha)
            p6 = Rectangle((x,z),dx,dz,fc=color,ec='black',alpha = alpha)
            ax.add_patch(p)
            ax.add_patch(p2)
            ax.add_patch(p3)
            ax.add_patch(p4)
            ax.add_patch(p5)
            ax.add_patch(p6)
            
            if text != "":
                ax.text( (x+ dx/2), (y+ dy/2), (z+ dz/2), str(text),color='black', fontsize=fontsize, ha='center', va='center')

            art3d.pathpatch_2d_to_3d(p, z=z, zdir="z")
            art3d.pathpatch_2d_to_3d(p2, z=z+dz, zdir="z")
            art3d.pathpatch_2d_to_3d(p3, z=x, zdir="x")
            art3d.pathpatch_2d_to_3d(p4, z=x + dx, zdir="x")
            art3d.pathpatch_2d_to_3d(p5, z=y, zdir="y")
            art3d.pathpatch_2d_to_3d(p6, z=y + dy, zdir="y")


    def _plotCylinder(self, ax, x, y, z, dx, dy, dz, color='red',mode=2,text="",fontsize=10,alpha=0.2):
        """ Auxiliary function to plot a Cylinder  """
        # plot the two circles above and below the cylinder
        p = Circle((x+dx/2,y+dy/2),radius=dx/2,color=color,alpha=0.5)
        p2 = Circle((x+dx/2,y+dy/2),radius=dx/2,color=color,alpha=0.5)
        ax.add_patch(p)
        ax.add_patch(p2)
        art3d.pathpatch_2d_to_3d(p, z=z, zdir="z")
        art3d.pathpatch_2d_to_3d(p2, z=z+dz, zdir="z")
        # plot a circle in the middle of the cylinder
        center_z = np.linspace(0, dz, 10)
        theta = np.linspace(0, 2*np.pi, 10)
        theta_grid, z_grid=np.meshgrid(theta, center_z)
        x_grid = dx / 2 * np.cos(theta_grid) + x + dx / 2
        y_grid = dy / 2 * np.sin(theta_grid) + y + dy / 2
        z_grid = z_grid + z
        ax.plot_surface(x_grid, y_grid, z_grid,shade=False,fc=color,alpha=alpha,color=color)
        if text != "" :
            ax.text( (x+ dx/2), (y+ dy/2), (z+ dz/2), str(text),color='black', fontsize=fontsize, ha='center', va='center')

    def plotBoxAndItems(self,title="",alpha=0.2,write_num=False,fontsize=10):
        """ side effective. Plot the Bin and the items it contains. """
        fig = plt.figure()
        axGlob = plt.axes(projection='3d')
        
        # plot bin 
        self._plotCube(axGlob,0, 0, 0, float(self.width), float(self.height), float(self.depth),color='black',mode=1,linewidth=2,text="")

        counter = 0
        # fit rotation type
        for item in self.items:
            rt = item.rotation_type  
            x,y,z = item.position
            [w,h,d] = item.getDimension()
            color = item.color
            text= item.partno if write_num else ""

            if item.typeof == 'cube':
                 # plot item of cube
                self._plotCube(axGlob, float(x), float(y), float(z), float(w),float(h),float(d),color=color,mode=2,text=text,fontsize=fontsize,alpha=alpha)
            elif item.typeof == 'cylinder':
                # plot item of cylinder
                self._plotCylinder(axGlob, float(x), float(y), float(z), float(w),float(h),float(d),color=color,mode=2,text=text,fontsize=fontsize,alpha=alpha)
            
            counter = counter + 1  

        
        plt.title(title)
        self.setAxesEqual(axGlob)
        return plt


    def setAxesEqual(self,ax):
        '''Make axes of 3D plot have equal scale so that spheres appear as spheres,
        cubes as cubes, etc..  This is one possible solution to Matplotlib's
        ax.set_aspect('equal') and ax.axis('equal') not working for 3D.

        Input
        ax: a matplotlib axis, e.g., as output from plt.gca().'''
        x_limits = ax.get_xlim3d()
        y_limits = ax.get_ylim3d()
        z_limits = ax.get_zlim3d()

        x_range = abs(x_limits[1] - x_limits[0])
        x_middle = np.mean(x_limits)
        y_range = abs(y_limits[1] - y_limits[0])
        y_middle = np.mean(y_limits)
        z_range = abs(z_limits[1] - z_limits[0])
        z_middle = np.mean(z_limits)

        # The plot bounding box is a sphere in the sense of the infinity
        # norm, hence I call half the max range the plot radius.
        plot_radius = 0.5 * max([x_range, y_range, z_range])

        ax.set_xlim3d([x_middle - plot_radius, x_middle + plot_radius])
        ax.set_ylim3d([y_middle - plot_radius, y_middle + plot_radius])
        ax.set_zlim3d([z_middle - plot_radius, z_middle + plot_radius])


    @staticmethod
    def _cubeWireframe(x, y, z, dx, dy, dz):
        xs = [x, x+dx, x+dx, x, x, None, x, x+dx, x+dx, x, x, None,
              x, x, None, x+dx, x+dx, None, x+dx, x+dx, None, x, x]
        ys = [y, y, y+dy, y+dy, y, None, y, y, y+dy, y+dy, y, None,
              y, y, None, y, y, None, y+dy, y+dy, None, y+dy, y+dy]
        zs = [z, z, z, z, z, None, z+dz, z+dz, z+dz, z+dz, z+dz, None,
              z, z+dz, None, z, z+dz, None, z, z+dz, None, z, z+dz]
        return xs, ys, zs


    @staticmethod
    def _cubeMeshData(x, y, z, dx, dy, dz):
        vx = [x, x+dx, x+dx, x, x, x+dx, x+dx, x]
        vy = [y, y, y+dy, y+dy, y, y, y+dy, y+dy]
        vz = [z, z, z, z, z+dz, z+dz, z+dz, z+dz]
        ti = [7, 0, 0, 0, 4, 4, 6, 6, 4, 0, 3, 2]
        tj = [3, 4, 1, 2, 5, 6, 5, 2, 0, 1, 6, 3]
        tk = [0, 7, 2, 3, 6, 7, 1, 1, 5, 5, 7, 6]
        return vx, vy, vz, ti, tj, tk


    @staticmethod
    def _cylinderMeshData(x, y, z, dx, dy, dz, segments=24):
        cx = x + dx / 2.0
        cy = y + dy / 2.0
        rx = dx / 2.0
        ry = dy / 2.0
        angles = np.linspace(0, 2 * np.pi, segments, endpoint=False)
        cos_a = np.cos(angles)
        sin_a = np.sin(angles)

        vx = list(cx + rx * cos_a) + list(cx + rx * cos_a) + [cx, cx]
        vy = list(cy + ry * sin_a) + list(cy + ry * sin_a) + [cy, cy]
        vz = [z] * segments + [z + dz] * segments + [z, z + dz]

        bot_center = 2 * segments
        top_center = 2 * segments + 1
        ti, tj, tk = [], [], []
        for s in range(segments):
            s_next = (s + 1) % segments
            b0, b1 = s, s_next
            t0, t1 = segments + s, segments + s_next
            # Side wall
            ti.extend([b0, b1])
            tj.extend([b1, t1])
            tk.extend([t0, t0])
            # Bottom cap
            ti.append(bot_center)
            tj.append(b1)
            tk.append(b0)
            # Top cap
            ti.append(top_center)
            tj.append(t0)
            tk.append(t1)
        return vx, vy, vz, ti, tj, tk


    def plotBoxAndItemsPlotly(self, title="", alpha=0.5, write_num=False, output_html=None):
        '''Render an interactive 3D visualization of the bin and items using Plotly.'''
        try:
            import plotly.graph_objects as go
        except ImportError as exc:
            raise ImportError(
                'plotly is required for plotBoxAndItemsPlotly(). Install it with: pip install plotly'
            ) from exc

        traces = []
        bx, by, bz = self._cubeWireframe(0.0, 0.0, 0.0, float(self.width), float(self.height), float(self.depth))
        traces.append(go.Scatter3d(
            x=bx,
            y=by,
            z=bz,
            mode='lines',
            line=dict(color='black', width=3),
            name='Bin',
            hoverinfo='name',
        ))

        label_x, label_y, label_z, label_text = [], [], [], []
        for item in self.items:
            x, y, z = [float(v) for v in item.position]
            w, h, d = [float(v) for v in item.getDimension()]
            hover_text = (
                f"{item.partno} ({item.name})<br>"
                f"WHD: {w} x {h} x {d}<br>"
                f"Pos: ({x}, {y}, {z})<br>"
                f"Weight: {float(item.weight)}"
            )
            if item.typeof == 'cylinder':
                vx, vy, vz, ti, tj, tk = self._cylinderMeshData(x, y, z, w, h, d)
            else:
                vx, vy, vz, ti, tj, tk = self._cubeMeshData(x, y, z, w, h, d)

            traces.append(go.Mesh3d(
                x=vx,
                y=vy,
                z=vz,
                i=ti,
                j=tj,
                k=tk,
                color=item.color,
                opacity=alpha,
                name=str(item.partno),
                showlegend=True,
                flatshading=True,
                hoverinfo='text',
                text=hover_text,
            ))

            if item.typeof == 'cube':
                ex, ey, ez = self._cubeWireframe(x, y, z, w, h, d)
                traces.append(go.Scatter3d(
                    x=ex,
                    y=ey,
                    z=ez,
                    mode='lines',
                    line=dict(color='black', width=1),
                    showlegend=False,
                    hoverinfo='skip',
                ))

            if write_num:
                label_x.append(x + w / 2.0)
                label_y.append(y + h / 2.0)
                label_z.append(z + d / 2.0)
                label_text.append(str(item.partno))

        if write_num and label_text:
            traces.append(go.Scatter3d(
                x=label_x,
                y=label_y,
                z=label_z,
                mode='text',
                text=label_text,
                showlegend=False,
                hoverinfo='skip',
            ))

        fig = go.Figure(data=traces)
        fig.update_layout(
            title=title,
            scene=dict(
                aspectmode='data',
                xaxis_title='Width (X)',
                yaxis_title='Height (Y)',
                zaxis_title='Depth (Z)',
            ),
        )
        if output_html:
            fig.write_html(output_html, include_plotlyjs='cdn')
        return fig



import os, flask, json, random
from py3dbp import Packer, Bin, Item, __version__
from flask_cors import cross_origin

# init flask
app = flask.Flask(__name__)

# load data
_DATA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'widadvance.json')
with open(_DATA_PATH, encoding='utf-8') as f:
    alldata = json.load(f)

# a simple page that says hello
@app.route('/')
@cross_origin()
def hello():

    hello_world = f'''
    welcome to 3D packing prob API_{__version__} <br>
    <br>
    <br>
    update {__version__}  : <br>

    Added stability rule, decimal support, stackable, obstacles, cumulative loadbear, assigned_bin, and findSmallestBin.<br>


    '''
    return hello_world


# get all item and box information
@app.route("/getAllData", methods=["POST","GET"])
@cross_origin()
def getAllItemAndBoxAPI():
    ''' get all item and box information '''
    if flask.request.method == "POST":
        alldata["Success"] = True
        return flask.jsonify(alldata)
    else :
        return {"Success": False,"Reason":"can't use GET"}


# cal packing 
@app.route("/calPacking", methods=["POST"])
@cross_origin()
def mkResultAPI():
    '''
    '''
    res = {"Success": False}
    if flask.request.method == "POST":
        q = flask.request.get_json(force=True, silent=True)
        if q is None and flask.request.data:
            try:
                q = json.loads(flask.request.data.decode('utf-8'))
            except (ValueError, UnicodeDecodeError):
                q = None
        if not isinstance(q, dict):
            res['Reason'] = 'invalid json'
            return res

        if 'box' in q and 'item' in q:
            try:
                packer, box, binding = getBoxAndItem(q)
            except Exception:
                res["Reason"] = "input data err"
                return res
            try:
                # calculate packing
                packer.pack(
                    bigger_first=q.get('bigger_first', True),
                    distribute_items=q.get('distribute_items', False),
                    fix_point=q.get('fix_point', True),
                    check_stable=q.get('check_stable', True),
                    support_surface_ratio=q.get('support_surface_ratio', 0.75),
                    binding=binding,
                    number_of_decimals=q.get('number_of_decimals', 0),
                    check_loadbear=q.get('check_loadbear', False),
                )
                box = packer.bins[0]
                # make box dict
                box_r = makeDictBox(box)
                # make item dict
                fitItem, unfitItem = [], []
                for item in box.items:
                    fitItem.append(makeDictItem(item, fitted=True))

                for item in box.unfitted_items:
                    unfitItem.append(makeDictItem(item, fitted=False))

                # make response
                res["Success"] = True
                res["data"] = {
                    "box": box_r,
                    "fitItem": fitItem,
                    "unfitItem": unfitItem,
                }
                return res
            except Exception:
                res['Reason'] = 'cal packing err'
                return res
        else:
            res['Reason'] = 'box or item not in input data'
            return res
    else:
        res['Reason'] = 'method not POST'
        return res


def makeDictBox(box):
    bw, bh, bd = float(box.width), float(box.height), float(box.depth)
    position = [bw / 2.0, bh / 2.0, bd / 2.0]
    r = {
        "partNumber": box.partno,
        "position": position,
        "WHD": [bw, bh, bd],
        "weight": float(box.max_weight),
        "gravity": box.gravity,
    }
    return [r]


def makeDictItem(item, fitted=True):
    '''Convert packed or unfitted item to API response dictionary.'''
    dim = [float(v) for v in item.getDimension()]
    if fitted:
        origin = [float(item.position[0]), float(item.position[1]), float(item.position[2])]
        pos = [origin[0] + dim[0] / 2.0, origin[1] + dim[1] / 2.0, origin[2] + dim[2] / 2.0]
    else:
        origin = [0.0, 0.0, 0.0]
        pos = [0.0, 0.0, 0.0]

    return {
        "partNumber": item.partno,
        "name": item.name,
        "type": item.typeof,
        "color": item.color,
        "position": pos,
        "originPosition": origin,
        "rotationType": item.rotation_type,
        "WHD": dim,
        "weight": float(item.weight),
    }


def getBoxAndItem(data):
    ''' '''
    # init packer
    packer = Packer()
    # get bin data
    box_data = data["box"][0]
    open_top = box_data.get('openTop', [1])
    if isinstance(open_top, (list, tuple)):
        put_type = open_top[0] if len(open_top) > 0 else 1
    else:
        put_type = open_top
    box = Bin(
        partno=box_data['name'],
        WHD=box_data['WHD'],
        max_weight=box_data['weight'],
        corner=box_data.get('corner', box_data.get('coner', 0)),
        put_type=put_type,
    )
    packer.addBin(box)
    # get item data
    item_data = data["item"]
    for i in item_data:
        for j in range(i['count']):
            packer.addItem(Item(
                partno=i['name'] + '-{}'.format(str(j + 1)),
                name=i['name'],
                typeof='cylinder' if i['type'] in (2, 'cylinder') else 'cube',
                WHD=i['WHD'],
                weight=i['weight'],
                level=i['level'],
                loadbear=i['loadbear'],
                updown=bool(i['updown']),
                color=randColor(i['color']),
                stackable=bool(i.get('stackable', True)),
                assigned_bin=i.get('assigned_bin', None),
            ))
    binding_data = data.get('binding', [])
    binding = []
    if len(binding_data) != 0:
        for i in binding_data:
            binding.append(tuple(i))

    return packer, box, binding


def randColor(s):
    ''' '''
    random.seed(s)
    color = "#"+''.join([random.choice('0123456789ABCDEF') for j in range(6)])

    return color



if __name__ == "__main__":
    '''
    1. get all item
    2. return choose item
    3. return result
    '''

    # start the web server
    print("* Starting web service...")
    app.run(host = '0.0.0.0',port = 5050,debug=True)
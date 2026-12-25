# SPDX-License-Identifier: CC0-1.0
"""make_register.py: rebuilds the Ice Vessels design register (catalogue/sheets, catalogue/views,
catalogue/README.md, catalogue/index.csv and catalogue/products.csv) from the sorting record, the design catalogue
and the design folders.

Run:  python3 -I -B make_register.py [--no-cache]   (about 15 min cold, 1 min with the cache)
The inputs (the design folders with their pictures, ice models and relief data, the sorting record, the design
catalogue) are not in this pack. Put them in a folder, set ICE_PF to it, and set any other ICE_* variable in the
settings below that differs. Everything it writes goes into this pack's catalogue/ folder, or the folder ICE_OUT names.
Needs numpy and Pillow, and the helper modules beside it (reg_render.py, reg_field.py, reg_outline.py,
reg_designs.py, reg_products.py). With numba installed the grey views take seconds a design instead of half a minute.
"""
import csv
import glob
import hashlib
import io
import json
import math
import os
import re
import shutil
import sys
import tempfile
import time
import zipfile
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

# ---------------------------------------------------------------- settings (inputs and outputs)
PACK = os.path.join(HERE, '..', '..')                                     # this pack
PF = os.path.join(os.environ.get('ICE_PF', 'designs'), '')                # the design folders (read only)
ROWS = os.environ.get('ICE_ROWS', PF + 'design_rows.json')                # the sorting record, one row per design or group of versions
CAT = os.environ.get('ICE_CAT', PF + 'catalogue.json')                    # the design catalogue (15 Nov 2026)
SOURCES = os.path.join(os.environ.get('ICE_CAT_SOURCES', PF + 'catalogue-sources'), '')  # g1..g9 catalogue sources (pictures, ice models)
WHERE = os.environ.get('ICE_WHERE', PF + 'where.json')                    # where each later version's pictures and model are, by design and version
INVENTORY = os.environ.get('ICE_INVENTORY', PF + 'inventory.tsv')         # size<TAB>date<TAB>path of every file in ICE_PF; make it with one listing:
                                                                          # find . -type f -printf '%s\t%TY-%Tm-%Td\t%P\n' > inventory.tsv
PRINT_FILES = os.environ.get('ICE_PRINT_FILES', PF + 'print-files.csv')   # pack paths of the print files, by design number
GEO_LAND = os.environ.get('ICE_GEO_LAND', PF + 'ne_110m_land.geojson')    # Natural Earth 110 m land (public domain), for design 10:
                                                                          # raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_110m_land.geojson
RELIEF = os.path.join(os.environ.get('ICE_RELIEF', PF + 'relief-data'), '')  # shape data of the concept designs, one file a version, named
                                                                          # <design>~<version> and __egg.npy or __ball.npy (a relief grid, see reg_field.py) or .stl
PROFILE = os.environ.get('ICE_PROFILE', PF + 'egg_profile.json')  # outline of the plain egg
OUT = os.path.join(os.environ.get('ICE_OUT', os.path.join(PACK, 'catalogue')), '')  # what this script writes (its sheets/ and views/ are made afresh)
CACHE = os.path.join(os.environ.get('ICE_CACHE', os.path.join(tempfile.gettempdir(), 'ice-register-cache')), '')  # matte views, reused when nothing changed
PUBLISHED = os.environ.get('ICE_PUBLISHED', '')                          # release day: '24 Dec 2026 at https://...'
ARCHIVE = os.environ.get('ICE_ARCHIVE', '')                              # the archive's DOI link, once it has its copy
SNAPSHOT = os.environ.get('ICE_SNAPSHOT', '')                            # the web archive's link, once saved
PRINT_OUT = os.environ.get('ICE_PRINT_FILES_OUT') == '1'                 # 1 once the print files are in the pack too
FOOTER = ('CC0 1.0: free for anyone to copy, make, change and sell. No patents or registrations: see PLEDGE.md.'
          + (f' Published {PUBLISHED}.' if PUBLISHED else ''))
FRONT = '[see the front page](../README.md#dates-and-copies)'   # until the archive and the web archive have their copies
PLEDGE = '../../../PLEDGE.md'     # where the pledge is, seen from the front page (the repository's top folder)
MATTE_PX = 880                  # long side of the matte views
SIDES_SCALE = 3.9               # px per mm of the picture that shows every side of another version
JPEG_MAX = 1000                 # long side of render pictures
SPDX = '<!-- SPDX-License-Identifier: CC0-1.0 -->'
THUMB = 240                     # px, the small pictures of the index
WORKERS = min(4, os.cpu_count() or 1)

import reg_designs as RD        # noqa: E402
import reg_products as RP       # noqa: E402

STAGES = ['Idea', 'Further development', 'Design final', 'CAD insert file created', 'Printed', 'Mould poured', 'Ice made', 'Filled']
STAGE_RANK = {'idea': 0, 'rendered': 1, 'CAD': 2, 'printed': 3, 'made': 4}
VIEW_FIG = {'Front': 1, 'Back': 2, 'Seam side': 3, 'Top': 5, 'Quarter': 7}
CLOSE = {'Close view', 'Close-up', 'Tip close-up', 'Lid close-up', 'One rose', 'Wordmark close-up', 'Seal', 'B close-up', 'Eye'}
RENDER_VIEWS = set(VIEW_FIG) | CLOSE | {'Turned', 'Belly', 'Top rows', 'Upper rows', 'B whole', 'E whole', 'Whole egg', 'B front', 'E front',
                                        'From above', 'From low', 'Tip from the back', 'Clear ice', 'Clear, from above', 'Drinking height',
                                        'Standing', 'Side', 'Bubbles', 'B upper rows', 'Plug end', 'Closed', 'Open halves', 'Section',
                                        'Front, B cut in', 'Back, A raised', 'Small text, B', 'Zone 12 lettering', 'Zone 24 lettering', 'Banner',
                                        'One half', 'All round', 'Lines unrolled', 'Unrolled'}
FLAT = {'One half', 'All round', 'Lines unrolled', 'Unrolled'}
FIG_NAMES = {1: 'Front', 2: 'Back', 3: 'Left side', 4: 'Right side', 5: 'Top', 6: 'Bottom', 7: 'Perspective', 8: 'Cut through the middle', 9: 'Detail'}


def stage_word(idx, has_pic):
    if idx is None:
        return 'rendered' if has_pic else 'idea'
    if isinstance(idx, str):
        return idx
    if idx <= 1:
        return 'rendered' if has_pic else 'idea'
    if idx <= 3:
        return 'CAD'
    if idx <= 5:
        return 'printed'
    return 'made'


def fmt_date(d):
    if not d:
        return 'date not recorded'
    t = time.strptime(d, '%Y-%m-%d')
    return time.strftime('%a %d %b %Y', t).replace(' 0', ' ')


def slug(s):
    s = s.lower().replace("'", '')
    s = re.sub(r'[^a-z0-9]+', '-', s)
    return s.strip('-')


# ---------------------------------------------------------------- inputs
def shape_file(no, vid):
    """the relief data or model of one version, if there is one"""
    stem = RELIEF + no + '~' + re.sub(r'[^A-Za-z0-9.-]+', '-', vid)
    return next((stem + e for e in ('__egg.npy', '__ball.npy', '.stl') if os.path.exists(stem + e)), None)


def load_inventory():
    inv = {}
    for line in open(INVENTORY, encoding='utf-8'):
        p = line.rstrip('\n').split('\t')
        if len(p) >= 3:
            inv[p[2]] = (p[0], p[1])
    return inv


def load_sources():
    allv = {}
    for f in sorted(glob.glob(SOURCES + 'g*.json')):
        g = json.load(open(f, encoding='utf-8'))
        for d in g['designs']:
            for v in d['versions']:
                allv[v['version_id']] = v
    return allv


def concept_pics(inv, folder):
    """Views in <folder>/views/ named <key>_<view>.png|jpg -> [(view, path)], plus the flat artwork."""
    out = {}
    if folder.endswith('_*'):
        hits = sorted({p.split('/views/')[0] for p in inv if p.startswith(folder[:-1]) and '/views/' in p})
        assert len(hits) == 1, (folder, hits)
        folder = hits[0]
    pre = folder.rstrip('/') + '/views/'
    for p in inv:
        if not p.startswith(pre):
            continue
        m = re.search(r'_(front|back|quarter|seam_side|seam|top)(_2x)?\.(png|jpg)$', p)
        if not m:
            continue
        view = {'front': 'Front', 'back': 'Back', 'quarter': 'Quarter', 'seam_side': 'Seam side', 'seam': 'Seam side', 'top': 'Top'}[m.group(1)]
        if m.group(2):
            if view == 'Front':
                out['Close view'] = p
            continue
        if view not in out or p.endswith('.jpg'):
            out[view] = p
    pics = [(k, PF + out[k]) for k in ('Front', 'Back', 'Seam side', 'Top', 'Quarter', 'Close view') if k in out]
    flat = [p for p in inv if p.startswith(folder.rstrip('/') + '/') and p.endswith('_unwrap.png') and p.count('/') == folder.rstrip('/').count('/') + 1]
    return pics, (PF + flat[0] if flat else None)


def build_designs():
    rows = json.load(open(ROWS, encoding='utf-8'))
    cat = json.load(open(CAT, encoding='utf-8'))
    allv = load_sources()
    inv = load_inventory()
    where = json.load(open(WHERE, encoding='utf-8'))
    in_rows = [r for r in rows if r['lst'] == 'In']
    numbers = []
    for r in in_rows:
        no = RD.MERGE_ROWS.get(r['no'], r['no'])
        if no not in numbers:
            numbers.append(no)
    catd = {d['id']: d for d in cat['designs']}
    designs = []
    for no in numbers:
        rws = [r for r in in_rows if r['no'] == no]
        kind = rws[0]['kind']
        name = RD.NAMES.get(no) or re.sub(r'\s*\(.*\)$', '', rws[0]['name'])
        vers = []
        if no in catd:
            for cv in catd[no]['versions'] or []:
                sv = allv[cv['id']]
                cv = dict(cv, id=where.get('ids', {}).get(cv['id'], cv['id']))      # the name used on the sheet
                if no in RD.IN_ONLY and cv['id'] not in RD.IN_ONLY[no]:
                    continue
                model = sv.get('ice_model')
                if isinstance(model, dict):
                    model = None
                if cv['id'] in where['models']:
                    model = where['models'][cv['id']]
                    model = model if model == 'SPHERE65' else PF + model
                elif model and not os.path.exists(model.split('::')[0]):
                    model = None
                pics = []
                for p in sv.get('pictures_final') or []:
                    src = p['src']
                    if p['view'] not in RENDER_VIEWS or any(h in src for h in where['photo_hints']):
                        continue
                    if not os.path.exists(src.split('::')[0]):
                        continue
                    box = p.get('box')
                    pics.append((p['view'], src + ('::' + ','.join(str(int(b)) for b in box) if box else '')))
                vid = next((v for k, v in RD.ID_PREFIX_RENAME.items() if cv['id'].startswith(k)), cv['id'])
                vers.append(dict(id=vid, label=RD.VTEXT.get(cv['id'], sv['label']).strip(), date=sv.get('date_made') or cv.get('date'),
                                 first=(sv.get('stage_dates') or {}).get('0'), stage=sv.get('stage'), pics=pics, model=model,
                                 kind=kind))
            # check the versions against the record's own count
            exp = sum(r['nver'] for r in rws if r['nver'])
            assert len(vers) == exp, (no, len(vers), exp)
        for a in RD.ADDED.get(no, []):
            key = no + '~' + a['id']
            pics = [(vw, PF + p) for vw, p in where['pics'].get(key, [])]
            vers.append(dict(id=a['id'], label=a['label'], date=a['date'], first=a['date'], stage=a['stage'], pics=pics,
                             model=PF + where['models'][key] if key in where['models'] else None, kind=kind, main=a.get('main')))
        if no in RD.EXTRA:
            for e in RD.EXTRA[no]:
                pics, flat, key = [], None, no + '~' + e['id']
                for folder in where['dirs'].get(key, []):
                    pics, flat = concept_pics(inv, folder)
                pics += [(vw, PF + p) for vw, p in where['pics'].get(key, [])]
                vers.append(dict(id=e['id'], label=e['label'], date=e['date'], first=e['date'], stage=e.get('stage'), pics=pics, model=None,
                                 kind=e.get('kind', kind), flat=flat))
        assert vers, no
        for v in vers:
            v['cad'] = bool(v['model'])          # a finished ice model, not concept data
            v['model'] = v['model'] or shape_file(no, v['id'])
            v['how'] = ('matte view from the ice model' if v['cad'] else 'matte view from a model rebuilt from the written specification'
                        if (no, v['id']) in RD.REBUILT else 'matte view from the relief data' if (v['model'] or '').endswith('.npy') else 'matte view from the ice model')
        designs.append(dict(no=no, name=name, kind=kind, versions=vers, group=rws[0]['group']))
    return designs, cat


def pick_main(d):
    vs = d['versions']
    if d['no'] in RD.MAIN:
        return [v for v in vs if v['id'] == RD.MAIN[d['no']]][0]
    flagged = [v for v in vs if v.get('main')]
    if flagged:
        return flagged[0]
    def key(v):
        st = v['stage'] if isinstance(v['stage'], int) else 0
        return (st, 1 if v['cad'] else 0, len(v['pics']), v['date'] or '')
    return max(vs, key=key)


# ---------------------------------------------------------------- pictures
def open_picture(spec):
    box = None
    m = re.search(r'::(\d+),(\d+),(\d+),(\d+)$', spec)
    if m:
        box = tuple(int(x) for x in m.groups())
        spec = spec[:m.start()]
    from PIL import Image
    if '::' in spec:
        z, member = spec.split('::', 1)
        im = Image.open(io.BytesIO(zipfile.ZipFile(z).read(member)))
    else:
        im = Image.open(spec)
    try:
        ex = im.getexif()
        if ex.get(271) or ex.get(272):
            return None            # a camera photo: photos go through their own cleaning step, not here
    except Exception:
        pass
    im = im.convert('RGB')
    if box:
        im = im.crop(box)
    return im


def crop_object(im):
    import numpy as np
    a = np.asarray(im).astype(np.int16)
    border = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    bg = np.median(border, 0)
    mask = np.abs(a - bg).max(2) > 28
    if mask.sum() < 50:
        return im
    ys, xs = np.nonzero(mask)
    y0, y1 = np.percentile(ys, [0.05, 99.95]).astype(int)
    x0, x1 = np.percentile(xs, [0.05, 99.95]).astype(int)
    m = int(max(y1 - y0, x1 - x0) * 0.04) + 4
    return im.crop((max(0, x0 - m), max(0, y0 - m), min(im.width, x1 + m + 1), min(im.height, y1 + m + 1)))


def strip_top_caption(im):
    """Cut the working caption line off the top of a flat-artwork picture.
    Dark plots: keep from the first mostly dark row. Light plots: cut below the first line of text at the top."""
    import numpy as np
    g = np.asarray(im.convert('L'), dtype=np.float32)
    h = g.shape[0]
    top = int(h * 0.15)
    dark = np.where((g < 90).mean(axis=1) > 0.5)[0]
    if len(dark) and 0 < dark[0] < top:
        return im.crop((0, int(dark[0]), im.width, h))
    ink = (g[:top] < 128).mean(axis=1)
    text = np.where(ink > 0.01)[0]
    if len(text) and text[0] < top * 0.6:
        low = ink < 0.01
        gaps = [j for j in range(int(text[0]), top - 3) if low[j] and low[j + 1] and low[j + 2]]
        if gaps:
            cut = int(gaps[0] + 3)
            if cut <= h * 0.1:
                return im.crop((0, cut, im.width, h))
    return im


def seam_note(im):
    """what to add to the caption when the thin red line of the mould seam runs through a render"""
    import numpy as np
    a = np.asarray(im).astype(np.int16)
    red = (a[..., 0] - np.maximum(a[..., 1], a[..., 2]) > 40).mean()
    return ' (the thin red line is the mould seam, not part of the design)' if 0.001 < red < 0.015 else ''


def save_jpeg(spec, out, max_side=JPEG_MAX, crop=True, strip_caption=False):
    """saves the picture and returns what to add to its caption, or None if the picture was left out"""
    from PIL import Image
    im = open_picture(spec)
    if im is None:
        return None
    if strip_caption:
        im = strip_top_caption(im)
    if crop:
        im = crop_object(im)
    note = seam_note(im)
    if max(im.size) > max_side:
        k = max_side / max(im.size)
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    from reg_render import save
    save(im, out)
    return note


# ---------------------------------------------------------------- matte views (run in worker processes)
def _model_key(spec, what, turn=None):
    st = os.stat(spec.split('::')[0]) if spec != 'SPHERE65' else None
    h = hashlib.md5(repr((os.path.basename(spec), st.st_size if st else 0, st.st_mtime if st else 0, what, MATTE_PX, SIDES_SCALE, 'v4') + ((turn,) if turn else ())).encode()).hexdigest()
    return h[:16]


def load_shape(spec, small=False, turn=None):
    """(triangles standing on z = 0, size in mm, True if every face is wound outwards); turn: see FRONT in reg_designs.py"""
    import numpy as np
    import reg_render as R
    if spec == 'SPHERE65':
        return R.prepare(R.sphere_mesh()), (65.0, 65.0, 65.0), False
    if spec.endswith('.npy'):
        import reg_field
        tris = reg_field.mesh(spec, PROFILE, *((700, 1200) if small else (900, 1500)))
        lo, hi = R._bounds(tris)
        return tris, tuple(float(x) for x in hi - lo), True
    tris = R.load_stl(spec)
    if turn:
        front, up = (np.array(a, float) / np.linalg.norm(a) for a in turn)
        tris = tris @ np.stack([np.cross(up, front), -front, up]).T
    lo, hi = R._bounds(tris)
    return R.prepare(tris, max_tris=450000), tuple(float(x) for x in hi - lo), False


def render_job(job):
    """what: 'all' = Figs 1 to 9, 'cut' = Fig. 8 only, 'sides' = every side in one picture"""
    import reg_render as R
    spec, what, hollow, key, turn = job
    outd = CACHE + key + '/'
    if os.path.exists(outd + 'captions.json'):
        return key, 'cached', 0.0
    os.makedirs(outd, exist_ok=True)
    t0 = time.time()
    tris, span, outwards = load_shape(spec, small=what == 'sides', turn=turn)
    if what == 'sides':
        done = R.render_sides(tris, SIDES_SCALE, outd + 'sides.jpg', cull=outwards)
    else:
        figs = (8,) if what == 'cut' else tuple(range(1, 10))
        done = R.render_set(tris, MATTE_PX / (max(span) + 12.0), {f: outd + f'fig-{f}.jpg' for f in figs}, hollow=hollow, figs=figs, cull=outwards)
    json.dump({**{str(k): v for k, v in done.items()}, 'span': span}, open(outd + 'captions.json', 'w'))
    return key, 'rendered', time.time() - t0


def ball_hollow(centre=32.5):
    """the 45 mm hollow of a 65 mm ball with a 10 mm wall, its middle at this height"""
    zs = [centre - 22.5 * math.cos(math.pi * i / 720) for i in range(721)]
    return {'z': zs, 'r': [math.sqrt(max(0.0, 22.5 ** 2 - (z - centre) ** 2)) for z in zs]}


def egg_hollow(wall=10.0, model=None):
    """the hollow of an egg: its plain outline moved in by the wall, on a flat floor. A design drawn on an outline of its own
    (a .json beside its relief data, see reg_field.py) uses that one."""
    import numpy as np
    own = (model or '')[:-4] + '.json' if (model or '').endswith('.npy') else ''
    with open(own if own and os.path.exists(own) else PROFILE, encoding='utf-8') as f:
        p = json.load(f)
    z, r = np.array(p['z'], float), np.array(p['r'], float)
    dz, dr = np.gradient(z), np.gradient(r)
    n = np.hypot(dz, dr)
    zi, ri = z + wall * dr / n, r - wall * dz / n
    k = (zi > wall) & (ri >= 0)
    return {'z': [wall] + zi[k].tolist(), 'r': [float(np.interp(wall, zi, ri))] + ri[k].tolist()}


# ---------------------------------------------------------------- the build
SIDES = {1: 'front', 2: 'back', 3: 'left side', 4: 'right side', 5: 'top', 6: 'bottom'}
RENDER_NAME = {'Front': 'Front', 'Back': 'Back', 'Seam side': 'The seam side', 'Top': 'From above', 'Quarter': 'Three-quarter view'}


def matte_figures(d, add):
    """Figs 1 to 9 of the main version, then its renders; returns the next free figure number"""
    main_v = d['main']
    src = CACHE + main_v['matte_key'] + '/'
    capd = json.load(open(src + 'captions.json'))
    d['size'] = capd['span']
    for n in range(1, 10):
        fname = f'{d["no"]}-fig-{n}.jpg'
        shutil.copyfile(src + f'fig-{n}.jpg', OUT + 'views/' + fname)
        cap = FIG_NAMES[n]
        if n == 1:
            cap += ' (10 mm scale bar)'
        if n == 8:
            cap += ' (vertical section through the axis; the cut face is solid dark grey, the hollow shows its far wall)'
        if n == 9:
            m9 = re.findall(r'-?\d+', capd.get('9', ''))
            cap = 'Detail at twice the scale' + (f', centred {abs(int(m9[1]))} mm {"right" if int(m9[1]) >= 0 else "left"} of the axis and {m9[2]} mm up' if len(m9) >= 3 else '')
        add(n, f'{cap}, {main_v["how"]}', fname, 'matte', main_v['id'])
    nxt = 10
    for vw, p in sorted(main_v['pics'], key=lambda x: list(RENDER_NAME).index(x[0]) if x[0] in RENDER_NAME else 9):
        fname = f'{d["no"]}-fig-{nxt}.jpg'
        note = save_jpeg(p, OUT + 'views/' + fname)
        if note is not None:
            cap = f'Flat drawing ({vw.lower()})' if vw in FLAT else f'{RENDER_NAME.get(vw, "Close view" if vw in CLOSE else vw)}, render'
            add(nxt, cap + note, fname, 'render', main_v['id'])
            nxt += 1
    return nxt


def render_figures(d, add):
    """a design with renders only: they take the figure numbers they fit"""
    main_v, have = d['main'], {}
    for vw, p in main_v['pics']:
        n = VIEW_FIG.get(vw) or (9 if vw in CLOSE else None)
        if n and n not in have:
            have[n] = p
    for n, views in ((7, ('Turned', 'B whole', 'Whole egg', 'Clear ice')), (1, ('B front', 'B whole', 'Whole egg', 'Front, B cut in', 'Closed'))):
        if n not in have:
            p = next((p for vw, p in main_v['pics'] if vw in views), None)
            if p:
                have[n] = p
    for n in sorted(have):
        fname = f'{d["no"]}-fig-{n}.jpg'
        note = save_jpeg(have[n], OUT + 'views/' + fname)
        if note is not None:
            label = {1: 'Front', 2: 'Back', 3: 'Left side (the seam side)', 5: 'Top', 7: 'Perspective (three-quarter view)', 9: 'Detail (close view)'}[n]
            add(n, f'{label}, render{note}', fname, 'render', main_v['id'])
    return 10


def sheet_job(job):
    """draw the figures of one design and write its sheet (run in a worker process)"""
    import reg_outline as RO
    d, print_files = job
    no, main_v = d['no'], d['main']
    figs = []           # (n, caption, file, kind)
    vfig = {}           # version id -> [n]

    def add(n, caption, fname, kind, vid):
        figs.append((n, caption, fname, kind))
        vfig.setdefault(vid, []).append(n)
    if d['mode'] == 'matte':
        nxt = matte_figures(d, add)
    elif d['mode'] == 'render':
        nxt = render_figures(d, add)
    else:   # outline drawings for the early ideas
        for n, cap, fname in RO.draw(no, OUT + 'views/', no, PROFILE, GEO_LAND):
            add(n, cap + ', outline drawing (early idea)', fname, 'outline', main_v['id'])
        nxt = 10
    if main_v.get('flat'):
        fname = f'{no}-fig-{nxt}.jpg'
        if save_jpeg(main_v['flat'], OUT + 'views/' + fname, max_side=800, crop=False, strip_caption=True) is not None:
            add(nxt, 'The relief pattern laid flat (unwrapped artwork; darker is deeper; the dashed red lines mark the mould seams and are not part of the design), render', fname, 'render', main_v['id'])
            nxt += 1
    d['not_drawn'] = [n for n in SIDES if figs and n not in [f[0] for f in figs]]

    # other versions: every side in one picture where the shape is known, and their own render or drawing
    others = [v for v in d['versions'] if v is not main_v]
    others.sort(key=lambda v: (v['date'] or ''), reverse=True)
    for v in others:
        if v.get('matte_key'):
            fname = f'{no}-fig-{nxt}.jpg'
            shutil.copyfile(CACHE + v['matte_key'] + '/sides.jpg', OUT + 'views/' + fname)
            add(nxt, f'{v["id"]}: front, back, left side, right side, top, bottom and perspective in one picture, all at one scale, {v["how"].replace("view", "views", 1)}', fname, 'matte', v['id'])
            nxt += 1
        order = ['Quarter', 'Front', 'Turned', 'B whole', 'Whole egg', 'B front', 'Clear ice', 'All round', 'One half']
        cand = sorted(v['pics'], key=lambda x: order.index(x[0]) if x[0] in order else 99)
        for vw, p in cand[:1 if v.get('matte_key') or no in RD.ONE_PICTURE else 3]:
            fname = f'{no}-fig-{nxt}.jpg'
            note = save_jpeg(p, OUT + 'views/' + fname, max_side=640)
            if note is not None:
                what = 'flat drawing (' + vw.lower() + ')' if vw in FLAT else (vw if vw != 'Quarter' else 'three-quarter view') + ', render'
                add(nxt, f'{v["id"]}: {what}{note}', fname, 'render', v['id'])
                nxt += 1
    d['figs'], d['vfig'] = figs, vfig
    write_sheet(d, print_files)
    return d


def main():
    t_start = time.time()
    use_cache = '--no-cache' not in sys.argv
    if not use_cache and os.path.isdir(CACHE):
        shutil.rmtree(CACHE)
    os.makedirs(CACHE, exist_ok=True)
    for sub in ('sheets', 'views'):
        d = OUT + sub
        if os.path.isdir(d):
            shutil.rmtree(d)
        os.makedirs(d)
    designs, cat = build_designs()

    # 1. the matte views
    jobs = {}
    for d in designs:
        main_v = d['main'] = pick_main(d)
        d['mode'] = 'matte' if main_v['model'] else 'outline' if d['no'] in RD.EARLY else 'render'
        for v in d['versions']:
            if not v['model']:
                continue
            what = 'all' if v is main_v else 'sides'
            turn = RD.FRONT.get(v['id']) if v['cad'] else None
            v['matte_key'] = _model_key(v['model'], what, turn)
            ball = v['model'].endswith('__ball.npy') or v['kind'] == 'ball'
            flat = v['model'].endswith('__ball.npy') or d['no'] in RD.ON_FLAT
            hollow = ball_hollow(math.sqrt(32.5 ** 2 - 10 ** 2)) if ball and flat else ball_hollow() if ball else egg_hollow(model=v['model'])
            jobs[v['matte_key']] = (v['model'], what, hollow if what == 'all' else None, v['matte_key'], turn)
    # bigger models first, so the pool stays busy
    order = sorted(jobs.values(), key=lambda j: (j[1] != 'all', -(os.path.getsize(j[0].split('::')[0]) if j[0] != 'SPHERE65' else 0)))
    t0 = time.time()
    with Pool(WORKERS) as pool:
        for i, (key, how, secs) in enumerate(pool.imap_unordered(render_job, order)):
            if how != 'cached':
                print(f'  matte {i + 1} of {len(order)}: {key} {how} {secs:.0f}s', flush=True)
        print(f'matte views: {len(jobs)} jobs in {time.time() - t0:.0f} s', flush=True)

        # 2. the other pictures and the sheets
        print_files = {}
        if os.path.exists(PRINT_FILES):
            for r in csv.DictReader(open(PRINT_FILES, encoding='utf-8')):
                no = RD.PRINT_SHEET.get(r['set name']) or RD.PRINT_SHEET.get(r['design number']) or r['design number']
                print_files.setdefault(no, []).append(r['pack path'])
        index = pool.map(sheet_job, [(d, print_files.get(d['no'], [])) for d in designs], chunksize=2)
    write_index(index)
    totals = {k: sum(f[3] == k for d in index for f in d['figs']) for k in ('matte', 'render', 'outline')}
    full = sum(all(n in d['vfig'].get(d['main']['id'], []) for n in range(1, 7)) for d in index)
    tot = sum(os.path.getsize(OUT + 'views/' + f) for f in os.listdir(OUT + 'views/'))
    print(f'sheets {len(index)}; figures {totals}; designs with every side drawn: {full}; views {tot / 1e6:.1f} MB; run time {time.time() - t_start:.0f} s')


# ---------------------------------------------------------------- writing
def header_size(d):
    if d['kind'] == 'ball':
        return '65 mm hollow ice ball'
    if d['kind'] == 'egg and ball':
        return '65 x 84 mm hollow ice egg and 65 mm hollow ice ball'
    return '65 x 84 mm hollow ice egg'


def product(d):
    if d['kind'] == 'ball':
        return 'Piece of ice, drinking vessel and beverage container (hollow ice ball)'
    if d['kind'] == 'egg and ball':
        return 'Pieces of ice, drinking vessels and beverage containers (hollow ice eggs and balls)'
    return 'Piece of ice, drinking vessel and beverage container (hollow ice egg)'


def size_line(d):
    s = d.get('size')
    if d['no'] == '09':
        return '65 mm across the corners, 56.5 mm across the flats and 84.4 mm tall (as designed)'
    if s:
        w, dp, h = s
        src = 'measured on the ice model' if d['main']['model'].endswith(('.stl', '.zip')) or '::' in d['main']['model'] or d['main']['model'] == 'SPHERE65' else 'measured on the shape drawn here'
        if d['main']['kind'] == 'ball':
            return f'{max(w, dp, h):.1f} mm across ({src})'
        return f'{w:.1f} x {dp:.1f} mm across and {h:.1f} mm tall ({src})' + ('; the balls are 65 mm across' if d['kind'] == 'egg and ball' else '')
    if d['kind'] == 'ball':
        return '65 mm across'
    if d['kind'] == 'egg and ball':
        return 'eggs 65 mm wide and 84.4 mm tall; balls 65 mm across'
    return '65 mm wide and 84.4 mm tall'


def best_fig(d):
    have = {n for n, *_ in d['figs']}
    for n in (RD.BEST.get(d['no'], 7), 7, 1, 9):
        if n in have:
            return n
    return min(have) if have else None


def short_caption(n, cap):
    if ': front, back' in cap:
        return f'Fig. {n} {cap.split(": front, back")[0]}, every side'
    return f'Fig. {n} ' + re.split(r',| \(', cap)[0].strip().replace('"', "'")


def picture_rows(d):
    """the figures themselves, so a sheet shows its design wherever it is opened: three to a row, and every side of another version in a row of its own under its name"""
    main, more, sides = [], [], []
    for n, cap, fname, kind in sorted(d['figs']):
        label = short_caption(n, cap)
        if ': front, back' in cap:
            sides += [f'<p>{label}<br>', f'<img src="../views/{fname}" width="100%" alt="{label}"></p>', '']
        else:
            (main if n < 10 else more).append(f'<img src="../views/{fname}" width="32%" alt="{label}">')
    return [x for r in (main, more) if r for x in ['<p>', *r, '</p>', '']] + sides


def write_sheet(d, print_files):
    no, main_v = d['no'], d['main']
    vs = d['versions']
    stage = max((stage_word(v['stage'], bool(v['pics']) or bool(v.get('matte_key')) or v is main_v and d['mode'] == 'matte') for v in vs),
                key=lambda s: STAGE_RANK[s])
    if d['mode'] == 'outline':
        stage = 'idea'
    stage = RD.STAGE.get(no, stage)
    firsts = sorted(x for v in vs for x in (v.get('first'), v.get('date')) if x)
    designed = fmt_date(firsts[0]) if firsts else 'date not recorded'
    fn = f'{no}-{slug(d["name"])}.md'
    d['sheet'] = fn
    d['stage_word'] = stage
    L = [SPDX, f'# {no} · {d["name"]} · {header_size(d)}', '',
         f'- Product: {product(d)}, and every other product named under Published for', '- ' + RP.header_line(),
         f'- Designed: {designed} · This version: {main_v["id"]}, {fmt_date(main_v["date"])} · Stage: {stage}',
         f'- First published: {PUBLISHED or "filled in on release day"} · Archive: {ARCHIVE or FRONT} · Snapshot: {SNAPSHOT or FRONT}', '',
         '## Views', '']
    L += picture_rows(d)
    for n, cap, fname, kind in sorted(d['figs']):
        L.append(f'- Fig. {n} {cap}: [{fname}](../views/{fname})')
    if not d['figs']:
        L.append('- No pictures of this design exist yet; it is recorded here by its written description.')
    nd = d.get('not_drawn') or []
    if nd:
        parts = [f'Fig. {n} {SIDES[n]}' for n in nd]
        L.append('- Not drawn yet: ' + (parts[0] if len(parts) == 1 else ', '.join(parts[:-1]) + ' and ' + parts[-1]) + '.')
    if d['mode'] == 'matte':
        L.append('- Figs 1 to 6 are straight-on views at one scale; the egg or ball stands on its base, z up; Fig. 1 is the design\'s front.')
    L += ['', '## Description', RD.DESC[no]]
    if d['mode'] == 'outline':
        L.append('It was drawn and modelled as an early idea; the model was not kept, so the outline drawings here are made from its written specification.')
    bf = best_fig(d)
    if bf:
        L.append(f'View that shows it best: Fig. {bf}.')
    L.append(f'Size: {size_line(d)}.')
    L += ['', '## Versions', '| Version | Date | What differs | Figures |', '| --- | --- | --- | --- |']
    for v in sorted(vs, key=lambda v: (v['date'] or '', v['id'])):
        figs = ', '.join(f'Fig. {n}' for n in sorted(d['vfig'].get(v['id'], []))) or 'none (no picture kept)'
        txt = v['label'].replace('|', '/').rstrip('.')
        if v is main_v and d['vfig'].get(v['id']):
            txt += ' (shown in the main figures)'
        L.append(f'| {v["id"]} | {fmt_date(v["date"])} | {txt} | {figs} |')
    L += [''] + RP.sheet_lines() + ['', '## Files']
    pf = sorted(set(print_files))
    views = ', '.join(f'catalogue/views/{f}' for _, _, f, _ in sorted(d['figs']))
    if pf:
        L.append('Print files (STL) for this design: ' + ', '.join(pf) + '.' if PRINT_OUT else
                 f'Print files (STL) for this design: {len(pf)}, to be added in a later release.')
    else:
        L.append('No print files are released for this design yet (concept renders or ice model only).')
    L.append('Views: ' + (views or 'none') + '.')
    L.append('The script that draws the views: [cad/scripts/make_register.py](../../cad/scripts/make_register.py).')
    L += ['', FOOTER.replace('PLEDGE.md', f'[PLEDGE.md](../{PLEDGE})'), '']
    open(OUT + 'sheets/' + fn, 'w', encoding='utf-8').write('\n'.join(L))


def small_pictures(index):
    """thumbs/, one small picture of each design for the index, and all-designs.jpg, all of them side by side"""
    from PIL import Image, ImageChops
    if os.path.isdir(OUT + 'thumbs'):
        shutil.rmtree(OUT + 'thumbs')
    os.makedirs(OUT + 'thumbs')
    ims = []
    for d in index:
        first = (RD.BEST.get(d['no'], 7), 7, 1)
        n, _, fname, kind = min(d['figs'], key=lambda x: first.index(x[0]) if x[0] in first else 3 + x[0], default=(0, '', None, ''))
        if not fname:
            continue
        im = Image.open(OUT + 'views/' + fname).convert('RGB')
        if n == 1 and kind == 'matte':
            im = im.crop((0, 0, im.width, im.height - 40))      # without the scale bar
        box = ImageChops.difference(im, Image.new('RGB', im.size, im.getpixel((1, 1)))).convert('L').point(lambda v: 255 if v > 12 else 0).getbbox()
        im = im.crop(box) if box else im
        k = min(THUMB * 0.92 / im.width, THUMB * 1.18 / im.height)
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        t = Image.new('RGB', (THUMB, round(THUMB * 1.25)), 'white')
        t.paste(im, ((t.width - im.width) // 2, (t.height - im.height) // 2))
        t.save(OUT + 'thumbs/' + d['no'] + '.jpg', quality=86)
        ims.append(t.resize((100, 125), Image.LANCZOS))
    cols = 19
    wall = Image.new('RGB', (cols * 100, math.ceil(len(ims) / cols) * 125), 'white')
    for i, t in enumerate(ims):
        wall.paste(t, (i % cols * 100, i // cols * 125))
    wall.save(OUT + 'all-designs.jpg', quality=88)


def write_index(index):
    rows = [(d['no'], d['name'], product(d), d['stage_word'], len(d['versions']), 'sheets/' + d['sheet']) for d in index]
    with open(OUT + 'index.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['number', 'name', 'product', 'stage', 'versions', 'sheet'])
        w.writerows(rows)
    with open(OUT + 'products.csv', 'w', newline='', encoding='utf-8') as f:
        csv.writer(f).writerows(RP.csv_rows())
    n_c, n_s, n_p = RP.counts()
    n_v = sum(r[4] for r in rows)
    n_shown = sum(bool(d['vfig'].get(v['id'])) for d in index for v in d['versions'])
    small_pictures(index)
    L = [SPDX, '# Ice Vessels design register', '',
         'This is the register of every released Ice Vessels design: hollow clear-ice eggs (65 mm wide, 84.4 mm tall) and balls (65 mm), '
         'with relief designs, made in silicone moulds. Each design has one sheet set out like a design registration: what the product is, '
         'numbered views, a short description and every version, with its date where one was kept. No design here is registered anywhere, and none will be. The sheets are '
         'published so that each design is dated public prior art, which anyone can point to if somebody tries to register the same design later.',
         '', f'{len(rows)} designs and {n_v} versions, {n_shown} of them shown in figures and {n_v - n_shown} recorded in words only. Free for anyone to copy, make, change and sell (CC0 1.0); see [PLEDGE.md]({PLEDGE}).', '',
         '## Dates and copies', '',
         f'- First published: {PUBLISHED or "filled in on release day"}',
         f'- Archive: {ARCHIVE or "the permanent copy at Zenodo, with its own date and number (DOI), is added here once it is made"}',
         f'- Snapshot: {SNAPSHOT or "the saved page at the Internet Archive is added here once it is made"}', '',
         '## The designs in pictures', '', 'Tap one to open its sheet.', '', '<p>',
         *[f'<a href="sheets/{d["sheet"]}"><img src="thumbs/{d["no"]}.jpg" width="12%" alt="{d["no"]} {d["name"]}"></a>' for d in index if d['figs']],
         '</p>', '',
         '## How to read a sheet', '',
         '- The header line gives the design number, its name and the product with its size.',
         '- Product and Locarno classes say what the thing is in the terms design offices use. The Locarno Classification is the international list of product classes for registered designs, kept by the World Intellectual Property Organization (WIPO).',
         '- Designed is the date the design was first drawn; This version is the version shown in the main figures; Stage is how far it got: idea, rendered, CAD, printed or made.',
         '- First published, Archive and Snapshot are the dated proof: the day the sheet went public, a copy kept by an independent archive, and a saved picture of the page.',
         '- Views shows every figure, then lists what each one shows and how it was made. Description says what makes the design look the way it does. Versions lists every version, with the figures that show it. Codes such as 7c, R3 or round 4 are the designer\'s own names for drawings made along the way.',
         f'- Published for names every product the design is published for, by Locarno class: {n_p} products in {n_s} subclasses, from a piece of ice to a lampshade. It is the same list on every sheet, and [products.csv](products.csv) has it as a table with WIPO\'s headings.',
         '', '## Why every sheet names so many products', '',
         'A registration of a design that was already public can be refused or cancelled. In some countries the kind of product counts as well. '
         'In the US a design claim is limited to the product it names: an art tool of nearly the same shape did not defeat a claim for a lip implant (1). '
         'In some countries the first test is against an earlier design for the same or a similar kind of product (2). A court decides the kind by what the product is used for, and may look at the international classification to help (3). '
         'So each sheet says in words that its design is published for every product it could be used on, even the unlikely ones. '
         'In the EU the kind of product does not matter for newness (4), and a design is tested against one earlier design at a time, not against a mix of several (5). '
         'So the whole list is on every sheet and not on one shared page.', '',
         'None of these sources says that a written list of products is enough by itself. The pictures do most of the work: a side that is not drawn is not clearly published. '
         'This is a plain reading of the sources, not legal advice.', '',
         'Sources, opened 23 and 24 Dec 2026: '
         '(1) [In re SurgiSil, US Court of Appeals for the Federal Circuit, 2021](https://law.justia.com/cases/federal/appellate-courts/cafc/20-1940/20-1940-2021-10-04.html). '
         '(2) [WIPO guide to patent cases, 4.8.6](https://www.wipo.int/patent-judicial-guide/en/full-guide/china/4.8.6). '
         '(3) [The same guide, 4.8.4](https://www.wipo.int/patent-judicial-guide/en/full-guide/china/4.8.4). '
         '(4) Court of Justice of the EU, cases C-361/15 P and C-405/15 P, 2017, [as reported here](https://legalblogs.wolterskluwer.com/trademark-blog/community-designs-universal-disclosure/). '
         '(5) [Court of Justice of the EU, case C-345/13, 19 June 2014](https://www.iclr.co.uk/document/2011208872/casec34513/html). '
         'Classes: [WIPO\'s Locarno Classification](https://locpub.wipo.int/enfr/).',
         '', '## Figure conventions', '',
         '- Fig. 1 front, Fig. 2 back, Fig. 3 left side, Fig. 4 right side, Fig. 5 top, Fig. 6 bottom: straight-on views, all at one scale for a design. The egg or ball stands on its base, z up. Left and right are the viewer\'s, looking at the front.',
         '- Fig. 7 perspective (about 35 degrees round and 20 degrees up), Fig. 8 cut through the middle (a vertical section through the axis, the cut face solid dark grey), Fig. 9 detail (2x, the busiest part of the front).',
         '- Fig. 10 onwards: renders of the same version, the relief laid flat, and the other versions. Another version whose shape is on record has one picture with every side of it: front, back, left side, right side, top, bottom and perspective, all at one scale.',
         '- Every caption says how the figure was made. "Matte view" figures are plain grey views of the shape itself (JPEG, white background, a 10 mm scale bar on Fig. 1), since clear ice hides its own shape. "From the ice model" means the finished 3D model of the ice. "From the relief data" means the grid of depths the concept was designed with, on the plain egg or ball. "Render" figures are the design\'s own pictures in clear ice (JPEG). "Outline drawing" figures are simple line drawings of early ideas whose models were not kept (PNG).',
         '- Everything is drawn solid; nothing is left out with dotted lines. Where a view does not exist yet, the sheet says so. The six early ideas (01, 05, 06, 08, 09 and 10) have outline drawings only, without a cut or a detail view.',
         '- The hollow in Fig. 8 has a 10 mm wall under the plain outline. In real ice the wall depends on how much water goes in: see [how the ice is made](../notes/how-it-is-made.md).',
         '- All views are made by one script, [cad/scripts/make_register.py](../cad/scripts/make_register.py), so they match.', '',
         '## Index', '', '| Number | Name | Product | Stage | Versions | Sheet |', '| --- | --- | --- | --- | --- | --- |']
    for r in rows:
        L.append(f'| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]} | [{r[5].split("/")[1]}]({r[5]}) |')
    L += ['', 'The same rows are in [index.csv](index.csv).', '', FOOTER.replace('PLEDGE.md', f'[PLEDGE.md]({PLEDGE})'), '']
    open(OUT + 'README.md', 'w', encoding='utf-8').write('\n'.join(L))


if __name__ == '__main__':
    main()

"""Armour from the game's armour meshes (.vol) and model skeleton (.mdl).

For each part (hull, turret) and each attack direction (front, side, rear, top) a grid of rays is
cast at the vehicle. Along each ray we take the strongest plate facing the shooter (a shell has to defeat it; thin
stowage boxes and fenders in front of it do not stop it). For that plate we know the nominal
thickness (from the .ext file, per face) and the impact angle, so the line-of-sight thickness is
thickness / cos(angle). We report the plate that covers most of the silhouette and the
weakest line-of-sight thickness that still covers at least 5% of it.
"""
import re, math, struct

GRID = 40
SIDE_KEY = {1: 'front', 5: 'rear', 2: 'top', 6: 'bottom', 3: 'left', 4: 'right'}   # .vol SIDE id -> .ext face key
DIRS = {'front': (1, 0, 0), 'side': (0, 1, 0), 'rear': (-1, 0, 0), 'top': (0, 0, 1)}  # outward normal facing the shooter
SKIP = re.compile(r'track|wheel|ram|hole|fuel|ammo|engine_?fire|barrel|breech|transmission|crew|driver|gunner|commander|loader|radio')

def _blk(s, i):
    d = 0
    for j in range(i, len(s)):
        if s[j] == '{': d += 1
        elif s[j] == '}':
            d -= 1
            if d == 0: return j
    return len(s)

def _affine(txt):
    """Leading transform of a bone / volume body: {matrix34 ...}, {orientation ...} and/or {position x y z}."""
    R, t, found, i = [[1, 0, 0], [0, 1, 0], [0, 0, 1]], [0, 0, 0], False, 0
    while True:
        m = re.match(r'\s*\{(matrix34|orientation|position)\s+([-\d.eE\s]+)\}', txt[i:], re.I)
        if not m: break
        v = [float(x) for x in m.group(2).split()]; kind = m.group(1).lower(); found = True
        if kind == 'position': t = v[:3]
        else:
            R = [v[0:3], v[3:6], v[6:9]]
            if kind == 'matrix34' and len(v) >= 12: t = v[9:12]
        i += m.end()
    return (R, t) if found else None

def _compose(a, b):
    """apply a, then b (row vectors: p' = p @ R + t)"""
    (Ra, ta), (Rb, tb) = a, b
    R = [[sum(Ra[i][k] * Rb[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    t = [sum(ta[k] * Rb[k][j] for k in range(3)) + tb[j] for j in range(3)]
    return R, t

ID = ([[1, 0, 0], [0, 1, 0], [0, 0, 1]], [0, 0, 0])

BONE = re.compile(r'\{bone(?:\s+\w+)?\s+"(\w+)"', re.I)       # {bone "x"  or  {bone revolute "x"

def bones(mdl):
    """name -> (affine to vehicle space, the bone's own text without child bones / animation blocks)"""
    out = {}
    def own_text(body):
        cut = []
        for m in re.finditer(r'\{(bone|animation)\b', body, re.I):
            if any(a <= m.start() < b for a, b in cut): continue
            cut.append((m.start(), _blk(body, m.start()) + 1))
        t, last = [], 0
        for a, b in cut: t.append(body[last:a]); last = b
        return ''.join(t) + body[last:]
    def walk(i, end, parent, pname=None):
        last = -1
        for m in BONE.finditer(mdl, i, end):
            st = m.start()
            if st < last: continue                    # inside a sibling already handled (it recurses itself)
            e = _blk(mdl, st); last = e
            own = own_text(mdl[m.end():e])
            tf = ''.join(x.group(0) for x in re.finditer(r'\{(?:matrix34|orientation|position)\s+[-\d.eE\s]+\}', own, re.I))
            local = _affine(tf) or ID
            xf = _compose(local, parent)
            out[m.group(1)] = (xf, own, pname, local)
            walk(m.end(), e, xf, m.group(1))
    sk = mdl.lower().find('{skeleton')
    if sk >= 0: walk(sk + 1, _blk(mdl, sk), ID)
    return out

def skeleton(mdl):
    """volume name -> affine to vehicle space"""
    world = {k: v[0] for k, v in bones(mdl).items()}
    vols = {}
    for m in re.finditer(r'\{volume "(\w+)"', mdl, re.I):
        b = mdl[m.start():_blk(mdl, m.start())]
        bone = re.search(r'\{bone "(\w+)"', b, re.I)
        tf = ''.join(x.group(0) for x in re.finditer(r'\{(?:matrix34|orientation|position)\s+[-\d.eE\s]+\}', b, re.I))
        local = _affine(tf) or ID
        vols[m.group(1)] = _compose(local, world.get(bone.group(1), ID)) if bone else local
    return vols

def read_vol(b):
    if b[:4] != b'EVLM': return None
    i, v, ix, sd = 4, None, None, None
    while i + 8 <= len(b):
        tag = b[i:i + 4]; n = struct.unpack_from('<I', b, i + 4)[0]; i += 8
        if tag == b'VERT': v = [struct.unpack_from('<3f', b, i + 12 * k) for k in range(n)]; i += 12 * n
        elif tag == b'INDX': ix = struct.unpack_from('<%dH' % n, b, i); i += 2 * n
        elif tag == b'SIDE': sd = b[i:i + n]; i += n
        else: break
    return (v, ix, sd) if v and ix else None

def measure(plates):
    """plates: list of (part, [(p0,p1,p2), ...], [side ids], {face: mm}, base mm, material factor) in vehicle space."""
    out = {}
    for part in sorted({p[0] for p in plates}):
        tris = []
        for pt, tri_list, sides, faces, base, k in plates:
            if pt != part: continue
            pts = [p for t in tri_list for p in t]
            c = [sum(p[k] for p in pts) / len(pts) for k in range(3)]
            for (a, b, cc), sid in zip(tri_list, sides):
                u = [b[k] - a[k] for k in range(3)]; w = [cc[k] - a[k] for k in range(3)]
                n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]]
                L = math.sqrt(sum(x * x for x in n))
                if L < 1e-9: continue
                n = [x / L for x in n]
                if sum(n[k] * ((a[k] + b[k] + cc[k]) / 3 - c[k]) for k in range(3)) < 0: n = [-x for x in n]
                key = SIDE_KEY.get(sid, '')
                tris.append(((a, b, cc), n, faces.get(key, base), k))
        res = {}
        for dname, D in DIRS.items():
            # screen axes perpendicular to D; depth along D (larger = closer to the shooter)
            ax = [0, 1, 2]; ax.remove([abs(x) for x in D].index(1)); di = [abs(x) for x in D].index(1); sgn = D[di]
            proj = [[(p[ax[0]], p[ax[1]], p[di] * sgn) for p in t] for t, _, _, _ in tris]
            xs = [p[0] for t in proj for p in t]; ys = [p[1] for t in proj for p in t]
            if not xs: continue
            x0, y0 = min(xs), min(ys); cell = max(max(xs) - x0, max(ys) - y0) / GRID or 1
            best = {}   # cell -> (los, t, angle): strongest plate facing the shooter along that ray
            min_cos = 0.64 if dname == 'top' else 0.2      # ignore grazing walls (>50 deg from above, >78 deg from the side)
            for (A, B, C), (_, n, t, mk) in zip(proj, tris):
                cos = sum(n[k] * D[k] for k in range(3))
                if cos < min_cos or t <= 0: continue
                det = (B[1] - C[1]) * (A[0] - C[0]) + (C[0] - B[0]) * (A[1] - C[1])
                if abs(det) < 1e-12: continue
                ang = math.degrees(math.acos(min(1, cos)))
                los = t * mk / cos   # material factor: cast steel etc. relative to rolled plate
                for gx in range(int((min(A[0], B[0], C[0]) - x0) / cell), int((max(A[0], B[0], C[0]) - x0) / cell) + 1):
                    for gy in range(int((min(A[1], B[1], C[1]) - y0) / cell), int((max(A[1], B[1], C[1]) - y0) / cell) + 1):
                        px, py = x0 + (gx + .5) * cell, y0 + (gy + .5) * cell
                        l1 = ((B[1] - C[1]) * (px - C[0]) + (C[0] - B[0]) * (py - C[1])) / det
                        l2 = ((C[1] - A[1]) * (px - C[0]) + (A[0] - C[0]) * (py - C[1])) / det
                        if min(l1, l2, 1 - l1 - l2) < -1e-6: continue
                        if los > best.get((gx, gy), (0,))[0]: best[(gx, gy)] = (los, t, ang)
            samples = [(t, ang, los) for los, t, ang in best.values()]
            if not samples: continue
            # thickness that covers most of the silhouette, median impact angle on it,
            # median and weakest (5th percentile) line-of-sight thickness over all hits
            cover = {}
            for t, ang, los in samples: cover[round(t, 1)] = cover.get(round(t, 1), 0) + 1
            t, cnt = max(cover.items(), key=lambda kv: kv[1])
            angs = sorted(a for tt, a, _ in samples if round(tt, 1) == t)
            los = sorted(s[2] for s in samples)
            res[dname] = {'mm': t, 'angle': int(5 * round(angs[len(angs) // 2] / 5)), 'share': round(100 * cnt / len(samples)),
                          'los': round(los[len(los) // 2]), 'weakest': round(los[int(len(los) * 0.05)])}
        if res: out[part] = res
    return out

def vehicle_armor(mdl_text, ext_texts, read_bytes):
    """ext_texts: comment-stripped def/inc/ext texts; read_bytes(name) -> .vol bytes or None"""
    spec = {}
    for t in ext_texts:
        for m in re.finditer(r'\{volume "(\w+)"', t, re.I):
            body = t[m.start():_blk(t, m.start()) + 1]
            th = re.search(r'\{thickness\s+([\d.]+)', body)
            if not th: continue
            faces = {k.lower(): float(v) for k, v in re.findall(r'\{(front|rear|top|bottom|left|right)\s+([\d.]+)\}', body, re.I)}
            mat = re.search(r'\{(\w*(?:steel|armou?r)\w*)\s+([\d.]+)\}', body, re.I)   # e.g. {CastSteel 0.8063}
            spec[m.group(1)] = (float(th.group(1)), faces, float(mat.group(2)) if mat else 1.0)
        for name, mm in re.findall(r'\("shield(?:_group)?"\s+args\s+"(\w+)"\s+([\d.]+)', t):
            spec.setdefault(name, (float(mm), {}, 1.0))
    xf = skeleton(mdl_text)
    plates = []
    for name, (base, faces, k) in spec.items():
        if SKIP.search(name.lower()) or name not in xf: continue
        raw = read_bytes(name + '.vol')
        vol = raw and read_vol(raw)
        if not vol: continue
        v, ix, sd = vol; R, tr = xf[name]
        P = [[sum(p[k] * R[k][j] for k in range(3)) + tr[j] for j in range(3)] for p in v]
        tri = [(P[ix[3 * i]], P[ix[3 * i + 1]], P[ix[3 * i + 2]]) for i in range(len(ix) // 3)]
        n = name.lower()
        part = 'Shields & skirts' if 'shield' in n and not any(x in n for x in ('turret', 'body')) else \
               'Turret' if any(x in n for x in ('turret', 'mantlet', 'cupola')) else 'Hull'
        plates.append((part, tri, list(sd) if sd else [0] * len(tri), faces, base, k))
    return measure(plates) if plates else None

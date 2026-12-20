#!/usr/bin/env python3
"""Convert the game's vehicle / gun models to small .glb files for the 3D preview.

Usage: python3 tools/extract_models.py "<game dir>" <nation> [repo dir] [id,id,...]
Run extract_tree.py and extract_units.py first. Writes models/<nation>/<unit>.glb.
Vehicles and guns get their linked machine guns and, for guns, the crew beside them; squads are posed with the
game idle animation, carry their spare weapon on the back and stand next to their transport if they have one.
Reads the GEM2 .ply meshes (EPLY), places them with the bone transforms from the .mdl,
and embeds the diffuse texture (downscaled WebP, with the alpha cut-out where the game material uses one). Uses the lower-detail LOD when there is one.
"""
import sys, os, re, io, json, struct, zipfile, posixpath, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from armor import _blk, bones, _compose
from PIL import Image

TEX_SIZE = int(os.environ.get('TEX_SIZE', 1024))
HUMAN_LOD = int(os.environ.get('HUMAN_LOD', '1'))      # soldiers: the game's first reduced-detail meshes
HUMAN_TEX = int(os.environ.get("HUMAN_TEX", 1024))
SCALE = 20          # game units are 5 cm
SKIP = re.compile(r'enumerator|number|hole|fx|_broken|_destroyed|crash|scissor|redball2', re.I)      # 'scissor' meshes only mask water inside open hulls; redball2 is an alternative decal

def read_ply(b):
    """-> list of (material, positions, normals, uvs, indices)"""
    if b[:4] != b'EPLY': return []
    i, meshes, verts, idx, skin_names = 4, [], None, None, None
    while i + 4 <= len(b):
        tag = b[i:i + 4]; i += 4
        if tag == b'BNDS': i += 24
        elif tag == b'SKIN':                                    # skinned mesh (tracks): list of bone names
            n = struct.unpack_from('<I', b, i)[0]; i += 4; skin_names = []
            for _ in range(n): skin_names.append(b[i + 1:i + 1 + b[i]].decode('latin1')); i += 1 + b[i]
        elif tag == b'MESH':
            _, first, count, _ = struct.unpack_from('<4I', b, i); i += 16
            if not b[i + 1:i + 1 + b[i]].lower().endswith(b'.mtl'): i += 4     # optional RGBA colour before the material name
            n = b[i]; mat = b[i + 1:i + 1 + n].decode('latin1'); i += 1 + n
            lst = None
            if b[i:i + 4] not in (b'MESH', b'VERT', b'INDX', b'SKIN', b'BNDS'):   # skinned: bone index list
                lst = list(b[i + 1:i + 1 + b[i]]); i += 1 + b[i]
            meshes.append((mat, first, count, lst))
        elif tag == b'VERT':
            n, stride, _ = struct.unpack_from('<IHH', b, i); i += 8
            verts = (n, stride, i); i += n * stride
        elif tag == b'INDX':
            n = struct.unpack_from('<I', b, i)[0]; i += 4
            idx = struct.unpack_from('<%dH' % n, b, i); i += 2 * n
        else:
            break
    if not verts or not idx: return []
    n, stride, off = verts
    pos = [struct.unpack_from('<3f', b, off + k * stride) for k in range(n)]
    # normals follow the position, after skin weights if there are any: pick the offset where they are unit length
    nofs = None
    for o in range(12, stride - 11, 4):
        sample = [struct.unpack_from('<3f', b, off + k * stride + o) for k in range(0, n, max(1, n // 50))]
        if sum(0.95 < math.sqrt(sum(c * c for c in v)) < 1.05 for v in sample) >= 0.9 * len(sample):     # a few vertices may carry a zero normal
            nofs = o; break
    nrm = [struct.unpack_from('<3f', b, off + k * stride + nofs) for k in range(n)] if nofs is not None else None
    uofs = (nofs + 12 + (4 if (stride - nofs - 12) in (12, 28) else 0)) if nofs is not None else None    # some formats carry a 4-byte colour before the UV
    uv = [struct.unpack_from('<2f', b, off + k * stride + uofs) for k in range(n)] if uofs is not None and uofs + 8 <= stride else None
    # skin: weights (floats) then 4 bone-index bytes sit between position and normal
    wts = None
    if skin_names and nofs is not None and nofs >= 20:
        nw = (nofs - 16) // 4
        wts = [(struct.unpack_from('<%df' % nw, b, off + k * stride + 12), b[off + k * stride + 12 + 4 * nw:off + k * stride + 16 + 4 * nw]) for k in range(n)]
    out = []
    for mat, first, count, lst in meshes or [('', 0, len(idx) // 3, None)]:
        out.append((mat, pos, nrm, uv, idx[first * 3:(first + count) * 3], (skin_names, lst, wts) if wts and lst else None))
    return out

def mdl_parts(mdl, level=1):
    """-> list of (ply file, affine to vehicle space, bone name)"""
    parts = []
    for name, v in bones(mdl).items():
        xf, own = v[0], v[1]
        if SKIP.search(name): continue
        files, plain = [], own
        while True:                               # every LODView block: take its second entry (lower detail) if there is one
            lod = re.search(r'\{LODView', plain, re.I)
            if not lod: break
            e = _blk(plain, lod.start())
            alts = re.findall(r'\{VolumeView "([^"]+\.ply)"', plain[lod.start():e], re.I)
            if alts: files.append(alts[min(level, len(alts) - 1)])
            plain = plain[:lod.start()] + plain[e + 1:]
        files = re.findall(r'\{VolumeView "([^"]+\.ply)"', plain, re.I) + files
        stems = {re.sub(r'_lod\d+(?=\.ply$)', '', f, flags=re.I) for f in files}
        if len(stems) < len(files):           # all LODs listed plainly (humans): take _lod1, else the base mesh
            files = [next((f for f in files if level and f.lower() == st[:-4].lower() + '_lod%d.ply' % level), st) for st in sorted(stems)]
        parts += [(f, xf, name) for f in files]
    return parts

def glb(groups):
    """groups: list of (jpeg bytes or None, positions, normals, uvs, indices) -> .glb bytes"""
    bins, views, accs, meshes, mats, texs, imgs = bytearray(), [], [], [], [], [], []
    def add(data, target=None):
        while len(bins) % 4: bins.append(0)
        views.append({'buffer': 0, 'byteOffset': len(bins), 'byteLength': len(data), **({'target': target} if target else {})})
        bins.extend(data); return len(views) - 1
    prims = []; webp = False
    for tex, P, N, U, I in groups:
        if not I: continue
        lo = [min(p[k] for p in P) for k in range(3)]; hi = [max(p[k] for p in P) for k in range(3)]
        a = {}
        a['POSITION'] = len(accs); accs.append({'bufferView': add(struct.pack('<%df' % (3 * len(P)), *[c for p in P for c in p]), 34962), 'componentType': 5126, 'count': len(P), 'type': 'VEC3', 'min': lo, 'max': hi})
        if N: a['NORMAL'] = len(accs); accs.append({'bufferView': add(struct.pack('<%df' % (3 * len(N)), *[c for p in N for c in p]), 34962), 'componentType': 5126, 'count': len(N), 'type': 'VEC3'})
        if U and tex: a['TEXCOORD_0'] = len(accs); accs.append({'bufferView': add(struct.pack('<%df' % (2 * len(U)), *[c for p in U for c in p]), 34962), 'componentType': 5126, 'count': len(U), 'type': 'VEC2'})
        big = len(P) > 65535
        ii = len(accs); accs.append({'bufferView': add(struct.pack('<%d%s' % (len(I), 'I' if big else 'H'), *I), 34963), 'componentType': 5125 if big else 5123, 'count': len(I), 'type': 'SCALAR'})
        mat = {'pbrMetallicRoughness': {'metallicFactor': 0.1, 'roughnessFactor': 0.85}, 'doubleSided': True}
        if tex and U:
            data, mime, cut = tex
            imgs.append({'bufferView': add(data), 'mimeType': mime})
            if mime == 'image/webp': texs.append({'extensions': {'EXT_texture_webp': {'source': len(imgs) - 1}}}); webp = True
            else: texs.append({'source': len(imgs) - 1})
            if cut == 'BLEND': mat['alphaMode'] = 'BLEND'
            elif cut is not None: mat['alphaMode'] = 'MASK'; mat['alphaCutoff'] = cut
            mat['pbrMetallicRoughness']['baseColorTexture'] = {'index': len(texs) - 1}
        else:
            mat['pbrMetallicRoughness']['baseColorFactor'] = [0.45, 0.45, 0.42, 1]
        mats.append(mat)
        prims.append({'attributes': a, 'indices': ii, 'material': len(mats) - 1})
    while len(bins) % 4: bins.append(0)
    js = {'asset': {'version': '2.0', 'generator': 'units-explorer extract_models.py'}, 'scene': 0, 'scenes': [{'nodes': [0]}],
          'nodes': [{'mesh': 0}], 'meshes': [{'primitives': prims}], 'buffers': [{'byteLength': len(bins)}],
          'bufferViews': views, 'accessors': accs, 'materials': mats}
    if texs: js.update(textures=texs, images=imgs, samplers=[{}])
    if webp: js.update(extensionsUsed=['EXT_texture_webp'], extensionsRequired=['EXT_texture_webp'])
    j = json.dumps(js, separators=(',', ':')).encode()
    j += b' ' * (-len(j) % 4)
    return struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(j) + 8 + len(bins)) + struct.pack('<II', len(j), 0x4E4F534A) + j + struct.pack('<II', len(bins), 0x004E4942) + bytes(bins)

class Paks:
    """Game archives with name lookup by basename."""
    def __init__(self, game):
        r = os.path.join(game, 'resource')
        self.z = {k: zipfile.ZipFile(os.path.join(r, *v)) for k, v in {
            'veh': ('entity', '-vehicle.pak'), 'hum': ('entity', 'humanskin.pak'), 'inv': ('entity', 'inventory.pak'),
            'gl': ('gamelogic.pak',)}.items()}
        self.names = {k: set(z.namelist()) for k, z in self.z.items()}
        self.lower = {k: {n.lower(): n for n in v} for k, v in self.names.items()}      # the game ignores case in paths
        self.base = {}
        for k in ('veh', 'hum', 'inv'):
            for n in self.names[k]:
                if n.endswith('.def'): self.base.setdefault((k, posixpath.basename(n)[:-4].lower()), n)
        self.tex = [zipfile.ZipFile(os.path.join(r, 'texture', 'common', f)) for f in ('_vehicle.pak', '_hum.pak', '_weapon.pak', '_military.pak', 'common.pak')]
        self.texnames = [set(t.namelist()) for t in self.tex]
        self.tex_cache = {}; self.len_cache = {}
        self.props = zipfile.ZipFile(os.path.join(r, 'properties.pak')); self.anm_cache = {}
        self.anm_index = {posixpath.basename(n)[:-4].lower(): n for n in self.props.namelist() if n.lower().endswith('.anm') and '/human/' in n.lower()}
    def read(self, k, n): return self.z[k].read(self.lower[k][n.lower()])
    def anim(self, name, frame):
        if (name, frame) not in self.anm_cache: self.anm_cache[(name, frame)] = read_anm(self.props.read(name), frame)
        return self.anm_cache[(name, frame)]
    def has(self, k, n): return n.lower() in self.lower[k]
    def bounds(self, parts):
        """bounding box (game units) of a list of parts, rest pose"""
        lo, hi = [1e9] * 3, [-1e9] * 3
        for k, path, (R, t), off, _, _ in parts:
            if not self.has(k, path): continue
            for _, P, _, _, I, _ in read_ply(self.read(k, path)):
                for p in P[::3]:
                    for j in range(3):
                        w = sum(p[c] * R[c][j] for c in range(3)) + t[j] + off[j]
                        if w < lo[j]: lo[j] = w
                        if w > hi[j]: hi[j] = w
        return lo, hi
    def length(self, k, def_path):
        if def_path not in self.len_cache:
            lo, hi = self.bounds(entity_parts(self, k, def_path)[0])
            self.len_cache[def_path] = max(hi[j] - lo[j] for j in range(3)) if hi[0] > lo[0] else 0
        return self.len_cache[def_path]
    def texture(self, k, mtl_path, size=TEX_SIZE):
        if (mtl_path, size) in self.tex_cache: return self.tex_cache[(mtl_path, size)]
        jpg = None
        if self.has(k, mtl_path):
            mtl_text = self.read(k, mtl_path).decode('latin1')
            m = re.search(r'\{diffuse\s+"([^"]+)"', mtl_text)
            data = None
            if m and m.group(1).startswith('$/'):                # shared texture archives
                p = m.group(1)[2:].lstrip('/').lower() + '.dds'
                for t, names in zip(self.tex, self.texnames):
                    hit = p if p in names else next((n for n in names if n.lower() == p), None)
                    if hit: data = t.read(hit); break
            elif m:                                              # texture file next to the model
                for ext in ('.dds', '.tga', '.png'):
                    p = posixpath.join(posixpath.dirname(mtl_path), m.group(1) + ext)
                    if self.has(k, p): data = self.read(k, p); break
            if data:
                try:
                    im = Image.open(io.BytesIO(data)); cut = None
                    bm = re.search(r'\{blend\s+(\w+)', mtl_text)
                    if bm and bm.group(1) == 'test' and 'A' in im.getbands():      # alpha-tested material: the texture has cut-out parts
                        rm = re.search(r'\{alpharef\s+([\d.]+)', mtl_text, re.I)
                        ref = float(rm.group(1)) if rm else 127.0
                        hist = im.getchannel('A').histogram()
                        if sum(hist[:int(ref)]) > 0.003 * im.size[0] * im.size[1]: cut = round(ref / 255, 3)
                    if bm and bm.group(1) == 'blend' and 'A' in im.getbands():     # alpha-blended material: decals, glass
                        lo_a, hi_a = im.getchannel('A').getextrema()
                        if lo_a < 250: cut = 'BLEND'
                    if cut is not None:
                        im = im.convert('RGBA'); im.thumbnail((size, size), Image.LANCZOS)
                        buf = io.BytesIO(); im.save(buf, 'WEBP', quality=82, method=4, exact=False); jpg = (buf.getvalue(), 'image/webp', cut)
                    else:
                        im = im.convert('RGB'); im.thumbnail((size, size), Image.LANCZOS)
                        buf = io.BytesIO(); im.save(buf, 'WEBP', quality=82, method=4); jpg = (buf.getvalue(), 'image/webp', None)
                except Exception:
                    pass
        self.tex_cache[(mtl_path, size)] = jpg; return jpg

def _inv(a):
    """inverse of a rigid / mirrored affine (row vectors)"""
    R, t = a; Rt = [[R[j][i] for j in range(3)] for i in range(3)]
    return Rt, [-sum(t[k] * Rt[k][j] for k in range(3)) for j in range(3)]

def entity_parts(pk, k, def_path, xf=None, offset=(0, 0, 0), lod=1, back=None):
    """parts of a game entity: list of (pak, ply path, affine, offset); also returns the bone table"""
    folder = posixpath.dirname(def_path)
    text = pk.read(k, def_path).decode('utf-8', 'replace')
    inc = [text] + [pk.read(k, posixpath.join(folder, f)).decode('utf-8', 'replace') for f in re.findall(r'\(include\s+"([^"/\\][^"]*)"', text) if pk.has(k, posixpath.join(folder, f))]
    mdl = next((m for t in inc for m in re.findall(r'\{extension "([^"]+\.mdl)"', t, re.I)), None)
    mdl = mdl and posixpath.normpath(posixpath.join(folder, mdl))      # some items reuse another item's model ("../x/x.mdl")
    if not mdl or not pk.has(k, mdl): return [], {}
    text = pk.read(k, mdl).decode('utf-8', 'replace'); mdl_dir = posixpath.dirname(mdl)
    out, bn = [], bones(text)
    undo = None
    if xf and bn and os.environ.get('KEEPFLIP') != '1':      # an item attached to a bone sits in that bone's space: drop the item's own root orientation
        R0 = next(iter(bn.values()))[0][0]
        undo = ([[R0[j][i] for j in range(3)] for i in range(3)], [0, 0, 0])
    on_back = set()
    if back and 'tank_back' in bn:                           # flamethrower: the fuel tank is worn on the back, only the nozzle is held
        for name in bn:
            b = name
            while b in bn and b not in ('tank_link', 'tank'): b = bn[b][2]
            if b in bn: on_back.add(name)
    for ply, a, bone in mdl_parts(text, lod):
        if bone in on_back: a = _compose(_compose(a, _inv(bn['tank_back'][0])), back)
        else:
            if undo: a = _compose(a, undo)
            if xf: a = _compose(a, xf)
        out.append((k, posixpath.normpath(posixpath.join(mdl_dir, ply)), a, offset, folder, None))
    return out, bn

STATS = {}

def vehicle_parts(pk, def_path, offset=(0, 0, 0), nat=None, crew=None):
    """vehicle / gun model plus the weapons the game links onto its bones (pintle and tripod machine guns);
    with crew = (period, [breed, ...]) the crew sits at the places where the game shows them (open vehicles)"""
    parts, bn = entity_parts(pk, 'veh', def_path, None, offset)
    low = {k.lower(): k for k in bn}
    folder = posixpath.dirname(def_path)
    text = strip(pk.read('veh', def_path).decode('utf-8', 'replace'))
    text += ''.join(strip(pk.read('veh', posixpath.join(folder, f)).decode('utf-8', 'replace')) for f in re.findall(r'\(include\s+"([^"/\\][^"]*)"', text) if pk.has('veh', posixpath.join(folder, f)))
    grips = {}
    users = {m.group(2).lower(): m.group(1).lower() for m in re.finditer(r'\{item\s+"([\w\-]+)"[^\n]*\{user\s+"(\w+)"\}', text, re.I)}   # weapons kept in the inventory and mounted on a place
    for m in re.finditer(r'\{place\s+"(\w+)"', text, re.I):
        blk = text[m.start():_blk(text, m.start()) + 1]
        w, b = re.search(r'\{weapon\s+"([\w\-]+)"', blk, re.I), re.search(r'\{LinkBone\s+"([^"]+)"', blk, re.I)
        w = w.group(1).lower() if w else users.get(m.group(1).lower())
        while w and ('inv', w) not in pk.base and '_' in w: w = w.rsplit('_', 1)[0]      # variants ("_left", "_100" belt) share one model
        if w and b and ('inv', w) in pk.base and b.group(1).lower() in low:
            bxf = bn[low[b.group(1).lower()]][0]
            wp, wbn = entity_parts(pk, 'inv', pk.base[('inv', w)], bxf, offset)
            parts += wp
            g = re.search(r'\{gunner\s+"(\w+)"', blk, re.I); h = next((k for k in wbn if k.lower() == 'handle'), None)
            if g and h:                                         # where this gun's grip is, for the man who serves it
                R0 = next(iter(wbn.values()))[0][0]
                grips[g.group(1).lower()] = _compose(_compose(wbn[h][0], ([[R0[j][i] for j in range(3)] for i in range(3)], [0, 0, 0])), bxf)[1]
    if crew and nat:
        anms = {}                                           # boarder animation name -> seat animation file
        for m in re.finditer(r'\{anm\s+"(\w+)"', text, re.I):
            e = re.search(r'\{end\s+"([\w\-]+)"', text[m.start():_blk(text, m.start()) + 1], re.I)
            if e: anms.setdefault(m.group(1).lower(), e.group(1).lower())
        names = list(crew[1])
        for m in re.finditer(r'\("(\w+)"[^\n]*?place\((\w+)\)[^\n]*', text):
            if not names: break
            line, macro = m.group(0), m.group(1).lower()
            if 'seat' in macro or 'passenger' in macro: continue
            arg = lambda k: (re.search(r'\b' + k + r'\((\w+)\)', line) or [None, None])[1]
            bone = arg('bone') or (m.group(2) if 'visible' in macro else None)       # a place linked to a bone shows its man
            a = anms.get((arg('animation') or arg('anm_left') or arg('anm') or '').lower())
            if not bone or bone.lower() not in low or a not in pk.anm_index: continue
            parts += soldier(pk, nat, names.pop(0), crew[0], offset, xf=bn[low[bone.lower()]][0], anim=pk.anm_index[a], grip=grips.get(m.group(2).lower()))
    return parts

def build(pk, parts, tex_size=TEX_SIZE):
    """parts -> glb bytes (or None)"""
    groups = {}
    for k, path, (R, t), off, own_dir, pose in parts:
        if not pk.has(k, path): continue
        flip = (R[0][0] * (R[1][1] * R[2][2] - R[1][2] * R[2][1]) - R[0][1] * (R[1][0] * R[2][2] - R[1][2] * R[2][0]) + R[0][2] * (R[1][0] * R[2][1] - R[1][1] * R[2][0])) < 0
        for mat, P, N, U, I, skin in read_ply(pk.read(k, path)):
            mtl = posixpath.join(own_dir, mat)                         # the entity's own material (uniform variant) first
            if not pk.has(k, mtl): mtl = posixpath.join(posixpath.dirname(path), mat)
            g = groups.setdefault((k, mtl), ([], [], [], []))
            base = len(g[0]); used = sorted(set(I)); remap = {v: n + base for n, v in enumerate(used)}
            for v in used:
                p = P[v]; w = [sum(p[c] * R[c][j] for c in range(3)) + t[j] for j in range(3)]
                q = [sum(N[v][c] * R[c][j] for c in range(3)) for j in range(3)] if N else None
                if pose and skin:                                   # linear blend skinning: rest pose -> animation pose
                    names, lst, wts = skin; ws, bi = wts[v]; ws = list(ws) + [1 - sum(ws)]
                    acc, accn, tot = [0, 0, 0], [0, 0, 0], 0
                    for wgt, b_i in zip(ws, bi):
                        if wgt <= 0 or b_i >= len(lst) or not 0 < lst[b_i] <= len(names): continue
                        nm = names[lst[b_i] - 1]
                        if nm not in pose[0]: continue
                        (Rr, tr), (Rp, tp) = pose[0][nm], pose[1][nm]
                        loc = [sum((w[c] - tr[c]) * Rr[j][c] for c in range(3)) for j in range(3)]       # into the bone's rest frame
                        for j in range(3): acc[j] += wgt * (sum(loc[c] * Rp[c][j] for c in range(3)) + tp[j])
                        if q:
                            ln = [sum(q[c] * Rr[j][c] for c in range(3)) for j in range(3)]
                            for j in range(3): accn[j] += wgt * sum(ln[c] * Rp[c][j] for c in range(3))
                        tot += wgt
                    if tot > 0:
                        w = [x / tot for x in acc]
                        if q: q = accn
                    else: STATS['unskinned'] = STATS.get('unskinned', 0) + 1
                w = [w[j] + off[j] for j in range(3)]
                g[0].append((w[0] / SCALE, w[2] / SCALE, w[1] / SCALE))           # game units (5 cm, z up, left-handed) -> glTF metres (y up, right-handed)
                if N:
                    L = math.sqrt(sum(x * x for x in q)) or 1
                    g[1].append((q[0] / L, q[2] / L, q[1] / L))
                else: g[1].append((0.0, 1.0, 0.0))                     # keep the group's arrays in step when one mesh has no normals / UVs
                g[2].append(U[v] if U else (0.0, 0.0))
            tri = [remap[v] for v in I]
            if N:                                                   # wind every triangle to agree with its vertex normals (mirrored parts and bones come out reversed)
                GP, GN = g[0], g[1]
                for c in range(0, len(tri) - 2, 3):
                    i0, i1, i2 = tri[c], tri[c + 1], tri[c + 2]; A, B, C = GP[i0], GP[i1], GP[i2]
                    ux, uy, uz = B[0] - A[0], B[1] - A[1], B[2] - A[2]; vx, vy, vz = C[0] - A[0], C[1] - A[1], C[2] - A[2]
                    n0, n1, n2 = GN[i0], GN[i1], GN[i2]
                    if (uy * vz - uz * vy) * (n0[0] + n1[0] + n2[0]) + (uz * vx - ux * vz) * (n0[1] + n1[1] + n2[1]) + (ux * vy - uy * vx) * (n0[2] + n1[2] + n2[2]) < 0:
                        tri[c + 1], tri[c + 2] = i2, i1
            elif flip:
                for c in range(0, len(tri) - 2, 3): tri[c + 1], tri[c + 2] = tri[c + 2], tri[c + 1]
            g[3].extend(tri)
    if not groups: return None
    return glb([(pk.texture(k, m, tex_size), P, N if len(N) == len(P) else None, U if len(U) == len(P) else None, I) for (k, m), (P, N, U, I) in groups.items()])

def quat_to_rows(x, y, z):
    """compressed quaternion (w >= 0 implied) -> rotation in row-vector form"""
    w = math.sqrt(max(0.0, 1 - x * x - y * y - z * z))
    M = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
         [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
         [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    return M if os.environ.get('QCONV') == 'B' else [[M[j][i] for j in range(3)] for i in range(3)]

def read_anm(b, frame=0):
    """EANM animation -> {bone: (position or None, rotation rows or None)} at the given frame (frames are deltas)"""
    i = 8; state = {}
    if b[:4] != b'EANM' or b[i:i + 4] != b'FRMS': return state
    i += 8
    n = struct.unpack_from('<I', b, i + 4)[0]; i += 8; names = []
    for _ in range(n):
        L = struct.unpack_from('<I', b, i)[0]; names.append(b[i + 4:i + 4 + L].decode('latin1')); i += 4 + L
    f = 0
    while b[i:i + 4] == b'FRM2' and f <= frame:
        cnt = b[i + 6]; i += 7; ok = True
        new = dict(state)
        for _ in range(cnt):
            bone, flags = b[i], struct.unpack_from('<H', b, i + 1)[0]; i += 3
            if bone >= len(names) or flags & ~0x0f: ok = False; break
            pos, rot = new.get(names[bone], (None, None))
            if flags & 1: pos = struct.unpack_from('<3f', b, i); i += 12
            if flags & 2: rot = quat_to_rows(*struct.unpack_from('<3f', b, i)); i += 12
            new[names[bone]] = (pos, rot)
        if not ok or (i < len(b) and b[i:i + 4] != b'FRM2'): break       # unknown data: keep the last good frame
        state = new; f += 1
    return state

MIN_BACK = 14        # game units (5 cm): shorter weapons are pistols, kept in the holster
IDLE = os.environ.get('IDLE', 'properties/animation/human/idle/gun/5_anim_idle_gun_2hand.anm')

def soldier(pk, nat, breed_name, era, offset, variant=0, xf=None, anim=None, grip=None):
    """parts for one soldier: skinned body posed with the game's standing idle, helmet on the head, weapon in the right hand"""
    path = None
    for e in [era, 'mid', 'early', 'late', '']:
        cand = 'set/breed/mp/%s/%s%s.set' % (nat, e + '/' if e else '', breed_name)
        if pk.has('gl', cand): path = cand; break
    if not path: return []
    br = strip(pk.read('gl', path).decode('utf-8', 'replace'))
    skin = re.search(r'\{skin "([^"]+)"', br)
    d = skin and pk.base.get(('hum', skin.group(1).lower()))
    if not d: return []
    parts, bn = entity_parts(pk, 'hum', d, None, offset, lod=HUMAN_LOD)
    rest = {k: v[0] for k, v in bn.items()}
    anm = pk.anim(anim, 0) if anim else pk.anim(IDLE, variant * 45)       # a seat animation (crew in a vehicle) or the standing idle
    posed = {}
    for name, v in bn.items():                       # parents come first
        R, t = v[3]; pos, rot = anm.get(name, (None, None))
        if rot and _det(R) < 0:                      # mirrored bone (left leg): animations store a pure rotation, the mirror comes from the rest pose
            cands = [[[-x if (i if rows else j) == k else x for j, x in enumerate(r)] for i, r in enumerate(rot)] for rows in (1, 0) for k in range(3)]
            rot = min(cands, key=lambda M: sum((M[i][j] - R[i][j]) ** 2 for i in range(3) for j in range(3)))
        local = (rot or R, list(pos) if pos else t)
        posed[name] = _compose(local, posed[v[2]]) if v[2] in posed else local
    if xf: posed = {k: _compose(v, xf) for k, v in posed.items()}      # seated on a vehicle bone
    if grip and 'palm1r' in posed and 'palm1l' in posed:
        # a gunner: the game snaps his hands onto the gun while playing; here the whole man is slid sideways so they meet the grips
        d = [grip[j] - (posed['palm1r'][1][j] + posed['palm1l'][1][j]) / 2 for j in range(3)]; d[2] = 0
        L = math.sqrt(d[0] ** 2 + d[1] ** 2)
        if L > 14: d = [c * 14 / L for c in d]
        posed = {k: (R, [t[j] + d[j] for j in range(3)]) for k, (R, t) in posed.items()}
    parts = [p[:5] + ((rest, posed),) for p in parts]
    helm = re.search(r'\{head\s+"?([\w.\-]+)"?\}', br)
    if helm and ('inv', helm.group(1).lower()) in pk.base and 'head' in posed:
        parts += entity_parts(pk, 'inv', pk.base[('inv', helm.group(1).lower())], posed['head'], offset, lod=HUMAN_LOD)[0]
    # weapon in hands: the first loaded weapon, else the first item that is a weapon
    weapons = loadout(pk, br)
    if weapons and 'right_hand' in posed and not anim:
        gb = bn.get('gun_back')                       # the idle animation tilts this bone for a slung rifle; a fuel tank sits upright (rest pose)
        hp, hb = entity_parts(pk, 'inv', pk.base[('inv', weapons[0])], posed['right_hand'], offset, lod=HUMAN_LOD,
                              back=_compose(gb[3], posed[gb[2]]) if gb and gb[2] in posed else None)
        parts += hp
        # a second long weapon (bazooka, AT rifle, MG...) is slung on the back
        spare = next((w for w in weapons[1:] if w != weapons[0] and pk.length('inv', pk.base[('inv', w)]) >= MIN_BACK), None)
        if spare and 'gun_back' in posed and 'tank_back' not in hb:
            parts += entity_parts(pk, 'inv', pk.base[('inv', spare)], posed['gun_back'], offset, lod=HUMAN_LOD)[0]
    return parts

def _blk_paren(t, i):
    """index of the ')' closing the '(' at t[i]"""
    d = 0
    for j in range(i, len(t)):
        if t[j] == '(': d += 1
        elif t[j] == ')':
            d -= 1
            if d == 0: return j
    return len(t)

def loadout(pk, breed_text):
    """weapons of a breed, the one in hands first: the inventory's {in_hands N} item, then the other weapons"""
    items = [(m.group(1).lower(), bool(m.group(2))) for m in re.finditer(r'\{item "([\w\-]+)[^"]*"\s*(filling|filled)?', breed_text)]
    ok = lambda n: ('inv', n) in pk.base and not re.search(r'grenade|knife|mine', n)
    loaded = [n for n, f in items if f and ok(n)] + [n for n, f in items if not f and ok(n) and '/-weapon/' in pk.base[('inv', n)]]     # single-shot launchers carry no magazine
    ih = re.search(r'\{in_hands\s+(\d+)', breed_text)
    held = items[int(ih.group(1))][0] if ih and int(ih.group(1)) < len(items) else None
    if held not in [n for n, f in items if f and ok(n)]: held = loaded[0] if loaded else None      # binoculars in hand: show the man's gun instead
    return ([held] if held else []) + [n for n in loaded if n != held]

def _det(R): return R[0][0] * (R[1][1] * R[2][2] - R[1][2] * R[2][1]) - R[0][1] * (R[1][0] * R[2][2] - R[1][2] * R[2][0]) + R[0][2] * (R[1][0] * R[2][1] - R[1][1] * R[2][0])

def strip(t): return re.sub(r';[^\n]*', '', t)

def main():
    game, nat = sys.argv[1], sys.argv[2]
    repo = sys.argv[3] if len(sys.argv) > 3 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    only = set(sys.argv[4].split(',')) if len(sys.argv) > 4 else None
    load = lambda f: (lambda s: json.loads(s[s.index('{'):s.rindex('}') + 1]))(open(os.path.join(repo, 'doota', f), encoding='utf-8').read())
    units = load('units_%s.js' % nat)
    tree = {n['id'] for n in load('tree_%s.js' % nat)['nodes']}
    try: squads = load('data_squads_%s.js' % nat)['squads']
    except Exception: squads = {}
    pk = Paks(game)
    out_dir = os.path.join(repo, 'models', nat); os.makedirs(out_dir, exist_ok=True)
    done, failed, total = [], [], 0
    jobs = [(u, 'vehicle') for u in units] + [(s, 'squad') for s in squads if s in tree]
    cs = strip(pk.read('gl', 'set/multiplayer/units/conquest/units_%s.set' % nat).decode('utf-8', 'replace'))
    crews = {}                                          # unit -> (period, [crew breed, ...])
    for m in re.finditer(r'\{"([\w\-]+)"\s*\("vehicle\d*"[^\n]*?period\((\w+)\)([^\n]*)', cs):
        crews[m.group(1).lower()] = (m.group(2), [b for b, n in re.findall(r'crew\d*\((\w+):(\d+)\)', m.group(3)) for _ in range(int(n))])
    def row(names, era, x0, y0, cols=6):                # soldiers in rows of six, 1.4 m apart (game units: 5 cm), facing +x
        out = []
        for n, name in enumerate(names):
            out += soldier(pk, nat, name, era, (x0 - (n // cols) * 28, y0 + (n % cols - (min(len(names), cols) - 1) / 2) * 28, 0), n % 4)
        return out
    for uid, kind in jobs:
        if only and uid not in only: continue
        if kind == 'vehicle':
            d = pk.base.get(('veh', uid.lower()))
            crew = crews.get(uid.lower())
            cannon = (units[uid].get('mobility') or {}).get('kind') == 'cannon'
            parts = vehicle_parts(pk, d, nat=nat, crew=None if cannon else crew) if d else []
            if parts and crew and crew[1] and (units[uid].get('mobility') or {}).get('kind') == 'cannon':     # guns, MGs, mortars: the crew stands beside the piece
                lo, hi = pk.bounds(parts)
                parts += row(crew[1][:8], crew[0], lo[0] - 24, (lo[1] + hi[1]) / 2)     # behind the trail
        else:
            era = (re.search(r'_(early|mid|late)', uid) or [None, ''])[1]
            members = [u['unit_name'] for u in squads[uid]['units'] for _ in range(u.get('entity_count', 1))][:12]
            veh = pk.base.get(('veh', str(squads[uid].get('vehicle') or '').lower()))
            vparts = vehicle_parts(pk, veh) if veh else []       # its men stand beside it
            if vparts:                                  # squad with its transport (or weapon): the vehicle stands next to the men
                lo, hi = pk.bounds(vparts); half = (min(len(members), 6) - 1) * 14
                parts = [p[:3] + ((0, 0, 0),) + p[4:] for p in vparts] + row(members, era, hi[0] - 14, lo[1] - 30 - half)
            else:
                parts = row(members, era, 0, 0)
        data = build(pk, parts, HUMAN_TEX if kind == 'squad' else TEX_SIZE) if parts else None
        if not data: failed.append(uid); continue
        with open(os.path.join(out_dir, uid + '.glb'), 'wb') as f: f.write(data)
        total += len(data); done.append(uid)
    if STATS: print('stats', STATS)
    print('models', len(done), '| total %.1f MB' % (total / 1e6), '| no model', failed)

if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Convert the game's vehicle / gun models to small .glb files for the 3D preview.

Usage: python3 tools/extract_models.py "<game dir>" <nation> [repo dir]
Run extract_tree.py and extract_units.py first. Writes models/<nation>/<unit>.glb.
Reads the GEM2 .ply meshes (EPLY), places them with the bone transforms from the .mdl,
and embeds the diffuse texture (downscaled JPEG). Uses the lower-detail LOD when there is one.
"""
import sys, os, re, io, json, struct, zipfile, posixpath, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from armor import _blk, bones, _compose
from PIL import Image

TEX_SIZE = 512
SCALE = 20          # game units are 5 cm
SKIP = re.compile(r'enumerator|number|hole|fx|_broken|_destroyed|crash', re.I)

def read_ply(b):
    """-> list of (material, positions, normals, uvs, indices)"""
    if b[:4] != b'EPLY': return []
    i, meshes, verts, idx = 4, [], None, None
    while i + 4 <= len(b):
        tag = b[i:i + 4]; i += 4
        if tag == b'BNDS': i += 24
        elif tag == b'SKIN':                                    # skinned mesh (tracks): list of bone names
            n = struct.unpack_from('<I', b, i)[0]; i += 4
            for _ in range(n): i += 1 + b[i]
        elif tag == b'MESH':
            _, first, count, _ = struct.unpack_from('<4I', b, i); i += 16
            if not b[i + 1:i + 1 + b[i]].lower().endswith(b'.mtl'): i += 4     # optional RGBA colour before the material name
            n = b[i]; mat = b[i + 1:i + 1 + n].decode('latin1'); i += 1 + n
            if b[i:i + 4] not in (b'MESH', b'VERT', b'INDX', b'SKIN', b'BNDS'):   # skinned: bone index list
                i += 1 + b[i]
            meshes.append((mat, first, count))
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
        if all(0.95 < math.sqrt(sum(c * c for c in v)) < 1.05 for v in sample):
            nofs = o; break
    nrm = [struct.unpack_from('<3f', b, off + k * stride + nofs) for k in range(n)] if nofs is not None else None
    uofs = (nofs + 12) if nofs is not None else None
    uv = [struct.unpack_from('<2f', b, off + k * stride + uofs) for k in range(n)] if uofs is not None and uofs + 8 <= stride else None
    out = []
    for mat, first, count in meshes or [('', 0, len(idx) // 3)]:
        out.append((mat, pos, nrm, uv, idx[first * 3:(first + count) * 3]))
    return out

def mdl_parts(mdl):
    """-> list of (ply file, affine to vehicle space)"""
    parts = []
    for name, (xf, own) in bones(mdl).items():
        if SKIP.search(name): continue
        lod = re.search(r'\{LODView', own, re.I)
        plain = own[:lod.start()] + own[_blk(own, lod.start()) + 1:] if lod else own
        files = re.findall(r'\{VolumeView "([^"]+\.ply)"', plain, re.I)
        stems = {re.sub(r'_lod\d+(?=\.ply$)', '', f, flags=re.I) for f in files}
        if len(stems) < len(files):           # all LODs listed plainly (humans): take _lod1, else the base mesh
            files = [next((f for f in files if f.lower() == st[:-4].lower() + '_lod1.ply'), st) for st in sorted(stems)]
        if lod:
            alts = re.findall(r'\{VolumeView "([^"]+\.ply)"', own[lod.start():_blk(own, lod.start())], re.I)
            if alts: files.append(alts[1] if len(alts) > 1 else alts[0])     # lower-detail LOD
        parts += [(f, xf) for f in files]
    return parts

def glb(groups):
    """groups: list of (jpeg bytes or None, positions, normals, uvs, indices) -> .glb bytes"""
    bins, views, accs, meshes, mats, texs, imgs = bytearray(), [], [], [], [], [], []
    def add(data, target=None):
        while len(bins) % 4: bins.append(0)
        views.append({'buffer': 0, 'byteOffset': len(bins), 'byteLength': len(data), **({'target': target} if target else {})})
        bins.extend(data); return len(views) - 1
    prims = []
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
            imgs.append({'bufferView': add(tex), 'mimeType': 'image/jpeg'}); texs.append({'source': len(imgs) - 1})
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
        self.base = {}
        for k in ('veh', 'hum', 'inv'):
            for n in self.names[k]:
                if n.endswith('.def'): self.base.setdefault((k, posixpath.basename(n)[:-4].lower()), n)
        self.tex = [zipfile.ZipFile(os.path.join(r, 'texture', 'common', f)) for f in ('_vehicle.pak', '_hum.pak', '_weapon.pak', '_military.pak', 'common.pak')]
        self.texnames = [set(t.namelist()) for t in self.tex]
        self.tex_cache = {}
    def read(self, k, n): return self.z[k].read(n)
    def has(self, k, n): return n in self.names[k]
    def texture(self, k, mtl_path):
        if mtl_path in self.tex_cache: return self.tex_cache[mtl_path]
        jpg = None
        if self.has(k, mtl_path):
            m = re.search(r'\{diffuse "\$/([^"]+)"', self.read(k, mtl_path).decode('latin1'))
            if m:
                p = m.group(1).lstrip('/').lower() + '.dds'
                for t, names in zip(self.tex, self.texnames):
                    hit = p if p in names else next((n for n in names if n.lower() == p), None)
                    if hit:
                        try:
                            im = Image.open(io.BytesIO(t.read(hit))).convert('RGB'); im.thumbnail((TEX_SIZE, TEX_SIZE))
                            buf = io.BytesIO(); im.save(buf, 'JPEG', quality=80); jpg = buf.getvalue()
                        except Exception:
                            pass
                        break
        self.tex_cache[mtl_path] = jpg; return jpg

def entity_parts(pk, k, def_path, xf=None, offset=(0, 0, 0)):
    """parts of a game entity: list of (pak, ply path, affine, offset); also returns the bone table"""
    folder = posixpath.dirname(def_path)
    text = pk.read(k, def_path).decode('utf-8', 'replace')
    inc = [text] + [pk.read(k, posixpath.join(folder, f)).decode('utf-8', 'replace') for f in re.findall(r'\(include\s+"([^"/\\][^"]*)"', text) if pk.has(k, posixpath.join(folder, f))]
    mdl = next((m for t in inc for m in re.findall(r'\{extension "([^"]+\.mdl)"', t, re.I)), None)
    if not mdl or not pk.has(k, posixpath.join(folder, mdl)): return [], {}
    text = pk.read(k, posixpath.join(folder, mdl)).decode('utf-8', 'replace')
    out = []
    for ply, a in mdl_parts(text):
        out.append((k, posixpath.normpath(posixpath.join(folder, ply)), _compose(a, xf) if xf else a, offset, folder))
    return out, bones(text)

def build(pk, parts):
    """parts -> glb bytes (or None)"""
    groups = {}
    for k, path, (R, t), off, own_dir in parts:
        if not pk.has(k, path): continue
        flip = (R[0][0] * (R[1][1] * R[2][2] - R[1][2] * R[2][1]) - R[0][1] * (R[1][0] * R[2][2] - R[1][2] * R[2][0]) + R[0][2] * (R[1][0] * R[2][1] - R[1][1] * R[2][0])) < 0
        for mat, P, N, U, I in read_ply(pk.read(k, path)):
            mtl = posixpath.join(own_dir, mat)                         # the entity's own material (uniform variant) first
            if not pk.has(k, mtl): mtl = posixpath.join(posixpath.dirname(path), mat)
            g = groups.setdefault((k, mtl), ([], [], [], []))
            base = len(g[0]); used = sorted(set(I)); remap = {v: n + base for n, v in enumerate(used)}
            for v in used:
                p = P[v]; w = [sum(p[c] * R[c][j] for c in range(3)) + t[j] + off[j] for j in range(3)]
                g[0].append((w[0] / SCALE, w[2] / SCALE, -w[1] / SCALE))          # game z-up units (5 cm) -> glTF y-up metres
                if N:
                    n = N[v]; q = [sum(n[c] * R[c][j] for c in range(3)) for j in range(3)]
                    L = math.sqrt(sum(x * x for x in q)) or 1
                    g[1].append((q[0] / L, q[2] / L, -q[1] / L))
                if U: g[2].append(U[v])
            tri = [remap[v] for v in I]
            if flip:
                for c in range(0, len(tri) - 2, 3): tri[c + 1], tri[c + 2] = tri[c + 2], tri[c + 1]
            g[3].extend(tri)
    if not groups: return None
    return glb([(pk.texture(k, m), P, N if len(N) == len(P) else None, U if len(U) == len(P) else None, I) for (k, m), (P, N, U, I) in groups.items()])

def soldier(pk, nat, breed_name, era, offset):
    """parts for one soldier: body (skinned, rest pose), helmet on the head bone, main weapon on the back"""
    path = None
    for e in [era, 'mid', 'early', 'late', '']:
        cand = 'set/breed/mp/%s/%s%s.set' % (nat, e + '/' if e else '', breed_name)
        if e is not None and pk.has('gl', cand): path = cand; break
    if not path: return []
    br = strip(pk.read('gl', path).decode('utf-8', 'replace'))
    skin = re.search(r'\{skin "([^"]+)"', br)
    if not skin: return []
    d = pk.base.get(('hum', skin.group(1).lower()))
    if not d: return []
    parts, bn = entity_parts(pk, 'hum', d, None, offset)
    world = {k: v[0] for k, v in bn.items()}
    helm = re.search(r'\{head\s+"?([\w.\-]+)"?\}', br)
    if helm and ('inv', helm.group(1).lower()) in pk.base and 'head' in world:
        parts += entity_parts(pk, 'inv', pk.base[('inv', helm.group(1).lower())], world['head'], offset)[0]
    gun = re.search(r'\{item "([\w\-]+)[^"]*"\s+filling', br) or re.search(r'\{item "([\w\-]+)"\s*\}', br)
    if gun and ('inv', gun.group(1).lower()) in pk.base and 'gun_back' in world:
        parts += entity_parts(pk, 'inv', pk.base[('inv', gun.group(1).lower())], world['gun_back'], offset)[0]
    return parts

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
    for uid, kind in jobs:
        if only and uid not in only: continue
        if kind == 'vehicle':
            d = pk.base.get(('veh', uid.lower()))
            parts = entity_parts(pk, 'veh', d)[0] if d else []
        else:
            era = (re.search(r'_(early|mid|late)', uid) or [None, ''])[1]
            members = [u['unit_name'] for u in squads[uid]['units'] for _ in range(u.get('entity_count', 1))][:12]
            parts, cols = [], 6
            for n, name in enumerate(members):     # rows of six, 1.4 m apart (game units: 5 cm)
                parts += soldier(pk, nat, name, era, (-(n // cols) * 28, (n % cols - (min(len(members), cols) - 1) / 2) * 28, 0))
        data = build(pk, parts) if parts else None
        if not data: failed.append(uid); continue
        with open(os.path.join(out_dir, uid + '.glb'), 'wb') as f: f.write(data)
        total += len(data); done.append(uid)
    print('models', len(done), '| total %.1f MB' % (total / 1e6), '| no model', failed)

if __name__ == '__main__':
    main()

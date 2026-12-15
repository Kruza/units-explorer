#!/usr/bin/env python3
"""Convert the game's vehicle / gun models to small .glb files for the 3D preview.

Usage: python3 tools/extract_models.py "<game dir>" <nation> [repo dir]
Run extract_tree.py and extract_units.py first. Writes models/<nation>/<unit>.glb.
Reads the GEM2 .ply meshes (EPLY), places them with the bone transforms from the .mdl,
and embeds the diffuse texture (downscaled JPEG). Uses the lower-detail LOD when there is one.
"""
import sys, os, re, io, json, struct, zipfile, posixpath, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from armor import _blk, _affine, _compose, ID
from PIL import Image

TEX_SIZE = 512
SKIP = re.compile(r'enumerator|number|hole|fx|_broken|_destroyed|crash', re.I)

def read_ply(b):
    """-> list of (material, positions, normals, uvs, indices)"""
    if b[:4] != b'EPLY': return []
    i, meshes, verts, idx = 4, [], None, None
    while i + 4 <= len(b):
        tag = b[i:i + 4]; i += 4
        if tag == b'BNDS': i += 24
        elif tag == b'MESH':
            _, first, count, _ = struct.unpack_from('<4I', b, i); i += 16 + 4
            n = b[i]; mat = b[i + 1:i + 1 + n].decode('latin1'); i += 1 + n
            meshes.append((mat, first, count))
        elif tag == b'VERT':
            n, stride, _ = struct.unpack_from('<IHH', b, i); i += 8
            verts = (n, stride, i); i += n * stride
        elif tag == b'INDX':
            n = struct.unpack_from('<I', b, i)[0]; i += 4
            idx = struct.unpack_from('<%dH' % n, b, i); i += 2 * n
        elif tag == b'SKIN':
            break          # skinned parts (crew etc.) are not needed
        else:
            break
    if not verts or not idx: return []
    n, stride, off = verts
    pos = [struct.unpack_from('<3f', b, off + k * stride) for k in range(n)]
    nrm = [struct.unpack_from('<3f', b, off + k * stride + 12) for k in range(n)] if stride >= 24 else None
    uv = [struct.unpack_from('<2f', b, off + k * stride + 24) for k in range(n)] if stride >= 32 else None
    out = []
    for mat, first, count in meshes or [('', 0, len(idx) // 3)]:
        out.append((mat, pos, nrm, uv, idx[first * 3:(first + count) * 3]))
    return out

def mdl_parts(mdl):
    """-> list of (ply file, affine to vehicle space)"""
    parts = []
    def view(body):
        lod = re.search(r'\{LODView(.*)', body, re.S)
        names = re.findall(r'\{VolumeView "([^"]+\.ply)"', body[:lod.start()] if lod else body)
        if lod:
            b = lod.group(1)[:_blk('{' + lod.group(1), 0)]
            alts = re.findall(r'\{VolumeView "([^"]+\.ply)"', b)
            if alts: names.append(alts[1] if len(alts) > 1 else alts[0])     # lower-detail LOD
        return names
    def walk(i, end, parent):
        last = -1
        for m in re.finditer(r'\{bone "(\w+)"', mdl[i:end]):
            st = i + m.start()
            if st < last: continue                    # inside a sibling already handled (it recurses itself)
            e = _blk(mdl, st); last = e
            body = mdl[st + len(m.group(0)):e]
            xf = _compose(_affine(body) or ID, parent)
            own = body
            for c in re.finditer(r'\{bone "', body):            # cut child bones out of this bone's own text
                own = own.replace(body[c.start():_blk(body, c.start()) + 1], '')
            if not SKIP.search(m.group(1)):
                for f in view(own): parts.append((f, xf))
            walk(st + len(m.group(0)), e, xf)
    sk = mdl.find('{skeleton')
    if sk >= 0: walk(sk + 1, _blk(mdl, sk), ID)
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

def main():
    game, nat = sys.argv[1], sys.argv[2]
    repo = sys.argv[3] if len(sys.argv) > 3 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    js = open(os.path.join(repo, 'doota', 'units_%s.js' % nat), encoding='utf-8').read()
    units = json.loads(js[js.index('{'):js.rindex('}') + 1])
    vz = zipfile.ZipFile(os.path.join(game, 'resource', 'entity', '-vehicle.pak')); names = set(vz.namelist())
    tz = zipfile.ZipFile(os.path.join(game, 'resource', 'texture', 'common', '_vehicle.pak')); tnames = set(tz.namelist())
    defs = {}
    for n in names:
        if n.endswith('.def'): defs.setdefault(posixpath.basename(n)[:-4], n)
    out_dir = os.path.join(repo, 'models', nat); os.makedirs(out_dir, exist_ok=True)
    tex_cache, done, failed, total = {}, [], [], 0

    def texture(folder, mtl):
        key = posixpath.join(folder, mtl)
        if key in tex_cache: return tex_cache[key]
        jpg = None
        if key in names:
            m = re.search(r'\{diffuse "\$/([^"]+)"', vz.read(key).decode('latin1'))
            if m:
                p = m.group(1).lstrip('/') + '.dds'
                if p in tnames:
                    try:
                        im = Image.open(io.BytesIO(tz.read(p))).convert('RGB')
                        im.thumbnail((TEX_SIZE, TEX_SIZE))
                        buf = io.BytesIO(); im.save(buf, 'JPEG', quality=80); jpg = buf.getvalue()
                    except Exception:
                        jpg = None
        tex_cache[key] = jpg; return jpg

    for uid in units:
        if uid not in defs: continue
        folder = posixpath.dirname(defs[uid])
        text = vz.read(defs[uid]).decode('utf-8', 'replace')
        inc = [text] + [vz.read(posixpath.join(folder, f)).decode('utf-8', 'replace') for f in re.findall(r'\(include\s+"([^"/\\][^"]*)"', text) if posixpath.join(folder, f) in names]
        mdl_name = next((m for t in inc for m in re.findall(r'\{extension "([^"]+\.mdl)"', t, re.I)), None)
        if not mdl_name or posixpath.join(folder, mdl_name) not in names:
            failed.append(uid); continue
        groups = {}
        for ply, (R, t) in mdl_parts(vz.read(posixpath.join(folder, mdl_name)).decode('utf-8', 'replace')):
            path = posixpath.join(folder, ply)
            if path not in names: continue
            flip = (R[0][0] * (R[1][1] * R[2][2] - R[1][2] * R[2][1]) - R[0][1] * (R[1][0] * R[2][2] - R[1][2] * R[2][0]) + R[0][2] * (R[1][0] * R[2][1] - R[1][1] * R[2][0])) < 0
            for mat, P, N, U, I in read_ply(vz.read(path)):
                g = groups.setdefault(mat, ([], [], [], []))
                base = len(g[0])
                used = sorted(set(I)); remap = {v: k + base for k, v in enumerate(used)}
                for v in used:
                    p = P[v]; w = [sum(p[k] * R[k][j] for k in range(3)) + t[j] for j in range(3)]
                    g[0].append((w[0] / 10, w[2] / 10, -w[1] / 10))          # game z-up decimetres -> glTF y-up metres
                    if N:
                        n = N[v]; q = [sum(n[k] * R[k][j] for k in range(3)) for j in range(3)]
                        L = math.sqrt(sum(x * x for x in q)) or 1
                        g[1].append((q[0] / L, q[2] / L, -q[1] / L))
                    if U: g[2].append(U[v])
                tri = [remap[v] for v in I]
                if flip:
                    for k in range(0, len(tri) - 2, 3): tri[k + 1], tri[k + 2] = tri[k + 2], tri[k + 1]
                g[3].extend(tri)
        if not groups:
            failed.append(uid); continue
        data = glb([(texture(folder, m), P, N if len(N) == len(P) else None, U if len(U) == len(P) else None, I) for m, (P, N, U, I) in groups.items()])
        with open(os.path.join(out_dir, uid + '.glb'), 'wb') as f: f.write(data)
        total += len(data); done.append(uid)
    print('models', len(done), '| total %.1f MB' % (total / 1e6), '| no model', failed)

if __name__ == '__main__':
    main()

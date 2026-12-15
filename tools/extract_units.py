#!/usr/bin/env python3
"""Build doota/units_<nation>.js (vehicle / gun stats for the info card) from the Gates of Hell game files.

Usage: python3 tools/extract_units.py "<game dir>" <nation> [repo dir]
Run tools/extract_tree.py first: unit ids are taken from doota/tree_<nation>.js.
"""
import sys, os, re, json, zipfile, posixpath
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import armor

def strip_comments(s):
    return re.sub(r';[^\n]*', '', s)

def block(s, start):
    """Balanced {...} block starting at index of '{'."""
    d = 0
    for i in range(start, len(s)):
        if s[i] == '{': d += 1
        elif s[i] == '}':
            d -= 1
            if d == 0: return s[start:i + 1]
    return s[start:]

def paren(s, start):
    """Balanced (...) starting at index of '('."""
    d = 0
    for i in range(start, len(s)):
        if s[i] == '(': d += 1
        elif s[i] == ')':
            d -= 1
            if d == 0: return s[start:i + 1]
    return s[start:]

def expand(t, defines, depth=4):
    """Inline preset macro calls ("name" a(1) b(2)) with %a/%b substituted."""
    for _ in range(depth):
        out, i, hit = [], 0, False
        for m in re.finditer(r'\("([^"]+)"', t):
            if m.start() < i or m.group(1) not in defines: continue
            call = paren(t, m.start()); a = args(call[len(m.group(0)):])
            body = re.sub(r'%(\w+)', lambda x: a.get(x.group(1), x.group(0)), defines[m.group(1)])
            out += [t[i:m.start()], body]; i = m.start() + len(call); hit = True
        t = ''.join(out) + t[i:]
        if not hit: break
    return t

def args(s):
    return {k: v for k, v in re.findall(r'(\w+)\(([^()]*)\)', s)}

def num(v):
    try:
        f = float(v); return int(f) if f == int(f) else f
    except (TypeError, ValueError):
        return None

def main():
    game, nat = sys.argv[1], sys.argv[2]
    repo = sys.argv[3] if len(sys.argv) > 3 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    js = open(os.path.join(repo, 'doota', 'tree_%s.js' % nat), encoding='utf-8').read()
    ids = [n['id'] for n in json.loads(js[js.index('{'):js.rindex('}') + 1])['nodes']]

    gl = zipfile.ZipFile(os.path.join(game, 'resource', 'gamelogic.pak'))
    vz = zipfile.ZipFile(os.path.join(game, 'resource', 'entity', '-vehicle.pak'))
    vnames = set(vz.namelist())
    defs = {}
    for n in vnames:
        if n.endswith('.def'): defs.setdefault(posixpath.basename(n)[:-4], n)
    stuff, defines = {}, {}
    for n in gl.namelist():
        if n.startswith('set/stuff/') and not n.endswith('/'):
            b = posixpath.basename(n)
            stuff.setdefault(b, n)
            if '.' in b[1:]: stuff.setdefault(b.rsplit('.', 1)[0], n)
            if b.endswith('.pattern'): stuff.setdefault('pattern ' + b[:-8], n)
            if b.startswith('.'):          # preset macros: (define "name" ...)
                t = strip_comments(gl.read(n).decode('utf-8', 'replace'))
                for m in re.finditer(r'\(define "([^"]+)"', t):
                    defines.setdefault(m.group(1), paren(t, m.start())[len(m.group(0)):-1])
    rd = lambda z, n: z.read(n).decode('utf-8', 'replace')
    units_set = strip_comments(rd(gl, 'set/multiplayer/units/conquest/units_%s.set' % nat))

    def texts(path, seen=None):
        """def text followed by the texts of files it includes from its own folder."""
        seen = seen or set()
        if path in seen or path not in vnames: return []
        seen.add(path)
        raw = rd(vz, path); out = [raw]
        for inc in re.findall(r'\(include\s+"([^"/\\][^"]*)"', raw):
            out += texts(posixpath.normpath(posixpath.join(posixpath.dirname(path), inc)), seen)
        return out

    def gun(name):
        chain, cur = [], name if name in stuff else name.split()[-1]
        while cur and cur in stuff and len(chain) < 10:
            t = strip_comments(rd(gl, stuff[cur])); chain.append(t)
            m = re.search(r'\{from "([^"]+)"', t); cur = m.group(1) if m else None
        g = {'pens': {}}
        for raw in reversed(chain):                     # parent first, child overrides
            t = expand(raw, defines)
            m = re.search(r'\{calibre ([\d.]+)', t);  g['calibre'] = num(m.group(1)) if m else g.get('calibre')
            m = re.search(r'\{rechargeTime ([\d.]+)', t); g['reload'] = num(m.group(1)) if m else g.get('reload')
            m = re.search(r'\{recoveryTime \(/ 60 ([\d.]+)\)', t)
            if m: g['rpm'] = round(float(m.group(1)))
            m = re.search(r'\{maxRange ([\d.]+)', t) or re.search(r'\{range ([\d.]+)', t)
            if m: g['range'] = num(m.group(1))
            m = re.search(r'\{minRange ([\d.]+)', t)
            if m: g['minRange'] = num(m.group(1))
            if 'curved_firing_arc' in raw or re.search(r'"range_\d+_howitzer"', raw) or 'minRange' in t: g['indirect'] = True
            for kind, a in re.findall(r'\("(penetration\w*)"([^\n]*)\)', raw):
                a = args(a)
                if 'shell' not in a: continue
                rng = num(a.get('range')) or g.get('range') or 250
                pts = [(d, num(a.get(k))) for d, k in ((30, 'a'), (100, 'b'), (155, 'c'), (205, 'd'), (250, 'e')) if num(a.get(k)) is not None]
                table = [[d, v] for d, v in pts if d <= rng]
                if table and table[-1][0] < rng:      # value at max range, linear between the neighbouring points
                    nxt = next(((d, v) for d, v in pts if d > rng), None)
                    if nxt:
                        d0, v0 = table[-1]; table.append([rng, round(v0 + (nxt[1] - v0) * (rng - d0) / (nxt[0] - d0))])
                g['pens'][a['shell']] = table
        if 'rpm' in g and (g.get('calibre') or 99) > 20: del g['rpm']   # rate of fire only for MGs
        return {k: v for k, v in g.items() if v not in (None, {}, False)}

    out, missing = {}, []
    for uid in ids:
        if uid not in defs:
            if 'squad' not in uid and not uid.startswith(('single_', 'team_')): missing.append(uid)
            continue
        raws = texts(defs[uid]); clean = [strip_comments(t) for t in raws]
        u = {}
        # crew / MP cost from the conquest unit list
        m = re.search(r'\{"%s"(.{0,400}?\{cost (\d+)\})' % re.escape(uid), units_set, re.S)
        if m:
            u['mp'] = int(m.group(2))
            crew = sum(int(c) for c in re.findall(r'crew\d*\(\w+:(\d+)\)', m.group(1)))
            if crew: u['crew'] = crew
        # mobility
        for t in clean:
            m = re.search(r'\("mobility_(\w+)"(.*?)\n\s*\)', t, re.S)
            if m:
                a = args(m.group(2)); u['mobility'] = {k: num(a[k]) for k in ('speed', 'reverse', 'weight', 'power') if num(a.get(k)) is not None}
                u['mobility']['kind'] = m.group(1); break
        # armour: ray-cast through the armour meshes (see tools/armor.py)
        folder = posixpath.dirname(defs[uid])
        mdl = next((rd(vz, posixpath.join(folder, m)) for m in re.findall(r'\{extension "([^"]+\.mdl)"', '\n'.join(raws), re.I)
                    if posixpath.join(folder, m) in vnames), None)
        if mdl:
            try:
                a = armor.vehicle_armor(mdl, clean, lambda f: vz.read(posixpath.join(folder, f)) if posixpath.join(folder, f) in vnames else None)
                if a: u['armor'] = a
            except Exception as e:
                print('armour failed', uid, e)
        # weapons per mount (the .def overrides its includes)
        weapons, seen = [], set()
        for t in clean:
            for m in re.finditer(r'\{place "(\w+)"', t):
                b = block(t, m.start()); w = re.search(r'\{weapon "([^"]+)"', b)
                if w and m.group(1) not in seen:
                    seen.add(m.group(1)); g = gun(w.group(1)); g.update(place=m.group(1), id=w.group(1).split()[-1]); weapons.append(g)
        if weapons: u['weapons'] = weapons
        # ammunition carried
        for t in clean:
            items = re.findall(r'\{item "([^"]+)"\s+(\d+)\}', t)
            if items:
                ammo = []
                for name, cnt in items:
                    p = name.split()
                    if p[0] == 'ammo': p = p[1:]
                    if not p or not re.match(r'(bullet|ammo|mgun|shell|rocket|mine_mortar|mortar)', p[0]) and len(p) == 1: continue
                    shell = re.match(r'(ap|he|heat|hvap|smoke|shrap|canister|illum|incend)\w*$', p[-1]) and len(p) > 1
                    ammo.append({'type': p[-1] if shell else ' '.join(p), 'count': int(cnt), 'kind': 'shell' if shell else 'small'})
                if ammo: u['ammo'] = ammo
                break
        if u: out[uid] = u
    with open(os.path.join(repo, 'doota', 'units_%s.js' % nat), 'w', encoding='utf-8') as f:
        f.write('// Generated by tools/extract_units.py from the game files - do not edit by hand\nwindow.unitsData = ' + json.dumps(out, separators=(',', ':')) + ';\n')
    print('units', len(out), '| no entity file', missing)
    print('no weapons', [k for k, v in out.items() if 'weapons' not in v], '| no ammo', [k for k, v in out.items() if 'ammo' not in v])

if __name__ == '__main__':
    main()

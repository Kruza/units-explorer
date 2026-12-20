#!/usr/bin/env python3
"""Checks doota/data_squads_<nat>.js against the installed game and corrects what differs.

Usage: python3 tools/fix_squads.py "<game dir>" <nation> [repo dir]

The squad data came with the original project. This re-reads, for every soldier of every squad, the breed file
(set/breed/mp/<nat>/<era>/<breed>.set), the perk presets it lists (set/breed/presets/perks/*.inc, expanded in
order, a later preset overriding an earlier one) and the conquest unit list, and fixes: squad composition and
vehicle, veterancy level, health, stamina, regeneration, speed and the weapon skill levels. The listed weapon is left alone: the original data names each soldier's signature weapon
(rifle grenade launcher, Panzerfaust), which is not always the one in his hands.
"""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract_models as em

def main():
    game, nat = sys.argv[1], sys.argv[2]
    repo = sys.argv[3] if len(sys.argv) > 3 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    pk = em.Paks(game); rd = lambda n: em.strip(pk.read('gl', n).decode('utf-8', 'replace'))
    # perk presets: (define "name" body); a breed lists presets in order and a later one overrides an earlier one
    defs = {}
    for f in ('vision', 'health', 'skills', 'specialties', 'veterancy'):
        t = rd('set/breed/presets/perks/%s.inc' % f)
        for m in re.finditer(r'\(define "(\w+)"', t): defs[m.group(1)] = t[m.end():em._blk_paren(t, m.start())]
    def expand(body, out, depth=0):
        for m in re.finditer(r'\("(\w+)"\)|\{"(\w+)"\s+"?([\w.%]+)"?\}', body):
            if m.group(1):
                if m.group(1) in defs and depth < 8: expand(defs[m.group(1)], out, depth + 1)
            else: out[m.group(2)] = m.group(3)
        return out
    FIELDS = dict(health='health_percent', health_regeneration='health_regeneration_percent', stamina='stamina_percent', stamina_regeneration='stamina_regeneration_percent')
    SKILLS = ('rocketlauncher', 'rifle', 'pistol', 'smg', 'mgun', 'mgun_light')
    comp = {}
    for m in re.finditer(r'\("squad\w*"[^\n]*?period\((\w+)\)[^\n]*?name\(([\w\-]+)\)([^\n]*)', rd('set/multiplayer/units/conquest/units_%s.set' % nat)):
        comp[m.group(2)] = (m.group(1), [(b, int(n)) for b, n in re.findall(r'c\d+\((\w+):(\d+)\)', m.group(3))], (re.search(r'vehicle\((\w+)\)', m.group(3)) or [0, None])[1])
    path = os.path.join(repo, 'doota', 'data_squads_%s.js' % nat)
    src = open(path, encoding='utf-8').read(); a, b = src.index('{'), src.rindex('}') + 1
    data = json.loads(src[a:b]); fixed = {}
    note = lambda k, v: fixed.setdefault(k, []).append(v)
    for sid, sq in data['squads'].items():
        if sid not in comp: continue
        era, members, veh = comp[sid]
        if (sq.get('vehicle') or None) != veh: note('vehicle', sid); sq['vehicle'] = veh
        have = {u['unit_name']: u for u in sq['units']}
        if sorted((u['unit_name'], u.get('entity_count', 1)) for u in sq['units']) != sorted(members):
            note('composition', sid)
            sq['units'] = [dict(have[n], entity_count=c) for n, c in members if n in have]       # a breed the file never had cannot be invented here
        for u in sq['units']:
            p = next((c for c in ('set/breed/mp/%s/%s/%s.set' % (nat, e, u['unit_name']) for e in (era, 'mid', 'early', 'late')) if pk.has('gl', c)), None)
            if not p: continue
            bt = rd(p)
            v = re.search(r'\("veterancy_lvl_(\d)"\)', bt)
            if v and int(v.group(1)) != u.get('veterancy_level'): note('veterancy', '%s/%s %s -> %s' % (sid, u['unit_name'], u.get('veterancy_level'), v.group(1))); u['veterancy_level'] = int(v.group(1))
            pm = re.search(r'\{perks', bt)
            perks = expand(bt[pm.end():em._blk(bt, pm.start())], {}) if pm else {}
            want = {FIELDS[k]: float(perks[k].rstrip('%')) for k in FIELDS if k in perks}
            if 'speed' in perks and u.get('speed') is not None: want['speed'] = float(perks['speed'])
            for k, val in want.items():
                if u.get(k) != val: note(k, '%s/%s %s -> %s' % (sid, u['unit_name'], u.get(k), val)); u[k] = int(val) if val == int(val) else val
            for k in SKILLS:
                lv = re.match(r'lvl_(\d+)$', perks.get(k, ''))
                if lv and isinstance(u.get('skills'), dict) and u['skills'].get(k) != int(lv.group(1)):
                    note('skill ' + k, '%s/%s %s -> %s' % (sid, u['unit_name'], u['skills'].get(k), lv.group(1))); u['skills'][k] = int(lv.group(1))
    open(path, 'w', encoding='utf-8').write(src[:a] + json.dumps(data, indent=2, ensure_ascii=False) + src[b:])
    for k, v in fixed.items(): print('%-28s %4d  e.g. %s' % (k, len(v), v[0]))
    print('squads checked', sum(1 for s in data['squads'] if s in comp), '| corrections', sum(len(v) for v in fixed.values()))

if __name__ == '__main__': main()

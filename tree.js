// Research tree engine, shared by every nation page.
// Needs: window.NATIONS (doota/nations.js), window.researchTree (doota/tree_<code>.js),
// optional window.squadsData and window.accuracyData for squad stats.
(() => {
    const TREE = window.researchTree;
    const squadsData = (window.squadsData && (window.squadsData.squads || window.squadsData)) || {};
    const accuracyData = window.accuracyData || {};
    const unitsData = window.unitsData || {};
    const IMG_DIR = 'img/' + TREE.code + '/';
    const STORE_KEY = 'researched_' + TREE.nation;
    const COL = 146, ROW = 172, EMPTY_ROW = 14, LEFT = 60, TOP = 10, HEAD = 44, CW = 112, CH = 140;

    const nodes = {};
    TREE.nodes.forEach(n => nodes[n.id] = n);
    const all = Object.values(nodes);
    // A requirement that is already needed by another requirement of the same unit is implied
    // (e.g. 1st AD Rifle Squad (mech) needs M3 Halftrack, which itself needs 1st AD Rifle Squad).
    const ancCache = {};
    const ancestorsOf = id => ancCache[id] || (ancCache[id] = new Set((nodes[id] ? nodes[id].requires : []).flatMap(r => [r, ...ancestorsOf(r)])));
    all.forEach(n => n.direct = n.requires.filter(r => !n.requires.some(o => o !== r && ancestorsOf(o).has(r))));
    // The whole nation is one canvas, like the game's research screen; "pages" are its sections, top to bottom.
    const pageById = {};
    const SECTIONS = [...TREE.pages].sort((a, b) => a.rows[0] - b.rows[0]);
    SECTIONS.forEach(p => pageById[p.id] = p);

    const tree = document.getElementById('tree'), svg = document.getElementById('edges');
    const nav = document.getElementById('nav'), info = document.getElementById('info');

    // ---------- helpers ----------
    const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
    function nameParts(n) {
        const sq = squadsData[n.id];
        const raw = sq && !/^\w+_\w+$/.test(sq.localized_name) ? sq.localized_name : (n.name || n.id);   // some squads have no name in the stats file
        const m = raw.match(/^\((\d\+?)\)\s*(.*)$/);
        return m ? { grade: '(' + m[1] + ')', name: m[2] } : { grade: '', name: raw };
    }
    const fullName = n => { const p = nameParts(n); return (p.grade ? p.grade + ' ' : '') + p.name; };
    const rp = '<img src="img/rp.png" alt="RP">';

    function getVetBonus(v) {
        return [
            { hp: 0, stam: 0, hRegen: 0, sRegen: 0, wSkill: 0 }, { hp: 0, stam: .10, hRegen: 0, sRegen: .10, wSkill: 0 },
            { hp: 0, stam: .15, hRegen: 0, sRegen: .15, wSkill: 1 }, { hp: 0, stam: .20, hRegen: 0, sRegen: .20, wSkill: 1 },
            { hp: .10, stam: .25, hRegen: 1, sRegen: .25, wSkill: 2 }, { hp: .15, stam: .30, hRegen: 2, sRegen: .30, wSkill: 2 },
            { hp: .20, stam: .35, hRegen: 3, sRegen: .35, wSkill: 3 }, { hp: .25, stam: .40, hRegen: 4, sRegen: .40, wSkill: 3 },
            { hp: .25, stam: .50, hRegen: 5, sRegen: .50, wSkill: 4 }][v] || { hp: 0, stam: 0, hRegen: 0, sRegen: 0, wSkill: 0 };
    }
    function getScaledStats(u) {
        const b = getVetBonus(u.veterancy_level || 0);
        return {
            hp: Math.floor(u.health_percent * (1 + b.hp)),
            hRegen: ((u.health_regeneration_percent / 100) * (1 + b.hRegen)).toFixed(1),
            stam: Math.floor(u.stamina_percent * (1 + b.stam)),
            sRegen: ((u.stamina_regeneration_percent / 100) * 3.0 * (1 + b.sRegen)).toFixed(1),
            wSkillBonus: b.wSkill
        };
    }
    const iconMap = { shotgun: 'shotgun.png', vehicle: 'vehicle.png', assault_rifle: 'assault_rifle.png', smg: 'smg.png', sniper: 'sniper.png',
        autorifle: 'autorifle.png', riflegrenade: 'riflegrenade.png', bazooka: 'bazooka.png', mg: 'mg.png', rifle: 'rifle.png',
        driver_crewman: 'driver_crewman.png', medic: 'medic.png', flamer: 'flamer.png', engineer: 'engineer.png', at_rifle: 'at_rifle.png',
        binocular: 'binocular.png', stealth_buff: 'stealth_buff.png', recon: 'recon.png', tech: 'engineer.png', stg: 'assault_rifle.png', atrifle: 'at_rifle.png' };
    function getIconUrl(iconName, unit) {
        if (unit && unit.special_perks && unit.special_perks.includes('medic')) return 'icons_split/medic.png';
        if (unit && unit.primary_weapon) {
            const pw = unit.primary_weapon.toLowerCase();
            if (pw.includes('binocular')) return 'icons_split/binocular.png';
            if (pw.includes('svt')) return 'icons_split/autorifle.png';
            if (pw.includes('panzerfaust') || pw.includes('piat') || pw.includes('panzerschreck')) return 'icons_split/bazooka.png';
            if (pw.includes('enfield_no1_mk3_grenade_launcher')) return 'icons_split/riflegrenade.png';
        }
        if (!iconName) return 'icons_split/rifle.png';
        return 'icons_split/' + (iconMap[iconName] || 'smg.png');
    }
    const fmtWeapon = n => (!n || n === '-') ? '-' : n.replace(' grenade', '').split('_').map(w => w.charAt(0).toUpperCase() + w.slice(1).toLowerCase()).join(' ');

    function badgesHtml(sq) {
        const u = sq.units, un = x => x.unit_name.toLowerCase(), pw = x => (x.primary_weapon || '').toLowerCase();
        const b = [];
        if (u.some(x => un(x).includes('officer') || un(x).includes('commisar'))) b.push(['binocular', 'Officer']);
        if (u.some(x => x.vision_range_m >= 125)) b.push(['recon', 'Recon']);
        if (u.some(x => (x.special_perks || []).includes('stealth'))) b.push(['stealth_buff', 'Stealth']);
        if (u.some(x => (x.special_perks || []).includes('body_armor'))) b.push(['armor', 'Armor']);
        if (u.some(x => x.at_grenade_count > 0)) b.push(['atgrenade', 'AT Grenade']);
        if (u.some(x => x.smoke_count > 0)) b.push(['smoke', 'Smoke']);
        if (u.some(x => x.icon === 'bazooka' || /pzf|schreck|bazooka/.test(un(x)) || /piat|panzerfaust|panzerschreck/.test(pw(x)))) b.push(['bazooka', 'Anti-Tank']);
        else if (u.some(x => x.icon === 'atrifle' || /at_rifle|ptrs/.test(un(x)) || /boys/.test(pw(x)))) b.push(['at_rifle', 'AT Rifle']);
        if (u.some(x => x.icon === 'mg')) b.push(['mg', 'Machine Gun']);
        if (sq.vehicle != null || sq.is_motorized) b.push(['vehicle', 'Vehicle']);
        if (u.some(x => x.has_shovel)) b.push(['shovel', 'Shovel']);
        const men = u.reduce((s, x) => s + (x.entity_count || 1), 0);
        const hp = u.reduce((s, x) => s + getScaledStats(x).hp * (x.entity_count || 1), 0) / (men || 1);
        const col = hp >= 300 ? '#4caf50' : hp > 200 ? 'gold' : 'white';
        return `<div class="badges">${b.map(([i, t]) => `<img src="icons_split/${i}.png" title="${t}">`).join('')}
            <div class="count" style="color:${col}" title="Men (colour = avg HP)">${men}</div></div>`;
    }

    // ---------- state ----------
    let researched = new Set();
    try { researched = new Set(JSON.parse(localStorage.getItem(STORE_KEY) || '[]')); } catch (e) {}
    all.forEach(n => { if (n.start) researched.add(n.id); });
    const save = () => { try { localStorage.setItem(STORE_KEY, JSON.stringify([...researched])); } catch (e) {} };
    let target = null, page = null, cards = {}, edges = [], pos = {}, secY = {};

    // Everything needed for a unit, across all subpages
    function prerequisites(id) {
        const need = new Set(), stack = [id];
        while (stack.length) {
            const c = stack.pop();
            if (need.has(c) || !nodes[c]) continue;
            need.add(c); nodes[c].requires.forEach(r => stack.push(r));
        }
        return need;
    }

    // ---------- sidebar navigation ----------
    // Nations expand/collapse; subpages of other nations come from doota/nav_index.js
    const NAV = window.NAV_INDEX || {};
    let navOpen = {};
    try { navOpen = JSON.parse(localStorage.getItem('nav_open') || '{}'); } catch (e) {}
    if (navOpen[TREE.code] === undefined) navOpen[TREE.code] = true;
    function renderNav() {
        nav.innerHTML = (window.NATIONS || []).map(n => {
            const subs = n.code === TREE.code ? SECTIONS.map(p => ({ id: p.id, name: p.name, count: all.filter(x => x.page === p.id).length })) : NAV[n.code];
            const open = subs && navOpen[n.code];
            let h = `<a class="nation${subs ? '' : ' leaf'}${open ? ' open' : ''}${n.code === TREE.code ? ' here' : ''}" href="${n.page}" data-code="${n.code}">${esc(n.name)}</a>`;
            if (open) h += subs.map(p => `<a class="sub${n.code === TREE.code && p.id === page ? ' current' : ''}" href="${n.code === TREE.code ? '' : n.page}#${p.id}">${esc(p.name)} <span class="n">(${p.count})</span></a>`).join('');
            return h;
        }).join('');
    }

    // ---------- draw the tree: every section on one canvas ----------
    function renderPage() {
        const here = all.filter(n => n.page);
        tree.querySelectorAll('.card, .section').forEach(c => c.remove());
        svg.innerHTML = ''; cards = {}; edges = []; pos = {}; secY = {};
        const rowY = {}; let y = TOP;
        const minX = Math.min(...here.map(n => n.x)), maxX = Math.max(...here.map(n => n.x));
        const W = LEFT + (maxX - minX + 1) * COL + 40;
        SECTIONS.forEach(p => {
            secY[p.id] = y;
            const h = document.createElement('div');
            h.className = 'section'; h.dataset.id = p.id; h.style.top = y + 'px'; h.style.width = (W - 20) + 'px';
            h.innerHTML = `${esc(p.name)} <span class="n">(${here.filter(n => n.page === p.id).length})</span>`;
            tree.appendChild(h);
            y += HEAD;
            for (let r = p.rows[0]; r <= p.rows[1]; r++) { rowY[r] = y; y += here.some(n => n.y === r) ? ROW : EMPTY_ROW; }
            y += 26;
        });
        here.forEach(n => pos[n.id] = { x: LEFT + (n.x - minX) * COL, y: rowY[n.y] });
        const H = y + 20;
        tree.style.width = W + 'px'; tree.style.height = H + 'px';
        svg.setAttribute('width', W); svg.setAttribute('height', H);

        const cell = {};
        here.forEach(n => cell[n.x + ',' + n.y] = true);
        here.forEach(c => c.direct.forEach(pid => {
            if (!pos[pid]) return;
            const P = nodes[pid], a = pos[pid], b = pos[c.id];
            let d = `M${a.x + CW / 2},${a.y + CH / 2} L${b.x + CW / 2},${b.y + CH / 2}`;
            const between = (lo, hi, f) => { for (let i = lo + 1; i < hi; i++) if (cell[f(i)]) return true; return false; };
            const cross = P.page !== c.page;
            if (cross) {
                // requirement in another section: run down the left margin (shown only when highlighted)
                const gx = LEFT - 26;
                d = `M${a.x},${a.y + CH / 2} L${gx},${a.y + CH / 2} L${gx},${b.y + CH / 2} L${b.x},${b.y + CH / 2}`;
            } else if (P.x === c.x && between(Math.min(P.y, c.y), Math.max(P.y, c.y), i => c.x + ',' + i)) {
                // same column with a card in between: go around through the gap on the left
                const top = a.y < b.y ? a : b, bot = a.y < b.y ? b : a, gx = a.x - (COL - CW) / 2, cx = a.x + CW / 2;
                d = `M${cx},${top.y + CH} L${gx},${top.y + CH + 16} L${gx},${bot.y - 16} L${cx},${bot.y}`;
            } else if (P.y === c.y && between(Math.min(P.x, c.x), Math.max(P.x, c.x), i => i + ',' + c.y)) {
                // same row with a card in between: go around through the gap above
                const gy = a.y - 9;          // stays clear of a section header above the first row
                d = `M${a.x + CW / 2},${a.y} L${a.x + CW / 2},${gy} L${b.x + CW / 2},${gy} L${b.x + CW / 2},${b.y}`;
            }
            const l = document.createElementNS('http://www.w3.org/2000/svg', 'path');
            l.setAttribute('d', d);
            svg.appendChild(l);
            edges.push({ from: pid, to: c.id, el: l, cross });
        }));

        here.forEach(n => {
            const el = document.createElement('div'), parts = nameParts(n), sq = squadsData[n.id];
            const men = sq ? sq.units.reduce((s, x) => s + (x.entity_count || 1), 0) : 0;
            const ext = n.direct.filter(r => nodes[r] && nodes[r].page !== n.page);
            el.className = 'card';
            el.dataset.id = n.id;
            el.style.left = pos[n.id].x + 'px'; el.style.top = pos[n.id].y + 'px';
            el.title = fullName(n) + (sq ? `\n${men} men` : '') + `\nCost: ${n.cost} RP` +
                (n.direct.length ? '\nRequires: ' + n.direct.map(r => nodes[r] ? fullName(nodes[r]) : r).join(' + ') : '');
            el.innerHTML = `<img class="portrait" src="${IMG_DIR}${n.id}.jpg" alt="" onerror="this.remove()">
                <div class="title">${parts.grade ? `<span class="g">${parts.grade}</span> ` : ''}${esc(parts.name)}</div>
                ${ext.length ? `<div class="ext" title="Also requires: ${esc(ext.map(r => fullName(nodes[r])).join(' + '))}">+ ${esc(pageById[nodes[ext[0]].page].name.split(/[ ,&]/)[0])}</div>` : ''}
                <div class="cost"></div>${sq ? badgesHtml(sq) : ''}`;
            tree.appendChild(el);
            cards[n.id] = el;
        });
        document.title = `${TREE.nation} - Research Tree`;
        renderNav();
        refresh();
    }

    // ---------- state -> view ----------
    function refresh() {
        const need = target ? prerequisites(target) : null;
        Object.entries(cards).forEach(([id, el]) => {
            const n = nodes[id], done = researched.has(id);
            el.classList.toggle('done', done);
            el.classList.toggle('path', !!need && need.has(id) && !done);
            el.classList.toggle('target', id === target);
            el.classList.toggle('faded', !!need && !need.has(id));
            el.querySelector('.cost').innerHTML = n.start ? '' : done ? '&#10003;' : n.cost + rp;
        });
        edges.forEach(e => {
            const on = !!need && need.has(e.from) && need.has(e.to);
            e.el.setAttribute('class', (e.cross ? 'cross ' : '') + (on ? 'path' : need ? 'faded' : ''));
            if (on) svg.appendChild(e.el);
        });
        renderInfo(need);
    }

    const link = id => `<a href="#" data-go="${id}">${esc(fullName(nodes[id]))}</a>`;
    function renderInfo(need) {
        info.classList.toggle('empty', !target);
        if (!target) {
            info.innerHTML = `<div class="strip">Unit</div><div class="hint">Click a unit to highlight what it requires and see the total cost.<br>
                Right-click marks a unit as researched.<br>Double-click opens full unit stats.</div>`;
            return;
        }
        const t = nodes[target], ids = [...need].filter(id => !nodes[id].start);
        const sum = list => list.reduce((s, id) => s + nodes[id].cost, 0);
        const todo = ids.filter(id => !researched.has(id));
        const other = todo.filter(id => nodes[id].page !== t.page);
        let h = `<div class="total"><b>${sum(todo)}</b> ${rp} to unlock${sum(todo) !== sum(ids) ? ` <span style="color:#777">(${sum(ids)} from scratch)</span>` : ''}</div><table>
            <tr><th>Own cost</th><td><span class="cost">${t.cost}</span></td></tr>
            <tr><th>Requires</th><td>${t.direct.filter(r => nodes[r]).map(link).join('<br>') || '-'}</td></tr>
            ${other.length ? `<tr><th>Other sections</th><td>${other.map(id => `${link(id)} <span class="cost">${nodes[id].cost}</span>`).join('<br>')}</td></tr>` : ''}</table>`;
        if (squadsData[target]) h += `<div class="sect">Squad</div>` + squadTable(squadsData[target]);
        if (unitsData[target]) h += unitTable(unitsData[target]);
        info.innerHTML = `<div class="strip"><span>${esc(fullName(t))}</span><button data-act="clear">X</button></div><div class="body">${h}</div>
            ${(unitsData[target] && unitsData[target].mobility) || squadsData[target] ? '<button class="wide" data-act="3d">3D view</button>' : ''}
            ${squadsData[target] ? '<button class="wide" data-act="stats">Full unit stats...</button>' : ''}`;
    }

    // Vehicle / gun card: general data, armour, armament with penetration, ammunition
    const SHELLS = { ap: 'AP', he: 'HE', aphe: 'APHE', aphebc: 'APHEBC', apcbc: 'APCBC', apcbche: 'APCBC-HE', apche: 'APC-HE', apbc: 'APBC', apc: 'APC',
        apcr: 'APCR', hvap: 'HVAP', apds: 'APDS', heat: 'HEAT', heatb: 'HEAT', heatc: 'HEAT', smoke: 'Smoke' };
    const shellName = t => SHELLS[t] || t.toUpperCase();
    const weaponName = id => id.replace(/_/g, ' ').replace(/\b[a-z]/g, c => c.toUpperCase()).replace(/(\d)Mm\b/, '$1 mm');
    function unitTable(u) {
        const row = (k, v) => v === undefined || v === null || v === '' ? '' : `<tr><th>${k}</th><td>${v}</td></tr>`;
        const m = u.mobility || {}, heavy = m.kind !== 'cannon';
        let h = `<div class="sect">Unit</div><table>
            ${row('Crew', u.crew)}
            ${row('Deploy cost', u.mp ? u.mp + ' MP' : '')}
            ${row('Speed', m.speed ? m.speed + ' km/h' + (m.reverse ? ` &middot; reverse ${m.reverse}` : '') : '')}
            ${row('Weight', m.weight ? m.weight + (heavy ? ' t' : ' kg') : '')}
            ${row('Engine', m.power ? m.power + ' hp' : '')}
        </table>`;
        if (u.armor && !Array.isArray(u.armor)) {
            const dirs = ['front', 'side', 'rear', 'top'];
            const parts = Object.entries(u.armor).filter(([p]) => p !== 'Shields & skirts' || Object.keys(u.armor).length === 1);
            h += `<div class="sect">Armour (mm)</div><table class="armor"><tr><th></th>${dirs.map(d => `<th>${d[0].toUpperCase() + d.slice(1)}</th>`).join('')}</tr>` +
                parts.map(([part, f]) => `<tr><td>${esc(part === 'Shields & skirts' ? 'Shield' : part)}</td>${dirs.map(d => {
                    const x = f[d];
                    return x ? `<td title="${x.mm} mm plate at ${x.angle}\u00b0, weakest spot ${x.weakest} mm">${x.los}</td>` : '<td>-</td>';
                }).join('')}</tr>`).join('') +
                `</table><div class="note">Effective thickness a level shot has to go through, slope included. Hover for plate and weakest spot.</div>`;
        }
        const ammo = u.ammo || [], shells = ammo.filter(a => a.kind === 'shell'), small = ammo.filter(a => a.kind !== 'shell');
        (u.weapons || []).forEach((w, i) => {
            const main = i === 0 && (w.pens || w.reload || w.range);
            h += `<div class="sect">${main ? 'Main weapon' : i === 0 ? 'Weapon' : 'Secondary'}: ${esc(weaponName(w.id))}</div><table>
                ${row('Calibre', w.calibre ? w.calibre + ' mm' : '')}
                ${row('Range', w.range ? (w.minRange ? w.minRange + '&ndash;' : '') + w.range + ' m' + (w.indirect ? ' (indirect fire)' : '') : '')}
                ${row('Rate of fire', w.rpm ? w.rpm + ' rounds/min' : '')}
                ${row('Reload', w.reload ? w.reload + ' s' : '')}
            </table>`;
            if (i === 0 && shells.length) {
                const dists = [...new Set(Object.values(w.pens || {}).flat().map(p => p[0]))].sort((a, b) => a - b);
                h += `<table class="pen"><tr><th>Shell</th><th>Rounds</th>${dists.map(d => `<th>${d} m</th>`).join('')}</tr>` + shells.map(a => {
                    const pen = (w.pens || {})[a.type] || [];
                    return `<tr><td>${shellName(a.type)}</td><td>${a.count}</td>${dists.map(d => { const p = pen.find(x => x[0] === d); return `<td>${p ? p[1] : '-'}</td>`; }).join('')}</tr>`;
                }).join('') + `</table>${dists.length ? '<div class="note">Penetration in mm at each distance.</div>' : ''}`;
            }
        });
        if (small.length) h += `<div class="sect">Other ammunition</div><table>${small.map(a => row(esc(a.type.replace(/_/g, ' ')), a.count + ' rounds')).join('')}</table>`;
        return h;
    }

    function squadTable(sq) {
        const u = sq.units, n = x => x.entity_count || 1;
        const men = u.reduce((s, x) => s + n(x), 0);
        const hps = u.map(x => getScaledStats(x).hp);
        const avgHp = Math.round(u.reduce((s, x) => s + getScaledStats(x).hp * n(x), 0) / men);
        const weapons = {};
        u.forEach(x => { const w = fmtWeapon(x.primary_weapon); weapons[w] = (weapons[w] || 0) + n(x); });
        const total = (cnt, name) => { const m = {}; u.forEach(x => { if (x[cnt] > 0) { const k = fmtWeapon(x[name]); m[k] = (m[k] || 0) + x[cnt] * n(x); } });
            return Object.entries(m).map(([k, v]) => `${v}&times; ${esc(k)}`).join('<br>') || '-'; };
        const smoke = u.reduce((s, x) => s + (x.smoke_count || 0) * n(x), 0);
        const shovels = u.filter(x => x.has_shovel).reduce((s, x) => s + n(x), 0);
        const perks = [...new Set(u.flatMap(x => x.special_perks || []))].map(p => p.replace(/_/g, ' '));
        const tiers = [...new Set(u.map(x => x.tier).filter(Boolean))];
        const row = (k, v) => `<tr><th>${k}</th><td>${v}</td></tr>`;
        return `<table>
            ${row('Men', `<b>${men}</b>${sq.is_motorized || sq.vehicle ? ' (motorized)' : ''}`)}
            ${sq.vehicle ? row('Vehicle', nodes[sq.vehicle] ? link(sq.vehicle) : esc(weaponName(sq.vehicle))) : ''}
            ${row('HP per man', Math.min(...hps) === Math.max(...hps) ? avgHp : `${Math.min(...hps)}&ndash;${Math.max(...hps)} (average ${avgHp})`)}
            ${row('Tier', tiers.join(', ') || '-')}
            ${row('Weapons', Object.entries(weapons).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${v}&times; ${esc(k)}`).join('<br>'))}
            ${row('AT grenades', total('at_grenade_count', 'at_grenade_name'))}
            ${row('AP grenades', total('ap_grenade_count', 'ap_grenade_name'))}
            ${row('Smoke', smoke || '-')}
            ${row('Shovels', shovels || '-')}
            ${row('Vision', Math.max(...u.map(x => x.vision_range_m)) + ' m')}
            ${perks.length ? row('Perks', esc(perks.join(', '))) : ''}
        </table>`;
    }

    // ---------- navigation between sections ----------
    function setPage(id) { if (id !== page) { page = id; history.replaceState(null, '', '#' + id); renderNav(); } }
    function go(pageId, select) {
        if (select) { target = select; refresh(); }
        if (select && cards[select]) cards[select].scrollIntoView({ block: 'center', inline: 'center' });
        else window.scrollTo(window.scrollX, tree.getBoundingClientRect().top + window.scrollY + secY[pageId] - 6);
        setPage(pageId);
    }
    window.addEventListener('hashchange', () => { const h = location.hash.slice(1); if (pageById[h] && h !== page) go(h); });
    let ticking = false;
    window.addEventListener('scroll', () => {            // the section under the top of the window is the current one
        if (ticking) return; ticking = true;
        requestAnimationFrame(() => {
            ticking = false;
            const top = window.scrollY - (tree.getBoundingClientRect().top + window.scrollY) + window.innerHeight * 0.3;
            let cur = SECTIONS[0].id;
            SECTIONS.forEach(p => { if (secY[p.id] <= top) cur = p.id; });
            setPage(cur);
        });
    });
    nav.addEventListener('click', e => {
        const a = e.target.closest('a');
        if (!a) return;
        if (a.classList.contains('nation') && !a.classList.contains('leaf')) {
            e.preventDefault();                       // nations with subpages expand/collapse
            navOpen[a.dataset.code] = !navOpen[a.dataset.code];
            try { localStorage.setItem('nav_open', JSON.stringify(navOpen)); } catch (err) {}
            renderNav();
        } else if (a.classList.contains('sub') && a.getAttribute('href').startsWith('#')) {
            e.preventDefault(); go(a.getAttribute('href').slice(1));
        }
    });
    info.addEventListener('click', e => {
        const a = e.target.closest('a[data-go]');
        if (a) { e.preventDefault(); go(nodes[a.dataset.go].page, a.dataset.go); return; }
        const b = e.target.closest('button');
        if (!b) return;
        if (b.dataset.act === 'stats') openSquadDetails(target);
        else if (b.dataset.act === '3d') window.open3D && window.open3D(`models/${TREE.code}/${target}.glb`, fullName(nodes[target]));
        else { target = null; refresh(); }
    });

    // ---------- card interaction ----------
    tree.addEventListener('click', e => {
        if (moved) return;
        const card = e.target.closest('.card');
        target = card && card.dataset.id !== target ? card.dataset.id : null;
        refresh();
    });
    tree.addEventListener('dblclick', e => {
        const card = e.target.closest('.card');
        if (card && squadsData[card.dataset.id]) openSquadDetails(card.dataset.id);
    });
    tree.addEventListener('contextmenu', e => {
        const card = e.target.closest('.card');
        if (!card || nodes[card.dataset.id].start) return;
        e.preventDefault();
        const id = card.dataset.id;
        researched.has(id) ? researched.delete(id) : researched.add(id);
        save(); refresh();
    });

    let dragging = false, moved = false, sx, sy, sl, st;
    tree.addEventListener('mousedown', e => {
        if (e.button !== 0) return;
        e.preventDefault();
        dragging = true; moved = false; sx = e.clientX; sy = e.clientY; sl = scrollX; st = scrollY;
    });
    window.addEventListener('mousemove', e => {
        if (!dragging) return;
        const dx = e.clientX - sx, dy = e.clientY - sy;
        if (Math.abs(dx) + Math.abs(dy) > 5) { moved = true; document.body.style.cursor = 'grabbing'; }
        if (moved) window.scrollTo(sl - dx, st - dy);
    });
    window.addEventListener('mouseup', () => { dragging = false; document.body.style.cursor = ''; setTimeout(() => moved = false, 0); });

    // ---------- unit stats modal ----------
    const overlay = document.getElementById('modal-overlay'), modal = document.getElementById('modal-content');
    function openSquadDetails(id) {
        const squad = squadsData[id]; if (!squad) return;
        const u = squad.units;
        const row = (label, f) => `<tr><td class="row-header">${label}</td>${u.map(x => `<td>${f(x)}</td>`).join('')}</tr>`;
        document.getElementById('modal-name').textContent = squad.localized_name + ' - unit stats';
        let h = `<table class="stats"><thead><tr><th class="row-header">Property</th>${u.map(x =>
            `<th><img src="${getIconUrl(x.icon, x)}" class="icon-img" title="${x.icon}"><span class="weapon-name">${fmtWeapon(x.primary_weapon)}</span></th>`).join('')}</tr></thead><tbody>`;
        h += row('Quantity', x => 'x' + (x.entity_count || 1));
        h += row('Tier', x => `<span style="color:gold;font-weight:bold">${x.tier === 'civilian' ? '0' : (x.tier || '-')}</span>`);
        h += row('HP (Regen)', x => { const s = getScaledStats(x); return `${s.hp}<br><small style="color:#bbb">(+${s.hRegen})</small>`; });
        h += row('Stam (Regen)', x => { const s = getScaledStats(x); return `${s.stam}<br><small style="color:#bbb">(+${s.sRegen})</small>`; });
        h += row('Speed', x => x.speed.toFixed(2) + 'x');
        h += row('Vision', x => x.vision_range_m + 'm');
        h += row('Smoke Count', x => (x.smoke_count || 0) * (x.entity_count || 1));
        h += row('Armor', x => (x.special_perks || []).includes('body_armor') ? 'Y' : '');
        h += row('Shovel', x => x.has_shovel ? 'Y' : '');
        h += row('AT Grenades', x => x.at_grenade_count > 0 ? `${x.at_grenade_count}<br><small style="color:#bbb">${fmtWeapon(x.at_grenade_name)}</small>` : '');
        h += row('AP Grenades', x => x.ap_grenade_count > 0 ? `${x.ap_grenade_count}<br><small style="color:#bbb">${fmtWeapon(x.ap_grenade_name)}</small>` : '');
        h += row('Extra Ammo', x => x.extra_ammo_count > 0 ? `${x.extra_ammo_count}<br><small style="color:#bbb">${fmtWeapon(x.extra_ammo_name)}</small>` : '');
        const order = ['pistol', 'smg', 'rifle', 'mgun_light', 'mgun', 'rocketlauncher'];
        const rank = s => order.includes(s) ? order.indexOf(s) : 99;
        [...new Set(u.flatMap(x => Object.keys(x.skills || {})))].sort((a, b) => rank(a) - rank(b)).forEach(sk => {
            const label = sk === 'mgun_light' ? 'Light MG' : sk === 'rocketlauncher' ? 'Anti-Tank' : sk.charAt(0).toUpperCase() + sk.slice(1);
            h += row(label, x => {
                if (!x.skills || x.skills[sk] === undefined) return '-';
                const lvl = Math.min(8, x.skills[sk] + getScaledStats(x).wSkillBonus);      // the game has eight skill levels
                const acc = accuracyData[sk] && accuracyData[sk][lvl];
                return acc ? `${lvl} <span style="color:${acc < 1 ? '#fff' : '#4caf50'};font-size:.9em">(${acc.toFixed(2)})</span>` : lvl;
            });
        });
        h += row('Perks', x => (x.special_perks || []).length ? `<ul class="perks-list">${x.special_perks.map(p => `<li>${p.charAt(0).toUpperCase() + p.slice(1)}</li>`).join('')}</ul>` : '-');
        modal.innerHTML = h + '</tbody></table>';
        overlay.classList.add('active');
    }
    const closeModal = () => overlay.classList.remove('active');
    document.getElementById('close-btn').onclick = closeModal;
    overlay.addEventListener('click', e => { if (e.target === overlay) closeModal(); });
    document.addEventListener('keydown', e => {
        if (e.key !== 'Escape') return;
        if (overlay.classList.contains('active')) closeModal(); else { target = null; refresh(); }
    });

    // ---------- start ----------
    const first = pageById[location.hash.slice(1)] ? location.hash.slice(1) : SECTIONS[0].id;
    page = first;
    renderPage();
    if (first !== SECTIONS[0].id) go(first);
})();

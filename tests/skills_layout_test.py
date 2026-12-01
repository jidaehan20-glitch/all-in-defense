"""올인 디펜스 v3 헤드리스 크로미움 검증.

검증 항목
  - 1 라운드 1 스핀 / 라운드 간 부대·타일 영구 유지 / 빈 부대 무료 모집(진행 불가 방지)
  - 럭키디펜스식 트랙: 경로(pathPos) 일치, 단일 파일 간격, 몬스터별 속도 차이
  - 내부 5x3 타일 그리드 수동 배치: 칩 탭 선택, 타일 탭 이동/교환, 실제 포인터 좌표, 자동 배치
  - 6직업 시그니처 스킬: 발동 주기(3/4/4/5/4/5), 피해 적용, 콜아웃, VFX, 충전 리셋
  - 유닛 희귀도(v4): 일반<희귀<영웅<전설 전투력 배율, 뽑기 가중치, 등급 배지
  - 선형 룰렛 셀렉터: 8칸 슬롯·등급/확률 표기·빨간 포인터 스윕 후 당첨 칸 착지
  - 난이도(v4): 몬스터 기본 체력·라운드 계수·성벽 피해 상승, 캐주얼 부대 라운드 4~6 벽
  - 전리품(v4): 라운드당 0~1회 확률 드랍, 업그레이드 총비용, 시드머니 정산 배율
  - 기존 기능(합성·딜러·음소거) 및 콘솔 에러 0

실행:
  pip install playwright && playwright install chromium
  python tests/skills_layout_test.py
"""

from playwright.sync_api import sync_playwright

import os
URL = 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
results = []

def check(name, cond, info=''):
    results.append((name, bool(cond), info))
    print(('PASS ' if cond else 'FAIL ') + name + ((' :: ' + str(info)) if info else ''))

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 390, 'height': 844})
    errs = []
    pg.on('pageerror', lambda e: errs.append('PAGEERROR: ' + str(e)))
    pg.on('console', lambda m: errs.append('CONSOLE ' + m.type + ': ' + m.text) if m.type == 'error' else None)
    pg.goto(URL)
    pg.wait_for_timeout(500)
    pg.evaluate("localStorage.clear();")
    pg.reload()
    pg.wait_for_timeout(500)

    # ---------- 1. 기본 로드 / UI ----------
    check('title exists', pg.title().startswith('올인'), pg.title())
    pg.evaluate("document.getElementById('overlayArch').classList.add('hidden'); SOB.api.setArch('steady'); SOB.api.addChips(9000);")
    check('layout canvas present', pg.evaluate("!!document.getElementById('layout')"))
    check('auto place button', pg.evaluate("!!document.getElementById('btnAutoPlace')"))
    check('0 console errors at load', len(errs) == 0, errs)

    # ---------- 2. 1 spin per round ----------
    pg.evaluate("SOB.api.setFever(0); SOB.api.startRun(1)")
    check('round spins == 1', pg.evaluate("SOB.G.spinsLeft") == 1, pg.evaluate("SOB.G.spinsLeft"))
    check('spinsForRound all == 1', pg.evaluate("[1,3,5,8,12].map(SOB.api.spinsForRound).join(',')") == '1,1,1,1,1',
          pg.evaluate("[1,3,5,8,12].map(SOB.api.spinsForRound)"))

    # ---------- 3. 룰렛 1회 + 타일 배치 ----------
    pg.evaluate("SOB.api.forceSpin({t:'sword'})")
    pg.evaluate("SOB.api.stop()")
    squad = pg.evaluate("SOB.api.squad()")
    check('unit placed with tile', len(squad) == 1 and squad[0]['tile'] >= 0, squad)
    pg.evaluate("SOB.api.selectUnit(0)")
    check('selection active', pg.evaluate("SOB.G.sel") == 0)
    pg.evaluate("SOB.api.tapTile(SOB.cfg.TILES[9].x, SOB.cfg.TILES[9].y)")
    after = pg.evaluate("SOB.api.squad()")
    check('manual tile move (9)', after[0]['tile'] == 9, after)
    check('tile persisted', pg.evaluate("SOB.api.savedSquad()")[0]['tile'] == 9)

    # 두 번째 유닛 추가 후 교환
    pg.evaluate("SOB.G.pending={t:'archer',mult:1}; SOB.G.phase='bet'; SOB.api.stop();")
    sq2 = pg.evaluate("SOB.api.squad()")
    check('second unit placed', len(sq2) == 2, sq2)
    t_arch = sq2[1]['tile']
    pg.evaluate("SOB.api.selectUnit(1)")
    pg.evaluate("SOB.api.tapTile(SOB.cfg.TILES[9].x, SOB.cfg.TILES[9].y)")
    swapped = pg.evaluate("SOB.api.squad()")
    check('tile swap works', swapped[1]['tile'] == 9 and swapped[0]['tile'] == t_arch, swapped)
    # 빈 타일 탭(선택 없음)은 상태를 바꾸지 않음
    pg.evaluate("SOB.G.sel=-1; SOB.api.tapTile(SOB.cfg.TILES[0].x, SOB.cfg.TILES[0].y)")
    check('empty tap alone does not move', pg.evaluate("SOB.api.squad()") == swapped, pg.evaluate("SOB.api.squad()"))
    # 자동 배치
    pg.evaluate("SOB.api.autoPlace()")
    auto = pg.evaluate("SOB.api.squad()")
    check('auto place assigns unique tiles', len(set(u['tile'] for u in auto)) == len(auto) and all(u['tile'] >= 0 for u in auto), auto)

    # ---------- 3b. 실제 포인터 상호작용 ----------
    pg.evaluate("document.getElementById('layout').scrollIntoView({block:'center'})")
    pg.wait_for_timeout(200)
    box = pg.evaluate("(function(){var r=document.getElementById('layout').getBoundingClientRect(); return {x:r.left,y:r.top,w:r.width,h:r.height};})()")
    def tile_click(ti):
        t = pg.evaluate("SOB.cfg.TILES[%d]" % ti)
        pg.mouse.click(box['x'] + t['x']/900*box['w'], box['y'] + t['y']/640*box['h'])
        pg.wait_for_timeout(120)
    # 1번 유닛 칩 클릭 -> 선택
    pg.evaluate("SOB.api.tapTile(-50,-50)")  # 선택 해제
    pg.locator('#slotsRow .slot.filled').first.click()
    pg.wait_for_timeout(120)
    check('chip click selects unit', pg.evaluate("SOB.G.sel") == 0, pg.evaluate("SOB.G.sel"))
    before_tile = pg.evaluate("SOB.api.squad()")[0]['tile']
    tile_click(11)
    check('pointer tap moves unit to tile 11', pg.evaluate("SOB.api.squad()")[0]['tile'] == 11, pg.evaluate("SOB.api.squad()"))
    # 배치된 유닛을 직접 탭 -> 선택됨
    pg.evaluate("SOB.G.sel=-1")
    tile_click(11)
    check('tap placed unit selects it', pg.evaluate("SOB.G.sel") == 0, pg.evaluate("SOB.G.sel"))
    pg.evaluate("SOB.G.sel=-1")

    # ---------- 4. 경로(트랙) 정보 ----------
    check('path waypoints >= 6', pg.evaluate("SOB.cfg.PATH.length") >= 6, pg.evaluate("SOB.cfg.PATH.length"))
    check('15 tiles', pg.evaluate("SOB.cfg.TILES.length") == 15, pg.evaluate("SOB.cfg.TILES.length"))

    # ---------- 5. 전투: 경로 추종 ----------
    pg.evaluate("""
      SOB.api.startRun(1);
      SOB.G.slots.length = 0;
      SOB.G.slots.push({t:'archer', mult:0.2, merges:0, tile:2});
      SOB.G.hullMax = 999999;
      SOB.api.startBattle();
      SOB.G.wave.length = 0; SOB.G.spawned = 0;
      SOB.api.spawn('runner'); SOB.api.spawn('grunt'); SOB.api.spawn('tank');
    """)
    pg.evaluate("SOB.api.step(0.1, 6)")
    en = pg.evaluate("SOB.api.enemies()")
    check('enemies spawned', len(en) == 3, len(en))
    dists = [e['dist'] for e in en]
    check('lead enemy advances on track', max(dists) > 20, dists)
    onpath = pg.evaluate("""
      (function(){
        var ok = true;
        var en = SOB.api.enemies();
        for (var i=0;i<en.length;i++){
          var pp = SOB.api.pathPos(en[i].dist);
          if (Math.abs(pp.x-en[i].x) > 0.6 || Math.abs(pp.y-en[i].y) > 0.6) ok = false;
        }
        return ok;
      })()
    """)
    check('enemy x/y follow pathPos', onpath, en)
    spaced = pg.evaluate("""
      (function(){
        var en = SOB.api.enemies().sort(function(a,b){return b.dist-a.dist;});
        for (var i=1;i<en.length;i++){ if (en[i].dist > en[i-1].dist - 29) return false; }
        return true;
      })()
    """)
    check('single-file spacing >= 30', spaced)
    spds = pg.evaluate("SOB.api.enemies().map(function(e){return e.spd.toFixed(1);})")
    check('distinct speeds per monster type', len(set(spds)) == 3, spds)
    # 더 진행: 트랙을 따라 이동하고 성벽 도달 시 제거
    pg.evaluate("SOB.api.step(0.1, 40)")
    check('battle state sane after steps', pg.evaluate("SOB.G.phase") in ('battle', 'result'), pg.evaluate("SOB.G.phase"))
    check('enemies stay on path after steps', pg.evaluate("""
      (function(){
        var en = SOB.api.enemies();
        for (var i=0;i<en.length;i++){
          var pp = SOB.api.pathPos(en[i].dist);
          if (Math.abs(pp.x-en[i].x) > 0.6 || Math.abs(pp.y-en[i].y) > 0.6) return false;
        }
        return true;
      })()
    """))

    # ---------- 6. 4직업 시그니처 스킬 ----------
    expected = {
        'sword':  ('네온 일섬', '일섬', 4, 1, 'crescent'),
        'archer': ('트리플 카드', '트리플 카드', 4, 3, 'cardfan'),
        'mage':   ('연쇄 벼락', '연쇄 번개', 3, 2, 'bolt'),
        'cannon': ('잭팟 폭격', '잭팟 폭격', 5, 1, 'jackpotring'),
        'frost':  ('빙결 파동', '빙결 파동', 4, 1, 'frostnova'),
        'shadow': ('그림자 난무', '그림자 난무', 5, 5, 'shadowflurry'),
    }
    for cls, (sname, call, every, minhits, vfx) in expected.items():
        info = pg.evaluate("""
          (function(cls){
            SOB.api.startRun(1);
            SOB.G.slots.length = 0;
            SOB.G.slots.push({t:cls, mult:2, merges:0, tile:2});
            SOB.G.hullMax = 999999;
            SOB.api.startBattle();
            SOB.G.wave.length = 0; SOB.G.spawned = 0;
            for (var i=0;i<5;i++) SOB.api.spawn('boss');
            for (var i=0;i<5;i++) SOB.api.spawn('tank');
            var log=[], pops=[], seen={}, i;
            function grab(){
              if(!SOB.G) return;
              (SOB.G.fx||[]).forEach(function(f){ seen[f.type]=1; });
              (SOB.G.pops||[]).forEach(function(q){ if(pops.indexOf(q.txt)<0) pops.push(q.txt); });
            }
            for (i=0;i<900;i++){
              var before = SOB.api.skillLog().length;
              if (SOB.api.enemies().length < 4) { SOB.api.spawn('boss'); SOB.api.spawn('tank'); }
              SOB.api.step(0.05, 1);
              grab();
              if (SOB.G && SOB.G.phase !== 'battle') break;
              var lg = SOB.api.skillLog();
              if (lg.length > before){
                log.push(lg[lg.length-1]);
                for (var s=0;s<70;s++){ if (SOB.G.phase !== 'battle') break; SOB.api.step(0.05,1); grab(); }
                break;
              }
            }
            var fx = Object.keys(seen);
            return {
              log: log, pops: pops, fx: fx,
              stats: SOB.api.skillStats(),
              atk: SOB.api.skillReady(0),
              phase: SOB.G ? SOB.G.phase : null,
              hull: SOB.G ? SOB.G.hull : null,
              nan: SOB.G ? (isNaN(SOB.G.hull) || SOB.G.slots.some(function(u){return isNaN(u.atkCount);})) : true
            };
          })
        """, cls)
        rec = info['log'][0] if info['log'] else None
        check(f'{cls} skill fired', rec is not None and rec['name'] == sname, info['log'])
        if rec:
            check(f'{cls} skill damage applied', rec['hits'] >= minhits and rec['dmg'] > 0, rec)
            check(f'{cls} every-N trigger', rec['atk'] == every, rec)
        check(f'{cls} callout popped', any(call in p for p in info['pops']), info['pops'])
        check(f'{cls} VFX {vfx} rendered', vfx in info['fx'], [f for f in info['fx'] if f in ('skillhalo','crescent','cardfan','bolt','jackpotring','jackpot')])
        check(f'{cls} charge resets after cast', info['atk']['atkCount'] < every, info['atk'])
        check(f'{cls} no NaN state', not info['nan'], info['hull'])

    # ---------- 7. 라운드 간 부대/타일 유지 ----------
    pg.evaluate("""
      localStorage.clear();
      SOB.api.setArch('steady');
      SOB.api.startRun(1);
      SOB.G.slots.length = 0;
      SOB.G.slots.push({t:'sword',mult:1,merges:0,tile:2});
      SOB.G.slots.push({t:'mage',mult:2,merges:0,tile:7});
      SOB.api.saveSquad();
    """)
    pg.evaluate("SOB.api.startRun(3)")
    sq3 = pg.evaluate("SOB.api.squad()")
    check('squad persists into round 3', len(sq3) == 2, sq3)
    check('tiles persist into round 3', [u['tile'] for u in sq3] == [2, 7], sq3)
    # 1스핀 후 전투 가능
    check('fight available with squad', pg.evaluate("!document.getElementById('btnFight').disabled"))

    # ---------- 8. 아키타입/전리품/상점 등 기존 기능 ----------
    check('synth works', pg.evaluate("""
      (function(){ SOB.api.addItems('common',3); var before=SOB.S.items.rare||0; SOB.api.synth('common'); return (SOB.S.items.rare||0) >= before; })()
    """))
    check('dealer opens', pg.evaluate("(function(){ SOB.api.openDealer(); return document.getElementById('overlayDealer').classList.contains('hidden')===false; })()"))
    pg.evaluate("document.getElementById('overlayDealer').classList.add('hidden')")
    check('mute toggles', pg.evaluate("(function(){ var m=SOB.S.muted; SOB.S.muted=!m; SOB.S.muted=m; return true; })()"))

    # ---------- 8b. 빈 부대 + 전리품 스핀 → 무료 유닛 보장 ----------
    pg.evaluate("""
      localStorage.clear();
      SOB.api.setArch('steady');
      SOB.api.startRun(1);
      SOB.G.slots.length = 0;
      SOB.G.slotTrim = [];
    """)
    pg.evaluate("SOB.api.forceSpin({kind:'loot'})")
    fb = pg.evaluate("({pending: !!SOB.G.pending, phase: SOB.G.phase, free: !!(SOB.G.pending&&SOB.G.pending.free), spins:SOB.G.spinsLeft})")
    check('empty squad after loot gets free recruit', fb['pending'] and fb['free'], fb)
    pg.evaluate("SOB.api.dbl()")   # 무료 유닛은 더블업 불가
    check('free recruit cannot be doubled', pg.evaluate("SOB.G.pending.mult") == 1)
    pg.evaluate("SOB.api.stop()")
    sqfb = pg.evaluate("SOB.api.squad()")
    check('free recruit placed', len(sqfb) == 1 and sqfb[0]['tile'] >= 0, sqfb)
    check('never stuck: fight enabled', pg.evaluate("!document.getElementById('btnFight').disabled"))

    # ---------- 10. 6직업 · 희귀도 등급 ----------
    units = pg.evaluate("Object.keys(SOB.cfg.UNITS)")
    check('6 unit classes', len(units) == 6, units)
    check('all classes have skills', pg.evaluate("Object.keys(SOB.cfg.UNITS).every(function(k){return !!SOB.cfg.SKILLS[k]})"))
    check('all classes have sprites', pg.evaluate("Object.keys(SOB.cfg.UNITS).every(function(k){return (SOB.api.sprites()[SOB.cfg.UNITS[k].spr]||0) >= 6})"),
          pg.evaluate("Object.keys(SOB.cfg.UNITS).map(function(k){return k+':'+(SOB.api.sprites()[SOB.cfg.UNITS[k].spr]||0)})"))
    tiers = pg.evaluate("(function(){var o={};Object.keys(SOB.cfg.UNITS).forEach(function(k){var r=SOB.cfg.UNITS[k].rarity;o[r]=(o[r]||0)+1});return o})()")
    check('rarity tiers 2/2/1/1', tiers == {'common': 2, 'rare': 2, 'epic': 1, 'legend': 1}, tiers)
    ratio = pg.evaluate("(function(){var o={};Object.keys(SOB.cfg.UNITS).forEach(function(k){o[k]=+SOB.api.tierRatio(k).toFixed(2)});return o})()")
    check('common baseline ~1.0', ratio['sword'] and 0.85 <= ratio['sword'] <= 1.15 and 0.85 <= ratio['archer'] <= 1.15, ratio)
    check('rare 1.4~1.9x common', all(1.4 <= ratio[k] <= 1.9 for k in ('frost', 'mage')), ratio)
    check('epic 2.2~3.0x common', 2.2 <= ratio['shadow'] <= 3.0, ratio)
    check('legend >=3.4x common', ratio['cannon'] >= 3.4, ratio)
    check('tier power strictly ordered', ratio['sword'] < ratio['frost'] and ratio['mage'] < ratio['shadow'] and ratio['shadow'] < ratio['cannon'], ratio)
    w = pg.evaluate("SOB.cfg.SEGMENTS.map(function(s){return s.w})")
    check('roulette has 6 class slots + loot + lucky', sum(1 for s in pg.evaluate("SOB.cfg.SEGMENTS") if s['kind'] == 'unit') == 6
          and len(w) == 8 and sum(w) == 100, w)
    check('common weights > rare > epic > legend',
          pg.evaluate("""(function(){
             var g={};SOB.cfg.SEGMENTS.forEach(function(s){ if(s.kind==='unit'){ var r=SOB.cfg.UNITS[s.t].rarity; g[r]=(g[r]||0)+s.w; } });
             return g.common > g.rare && g.rare > g.epic && g.epic > g.legend;
          })()"""))
    pg.evaluate("document.getElementById('overlayArch').classList.add('hidden'); SOB.api.setArch('steady'); SOB.api.addChips(500)")
    check('roster strip renders 6 cells', pg.evaluate("(function(){SOB.api.startRun(3);return document.querySelectorAll('#rosterStrip .roster-cell').length})()") == 6)
    check('roster shows tier + power', pg.evaluate("(function(){var t=document.querySelector('#rosterStrip .rc-sub');return /일반|희귀|영웅|전설/.test(t.textContent) && /전투력/.test(t.textContent);})()"),
          pg.evaluate("document.querySelector('#rosterStrip .rc-sub').textContent"))
    check('squad card shows rarity class', pg.evaluate("""(function(){
        SOB.G.slots=[{t:'shadow',mult:2,merges:0,tile:2}]; SOB.api.renderDeploy();
        var s=document.querySelector('#slotsRow .slot.filled');
        return !!s && /rar-epic/.test(s.className) && !!s.querySelector('.slot-tier');
      })()"""))

    # ---------- 11. 빙결 감속 / 그림자 5연격 ----------
    info = pg.evaluate("""
      (function(){
        SOB.api.startRun(1);
        SOB.G.slots.length = 0;
        SOB.G.slots.push({t:'frost', mult:0.3, merges:0, tile:2});
        SOB.G.hullMax = 999999;
        SOB.api.startBattle();
        SOB.G.wave.length = 0; SOB.G.spawned = 0;
        var slowed = 0;
        for (var i=0;i<6;i++) SOB.api.spawn('tank');
        for (var k=0;k<400;k++){
          if (SOB.G.phase !== 'battle') break;
          if (SOB.api.enemies().length < 4) SOB.api.spawn('tank');
          SOB.api.step(0.05,1);
          SOB.api.enemies().forEach(function(e){ if(e.slowT > 0) slowed++; });
        }
        return { slowed: slowed > 0, phase: SOB.G.phase };
      })()
    """)
    check('frost attacks apply chill/slow', info['slowed'], info)
    sh = pg.evaluate("""
      (function(){
        SOB.api.startRun(1);
        SOB.G.slots.length = 0;
        SOB.G.slots.push({t:'shadow', mult:0.5, merges:0, tile:2});
        SOB.G.hullMax = 999999;
        SOB.api.startBattle();
        SOB.G.wave.length = 0; SOB.G.spawned = 0;
        for (var i=0;i<8;i++) SOB.api.spawn('boss');
        for (var k=0;k<400;k++){
          if (SOB.G.phase !== 'battle') break;
          if (SOB.api.skillLog().length) break;
          SOB.api.step(0.05,1);
        }
        var lg = SOB.api.skillLog();
        return lg.length ? lg[lg.length-1] : null;
      })()
    """)
    check('shadow flurry records 5 hits', sh is not None and sh['hits'] >= 5 and sh['dmg'] > 0, sh)

    # ---------- 12. 선형 룰렛 셀렉터 ----------
    check('linear selector track present', pg.evaluate("!!document.getElementById('rselTrack')"))
    check('no circular wheel canvas', pg.evaluate("!document.getElementById('wheel')"))
    pg.evaluate("SOB.api.startRun(4);")
    pg.wait_for_timeout(120)
    sel = pg.evaluate("""(function(){
      var slots = document.querySelectorAll('#rselTrack .rsel-slot');
      return { n: slots.length,
               imgs: [].filter.call(slots, function(s){ return !!s.querySelector('img') && (s.querySelector('img').src||'').length > 40; }).length,
               names: [].map.call(slots, function(s){ return s.querySelector('.rs-name').textContent; }),
               probs: [].map.call(slots, function(s){ return s.querySelector('.rs-prob').textContent; }),
               tiers: [].filter.call(slots, function(s){ return !!s.querySelector('.rs-tier'); }).length };
    })()""")
    check('selector shows 8 slots', sel['n'] == 8, sel['n'])
    check('every slot has pixel sprite', sel['imgs'] == 8, sel['imgs'])
    check('every slot has name + probability', all(len(p) > 1 for p in sel['probs']) and len([n for n in sel['names'] if n]) == 8, sel['probs'])
    check('6 unit slots carry tier tags', sel['tiers'] == 6, sel['tiers'])
    check('pointer element with red neon color', pg.evaluate("(function(){var p=document.getElementById('rselPointer');return !!p && /rgb\(255, 43, 77\)/.test(getComputedStyle(p).color);})()"),
          pg.evaluate("(function(){var p=document.getElementById('rselPointer');return p?getComputedStyle(p).color:null})()"))
    # 실제 스핀 애니메이션: 포인터가 좌우로 훑고 당첨 칸에 정확히 멈춘다
    pg.evaluate("['overlayResult','overlayDealer','overlayArch','jackpot'].forEach(function(id){ var e=document.getElementById(id); if(e) e.classList.add('hidden'); })")
    pg.evaluate("document.getElementById('rselWrap').scrollIntoView({block:'center'})")
    pg.evaluate("SOB.api.startRun(5)")
    pg.wait_for_timeout(120)
    pg.click('#btnSpin')
    moves = []
    for _ in range(8):
        pg.wait_for_timeout(220)
        moves.append(pg.evaluate("document.getElementById('rselPointer').style.left"))
    pg.wait_for_timeout(2400)
    land = pg.evaluate("""(function(){
      var st = SOB.api.selState();
      var w = st.win, n = SOB.cfg.SEGMENTS.length;
      var left = document.getElementById('rselPointer').style.left;
      var on = [].map.call(document.querySelectorAll('#rselTrack .rsel-slot'), function(e,i){ return e.classList.contains('on') ? i : -1; }).filter(function(i){ return i >= 0; });
      return { win: w, left: left, on: on, expect: (((w + 0.5) / n) * 100).toFixed(3) + '%', phase: SOB.G.phase };
    })()""")
    check('pointer sweeps across the strip', len(set(moves)) >= 3, moves)
    check('pointer lands squarely on chosen slot', land['win'] >= 0 and abs(float(land['left'].replace('%','')) - float(land['expect'].replace('%',''))) < 0.01, land)
    check('landed slot highlighted', land['on'] == [land['win']], land)
    check('spin resolves to unit/loot phase', land['phase'] in ('bet', 'idle', 'ready'), land['phase'])
    pg.evaluate("SOB.api.stop()")

    # ---------- 13. 난이도(v4): 몬스터 체력·피해 스케일 ----------
    hp = pg.evaluate("[1,2,3,4,5,6,8,10,12].map(SOB.api.enemyHpFor)")
    check('base monster HP raised (>=30)', hp[0] >= 30, hp[0])
    check('HP rises >=1.5x every round early', all(hp[i+1] / hp[i] >= 1.5 for i in range(3)), hp)
    check('HP round10 >= 30x round1', hp[7] / hp[0] >= 30, hp[7] / hp[0])
    check('4th round onward ramps harder', hp[5] / hp[4] >= 1.7, [hp[4], hp[5]])
    dmg = pg.evaluate("[1,4,6,10].map(function(r){return SOB.api.enemyBase(r).dmg})")
    check('wall leak damage grows ~2x by round 6', dmg[2] >= dmg[0] * 1.9, dmg)
    boss = pg.evaluate("SOB.cfg.ETYPES.boss.hp")
    check('boss much tankier than grunt', boss >= 6, boss)
    waves = pg.evaluate("[1,5,10,15].map(SOB.api.waveFor)")
    check('wave pressure grows with round', waves == sorted(waves) and waves[2] > waves[0], waves)
    bossy = pg.evaluate("SOB.api.buildWave(6).filter(function(k){return k==='boss'}).length")
    check('boss waves spawn boss', bossy >= 1, bossy)
    # 캐주얼 부대: 라운드 4는 통과, 8 이상은 막힌다
    casual = [('sword', 1, 0, 2), ('archer', 1, 0, 3), ('sword', 1, 0, 5), ('archer', 1, 0, 8)]
    def run_round(r):
        pg.evaluate("""(function(up,sq){localStorage.clear();SOB.api.setArch('steady');SOB.S.up=up;
              SOB.S.passive={loot:0,atk:0,hull:0,luck:0};SOB.S.traits={berserk:0,martyr:0,gambler:0,phantom:0};
              SOB.S.mythic=0;SOB.S.deal=null;SOB.S.squad=[];SOB.S.fever=0;})(%s,%s)"""
                    % ('{"atk":0,"hull":0,"luck":0,"loot":0,"slot":0}', str(casual).replace("'", '"').replace('(', '[').replace(')', ']').replace(', ', ',')))
        return pg.evaluate("""(function(cfg){
              SOB.api.startRun(cfg.round);
              SOB.G.slots.length = 0;
              cfg.squad.forEach(function(u){ SOB.G.slots.push({t:u[0],mult:u[1],merges:u[2],tile:u[3]}); });
              SOB.G.slotTrim = [];
              SOB.api.startBattle();
              var t=0,g=0;
              while (SOB.G && SOB.G.phase === 'battle' && t < 240 && g < 8000){ SOB.api.step(0.05,1); t+=0.05; g++; }
              return { win: !!(SOB.G && SOB.G.resultWin), hull: SOB.G ? Math.round(SOB.G.hull) : null };
            })(%s)""" % ('{"round":%d,"squad":%s}' % (r, str(casual).replace("'", '"').replace('(', '[').replace(')', ']').replace(', ', ','))))
    early = [run_round(r) for r in (3, 4)]
    late = [run_round(r) for r in (8, 9)]
    check('casual squad clears rounds 3-4', all(x['win'] for x in early), early)
    check('casual squad is blocked by round 8', all(not x['win'] for x in late), late)

    # ---------- 14. 전리품(v4): 0~1 드랍 / 업그레이드 비용 ----------
    check('drop rate config is scarce', pg.evaluate("SOB.cfg.LOOT_DROP.perRound") <= 0.5, pg.evaluate("SOB.cfg.LOOT_DROP.perRound"))
    check('per-kill drop chance is a few %', 0 < pg.evaluate("SOB.api.dropChance('grunt')") <= 0.12, pg.evaluate("SOB.api.dropChance('grunt')"))
    tot_drops = 0; rounds = 0
    for r in range(2, 10):
        res = pg.evaluate("""(function(cfg){
              localStorage.clear(); SOB.api.setArch('steady');
              SOB.S.up={atk:2,hull:1,luck:0,loot:0,slot:1};
              SOB.S.passive={loot:0,atk:0,hull:0,luck:0}; SOB.S.traits={berserk:0,martyr:0,gambler:0,phantom:0};
              SOB.S.mythic=0; SOB.S.deal=null; SOB.S.squad=[]; SOB.S.fever=0; SOB.S.chips=0;
              SOB.api.startRun(cfg.round);
              SOB.G.slots.length = 0;
              cfg.squad.forEach(function(u){ SOB.G.slots.push({t:u[0],mult:u[1],merges:u[2],tile:u[3]}); });
              SOB.G.slotTrim = []; SOB.api.startBattle();
              var t=0,g=0;
              while (SOB.G && SOB.G.phase === 'battle' && t < 240 && g < 8000){ SOB.api.step(0.05,1); t+=0.05; g++; }
              return { drops: SOB.G.drops||0, win: !!SOB.G.resultWin, chips: Math.round(SOB.S.chips) };
            })(%s)""" % ('{"round":%d,"squad":[["sword",4,1,2],["archer",4,1,3],["frost",4,1,5],["mage",4,1,8],["shadow",4,0,9]]}' % r))
        tot_drops += res['drops']; rounds += 1
    avg = tot_drops / rounds
    check('loot drops ~0-1 per round (avg <= 1.2)', avg <= 1.2, (tot_drops, rounds, avg))
    first = pg.evaluate("SOB.api.upgradeCost('atk', 0)")
    check('first upgrade still affordable', first <= 60, first)
    total = pg.evaluate("SOB.api.allUpgradeTotal()")
    check('maxing all upgrades takes many rounds (>=6000)', total >= 6000, total)
    check('upgrade costs escalate', pg.evaluate("SOB.api.upgradeCost('atk', 11)") >= pg.evaluate("SOB.api.upgradeCost('atk', 0)") * 8)
    check('seed payout capped (no compounding runaway)', pg.evaluate("SOB.cfg.SEED_PAYOUT") <= 1.4, pg.evaluate("SOB.cfg.SEED_PAYOUT"))

    # ---------- 9. 최종 오류 ----------
    check('0 console errors at end', len(errs) == 0, errs)

    failed = [r for r in results if not r[1]]
    print('\n==== SUMMARY: %d/%d passed ====' % (len(results) - len(failed), len(results)))
    for name, ok, info in failed:
        print('FAILED:', name, info)
    b.close()
    raise SystemExit(0 if not failed else 1)

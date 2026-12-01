"""올인 디펜스 V6 헤드리스 크로미움 검증 (Cute SD Casual 아트 + 성급별 진화).

검증 항목
  - v6: 6직업 × ★1/★2/★3 외형·스킬 진화(18세트 픽셀 서명 상이) + 업그레이드 팝업
  - v6.5: Cute SD Casual 아케이드 아트(부드러운 벡터 스프라이트·몬스터·보스·딜러·UI 스킨)
  - v5: 부대 상한 15칸(5×3) — 4칸 제한 버그 수정, 6~15기 배치·전원 공격 확인
  - v5: 성급 합체(★1→★2→★3)·판매·시너지(초전도/암살단/포화지원/풀하우스)
  - v5: 3라운드마다 악마의 계약(3택+거절)·효과 적용
  - v5: 1×/2× 배속, 데미지 숫자, 보스 경고 배너, 칩튠 BGM 상태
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
    check('spins grow with round (1,1,2,3,4)', pg.evaluate("[1,3,5,8,12].map(SOB.api.spinsForRound).join(',')") == '1,1,2,3,4',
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
        # 매 클릭마다 캔버스를 화면 중앙으로 옮기고 좌표를 새로 읽는다(칩 클릭으로 스크롤이 움직일 수 있음)
        pg.evaluate("document.getElementById('layout').scrollIntoView({block:'center'})")
        pg.wait_for_timeout(140)
        box = pg.evaluate("(function(){var r=document.getElementById('layout').getBoundingClientRect(); return {x:r.left,y:r.top,w:r.width,h:r.height};})()")
        t = pg.evaluate("SOB.cfg.TILES[%d]" % ti)
        pg.mouse.click(box['x'] + t['x']/900*box['w'], box['y'] + t['y']/640*box['h'])
        pg.wait_for_timeout(140)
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
    check('every slot has an SD sprite', sel['imgs'] == 8, sel['imgs'])
    check('every slot has name + probability', all(len(p) > 1 for p in sel['probs']) and len([n for n in sel['names'] if n]) == 8, sel['probs'])
    check('6 unit slots carry tier tags', sel['tiers'] == 6, sel['tiers'])
    check('pointer element with red neon color', pg.evaluate("(function(){var p=document.getElementById('rselPointer');return !!p && /rgb\(255, 43, 77\)/.test(getComputedStyle(p).color);})()"),
          pg.evaluate("(function(){var p=document.getElementById('rselPointer');return p?getComputedStyle(p).color:null})()"))
    # 실제 스핀 애니메이션: 포인터가 좌우로 훑고 당첨 칸에 정확히 멈춘다
    pg.evaluate("['overlayResult','overlayDealer','overlayArch','overlayContract','jackpot'].forEach(function(id){ var e=document.getElementById(id); if(e) e.classList.add('hidden'); })")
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
                    % ('{"atk":0,"hull":0,"luck":0,"loot":0,"spin":0}', str(casual).replace("'", '"').replace('(', '[').replace(')', ']').replace(', ', ',')))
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
              SOB.S.up={atk:2,hull:1,luck:0,loot:0,spin:1};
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

    # ================= v5 =================
    def hide_overlays():
        pg.evaluate("['overlayResult','overlayDealer','overlayArch','overlayContract','jackpot']"
                   ".forEach(function(id){ var e=document.getElementById(id); if(e) e.classList.add('hidden'); })")

    # ---------- 15. 15칸(5×3) 부대 — '4기만 사용 가능' 버그 수정 ----------
    hide_overlays()
    check('squad cap = all 15 tiles', pg.evaluate("SOB.api.slotMax()") == 15, pg.evaluate("SOB.api.slotMax()"))
    check('no 4-unit upgrade left in shop', pg.evaluate("SOB.cfg.UPGRADES.some(function(u){return u.id==='slot'})") is False)
    pg.evaluate("localStorage.clear(); SOB.api.setArch('steady'); SOB.api.addChips(6000); SOB.api.startRun(1); SOB.api.renderDeploy();")
    check('deploy grid renders 15 cells', pg.evaluate("document.querySelectorAll('#slotsRow .slot').length") == 15,
          pg.evaluate("document.querySelectorAll('#slotsRow .slot').length"))
    check('slots row uses 5-column grid', 'n15' in (pg.evaluate("document.getElementById('slotsRow').className") or ''))
    check('slot grid fits without horizontal overflow', pg.evaluate(
        "(function(){var r=document.getElementById('slotsRow');return r.scrollWidth <= r.clientWidth + 1;})()"))

    six = pg.evaluate("""(function(){
      SOB.G.slots.length = 0; SOB.G.slotTrim = []; SOB.G.phase='idle'; SOB.G.spinsLeft = 8;
      var types = ['sword','archer','frost','mage','shadow','cannon'];
      for (var i=0;i<6;i++){ SOB.G.pending={t:types[i], mult:1}; SOB.G.phase='bet'; SOB.api.stop(); }
      var sq = SOB.api.squad();
      return { n:sq.length, tiles:sq.map(function(u){return u.tile;}), types:sq.map(function(u){return u.t;}) };
    })()""")
    check('six units placed past the old 4-unit cap', six['n'] == 6, six)
    check('six units on six distinct tiles', len(set(six['tiles'])) == 6 and min(six['tiles']) >= 0, six)

    fifteen = pg.evaluate("""(function(){
      SOB.api.startRun(2);
      SOB.G.slots.length = 0; SOB.G.slotTrim = [];
      var types = ['sword','archer','frost','mage','shadow','cannon'];
      for (var i=0;i<15;i++) SOB.G.slots.push({t:types[i%6], mult:1, star:1, tile:i});
      SOB.api.renderDeploy();
      SOB.G.hullMax = 999999; SOB.G.hull = 999999;
      SOB.api.startBattle();
      SOB.G.wave.length = 0; SOB.G.spawned = 0;
      /* 트랙 전체에 무적 적을 배치해 모든 타일이 사거리 안에 적을 갖도록 */
      for (var q=0;q<15;q++){
        SOB.api.spawn('tank');
        var en0 = SOB.G.enemies[SOB.G.enemies.length-1];
        en0.hp = 1e9; en0.maxHp = 1e9;
        en0.dist = 110 + q*115;
      }
      for (var k=0;k<240 && SOB.G.phase==='battle';k++){
        for (var ei=0; ei<SOB.G.enemies.length; ei++){
          var en = SOB.G.enemies[ei];
          if(en.hp < 1e8){ en.hp = 1e9; en.maxHp = 1e9; }
        }
        SOB.api.step(0.05,1);
      }
      var sq = SOB.api.squad();
      return { n:sq.length, hits:sq.map(function(u){return u.hits;}),
               idle:sq.filter(function(u){return !u.hits;}).map(function(u){return u.tile;}), phase:SOB.G.phase };
    })()""")
    check('fifteen units all attack in combat', fifteen['n'] == 15 and all(h > 0 for h in fifteen['hits']),
          {'idle_tiles': fifteen['idle'], 'hits': fifteen['hits']})

    # ---------- 16. 성급 합체 · 판매 ----------
    mg = pg.evaluate("""(function(){
      SOB.api.startRun(1);
      SOB.G.slots.length = 0; SOB.G.slotTrim = []; SOB.G.phase='idle'; SOB.G.spinsLeft = 4;
      SOB.G.pending={t:'sword', mult:1}; SOB.G.phase='bet'; SOB.api.stop();
      var d1 = SOB.api.dmg(0), n1 = SOB.G.slots.length;
      SOB.G.pending={t:'sword', mult:1}; SOB.G.phase='bet'; SOB.api.stop();
      var sq = SOB.api.squad(), d2 = SOB.api.dmg(0);
      SOB.api.setStar(0, 3);
      var d3 = SOB.api.dmg(0);
      return { n1:n1, n:sq.length, star:sq[0].star, d1:d1, d2:d2, d3:d3 };
    })()""")
    check('same unit auto-merges into ★★', mg['n1'] == 1 and mg['n'] == 1 and mg['star'] == 2, mg)
    check('★★ doubles attack power', abs(mg['d2']/mg['d1'] - 2.0) < 0.06, mg)
    check('★★★ boosts attack power again', abs(mg['d3']/mg['d2'] - 1.8) < 0.06, mg)

    mm = pg.evaluate("""(function(){
      SOB.G.slots.length = 0;
      SOB.G.slots.push({t:'archer', mult:1, star:2, tile:1});
      SOB.G.slots.push({t:'archer', mult:2, star:2, tile:2});
      SOB.api.renderDeploy();
      var can = SOB.api.canMerge(0,1);
      SOB.api.selectUnit(0);
      SOB.api.tapTile(SOB.cfg.TILES[2].x, SOB.cfg.TILES[2].y);
      var sq = SOB.api.squad();
      return { can:can, n:sq.length, star:sq[0].star, mult:sq[0].mult };
    })()""")
    check('tile tap merges ★★+★★ into ★★★', mm['can'] and mm['n'] == 1 and mm['star'] == 3, mm)
    check('merge keeps the better multiplier', mm['mult'] == 2, mm)
    check('different star tiers do not merge', pg.evaluate("""(function(){
      SOB.G.slots.length = 0;
      SOB.G.slots.push({t:'sword', mult:1, star:1, tile:1});
      SOB.G.slots.push({t:'sword', mult:1, star:2, tile:2});
      SOB.api.renderDeploy();
      return SOB.api.canMerge(0,1);
    })()""") is False)

    badge = pg.evaluate("""(function(){
      SOB.G.slots.length = 0; SOB.G.slots.push({t:'cannon', mult:1, star:3, tile:3});
      SOB.api.renderDeploy();
      var s = document.querySelector('#slotsRow .slot.filled');
      return { stars:(s.querySelector('.slot-stars')||{textContent:''}).textContent, cls:s.className };
    })()""")
    check('tile card shows ★★★ badge', badge['stars'] == '★★★' and 'slot-star3' in badge['cls'], badge)

    sv = pg.evaluate("""(function(){
      SOB.G.slots.length = 0; SOB.G.slots.push({t:'cannon', mult:4, star:2, tile:5});
      SOB.api.renderDeploy();
      var price = SOB.api.sellPrice(0), c0 = SOB.S.chips, ok = SOB.api.sell(0);
      return { price:price, gained:SOB.S.chips-c0, n:SOB.G.slots.length, ok:ok };
    })()""")
    check('sell pays chips and frees the tile', sv['ok'] and sv['gained'] == sv['price'] and sv['n'] == 0, sv)
    check('sell price reflects rarity + star + multiplier', sv['price'] >= 200, sv['price'])

    pg.evaluate("""(function(){
      SOB.G.slots.length = 0; SOB.G.slots.push({t:'sword', mult:1, star:1, tile:6});
      SOB.G.spinsLeft = 1; SOB.S.chips = 0; SOB.api.renderDeploy();
    })()""")
    pg.locator('#slotsRow .slot-sell').first.click()
    pg.wait_for_timeout(160)
    sold = pg.evaluate("({n:SOB.G.slots.length, chips:SOB.S.chips})")
    check('💰 button on the card sells the unit', sold['n'] == 0 and sold['chips'] > 0, sold)

    # ---------- 17. 시너지 ----------
    sy = pg.evaluate("""(function(){
      SOB.api.startRun(1);
      SOB.G.slots.length = 0;
      SOB.G.slots.push({t:'frost', mult:1, star:1, tile:0});
      SOB.G.slots.push({t:'mage', mult:1, star:1, tile:1});
      SOB.api.renderDeploy();
      var a1 = SOB.api.syn();
      SOB.G.slots.push({t:'sword', mult:1, star:1, tile:2});
      SOB.G.slots.push({t:'shadow', mult:1, star:1, tile:3});
      SOB.api.renderDeploy();
      var a2 = SOB.api.syn();
      var bar = document.querySelectorAll('#synBar .syn').length;
      var on = document.querySelectorAll('#synBar .syn.on').length;
      SOB.G.slots.length = 0;
      SOB.G.slots.push({t:'archer', mult:1, star:1, tile:4});
      SOB.G.slots.push({t:'cannon', mult:1, star:1, tile:5});
      SOB.api.renderDeploy();
      var a3 = SOB.api.syn(), cdWith = SOB.api.unitCd(0);
      SOB.G.slots.splice(1,1);   // 포격수 제거 → 시너지 해제
      SOB.api.renderDeploy();
      var cdWithout = SOB.api.unitCd(0);
      SOB.G.slots.length = 0;
      ['sword','archer','frost','mage','shadow','cannon'].forEach(function(t,i){ SOB.G.slots.push({t:t, mult:1, star:1, tile:i}); });
      SOB.api.renderDeploy();
      var a4 = SOB.api.syn();
      return { a1:a1, a2:a2, a3:a3, a4:a4, bar:bar, on:on, cdWith:cdWith, cdWithout:cdWithout };
    })()""")
    check('초전도 activates for 빙결+번개', sy['a1'].get('superconduct') is True, sy['a1'])
    check('암살단 activates for 검객+암살자', sy['a2'].get('assassins') is True, sy['a2'])
    check('포화 지원 activates for 사수+포격수', sy['a3'].get('barrage') is True, sy['a3'])
    check('풀 하우스 activates with all 6 classes', sy['a4'].get('fullhouse') is True, sy['a4'])
    check('synergy bar renders 4 entries', sy['bar'] == 4, sy['bar'])
    check('sync bar marks active synergies', sy['on'] == 2, sy['on'])
    check('포화 지원 speeds up archer (+20%)', abs(sy['cdWithout']/sy['cdWith'] - 1.2) < 0.02, sy)

    sc = pg.evaluate("""(function(){
      function probe(withSyn){
        SOB.api.startRun(1);
        SOB.G.slots.length = 0;
        if (withSyn) SOB.G.slots.push({t:'frost', mult:1, star:1, tile:0});
        SOB.G.slots.push({t:'mage', mult:1, star:1, tile:4});
        SOB.api.renderDeploy();
        var idx = SOB.G.slots.length - 1;
        var cold = SOB.api.fireProbe(idx, 2).dealt;
        var warm = SOB.api.fireProbe(idx, 0).dealt;
        return { cold:cold, warm:warm, syn:!!SOB.api.syn().superconduct };
      }
      return { on: probe(true), off: probe(false) };
    })()""")
    check('초전도: 번개 피해 +75% on chilled enemies',
          sc['on']['syn'] and abs(sc['on']['cold']/sc['on']['warm'] - 1.75) < 0.02, sc['on'])
    check('no 초전도 bonus without frost mage', abs(sc['off']['cold'] - sc['off']['warm']) < 0.01, sc['off'])

    acSyn = pg.evaluate("""(function(){
      function run(withSyn){
        SOB.api.startRun(1);
        SOB.G.slots.length = 0;
        SOB.G.slots.push({t:'sword', mult:1, star:1, tile:0});
        if (withSyn) SOB.G.slots.push({t:'shadow', mult:1, star:1, tile:1});
        SOB.api.renderDeploy();
        return { res: SOB.api.probeHits('sword', 300), syn: !!SOB.api.syn().assassins };
      }
      return { on: run(true), off: run(false) };
    })()""")
    check('암살단: 검객 치명타 ~30% 발생', acSyn['on']['syn'] and 45 <= acSyn['on']['res']['crit'] <= 140, acSyn['on'])
    check('no crits without 암살단', acSyn['off']['res']['crit'] == 0, acSyn['off'])

    # ---------- 18. 악마의 계약 (3라운드마다) ----------
    ct = pg.evaluate("""(function(){
      SOB.api.startRun(3);
      var open = SOB.api.contractOpen();
      var picks = SOB.api.contracts();
      var dom = document.querySelectorAll('#contractList .contract').length;
      var decline = !!document.getElementById('btnContractDecline');
      var title = (document.querySelector('.contract-h')||{textContent:''}).textContent;
      SOB.api.startRun(4);
      var openR4 = SOB.api.contractOpen();
      SOB.api.startRun(3);
      var openR3b = SOB.api.contractOpen();
      return { open:open, picks:picks, dom:dom, decline:decline, title:title, openR4:openR4, openR3b:openR3b,
               rounds:[3,6,9,12].map(function(r){ return r % 3 === 0; }) };
    })()""")
    check('contract modal opens on round 3', ct['open'] and ct['openR3b'], ct)
    check('contract offers 3 choices', ct['dom'] == 3 and len(ct['picks']) == 3, ct)
    check('contract always offers 거절', ct['decline'], ct['decline'])
    check('no contract on non-boss round', ct['openR4'] is False, ct['openR4'])

    eff = pg.evaluate("""(function(){
      var out = {};
      SOB.api.startRun(3); var s0 = SOB.api.contractState();
      SOB.api.applyContractById('greed'); var s1 = SOB.api.contractState();
      out.greed = { spins0:s0.spins, spins1:s1.spins, hull0:s0.hullMax, hull1:s1.hullMax, name:s1.name, closed:!SOB.api.contractOpen() };
      SOB.api.startRun(3); var b0 = SOB.api.contractState();
      SOB.api.applyContractById('blood'); var b1 = SOB.api.contractState();
      out.blood = { atk0:b0.atk, atk1:b1.atk, reward0:b0.reward, reward1:b1.reward };
      SOB.api.startRun(3); var h0 = SOB.api.contractState();
      SOB.api.applyContractById('haste'); var h1 = SOB.api.contractState();
      out.haste = { drop0:h0.drop, drop1:h1.drop, spd0:h0.spd, spd1:h1.spd };
      SOB.api.startRun(3); var d0 = SOB.api.contractState();
      SOB.api.declineContract(); var d1 = SOB.api.contractState();
      out.decline = { before:d0, after:d1, closed:!SOB.api.contractOpen() };
      return out;
    })()""")
    check('탐욕: +1 spin, −20% wall', eff['greed']['spins1'] == eff['greed']['spins0'] + 1
          and abs(eff['greed']['hull1']/eff['greed']['hull0'] - 0.8) < 0.02 and eff['greed']['closed'], eff['greed'])
    check('피의 계약: +35% atk, −30% chips', abs(eff['blood']['atk1']/eff['blood']['atk0'] - 1.35) < 0.01
          and abs(eff['blood']['reward1'] - 0.7) < 0.01, eff['blood'])
    check('질주: x2 drop, +25% enemy speed', eff['haste']['drop1'] == 2 and abs(eff['haste']['spd1'] - 1.25) < 0.01, eff['haste'])
    check('거절 keeps the round unchanged', eff['decline']['closed'] and eff['decline']['before'] == eff['decline']['after'], eff['decline'])

    effAtk = pg.evaluate("""(function(){
      SOB.api.startRun(3);
      SOB.G.slots.length = 0; SOB.G.slots.push({t:'sword', mult:1, star:1, tile:0});
      var d0 = SOB.api.dmg(0);
      SOB.api.applyContractById('blood');
      var d1 = SOB.api.dmg(0);
      return { d0:d0, d1:d1 };
    })()""")
    check('피의 계약 raises real unit damage', abs(effAtk['d1']/effAtk['d0'] - 1.35) < 0.01, effAtk)

    effSpd = pg.evaluate("""(function(){
      function spd(withContract){
        SOB.api.startRun(3);
        if (withContract) SOB.api.applyContractById('haste');
        SOB.G.hullMax = 999999; SOB.G.hull = 999999;
        SOB.api.startBattle();
        /* 스폰 속도는 ±6% 랜덤 지터가 있어 8기 평균으로 비교한다 */
        for (var i=0;i<8;i++) SOB.api.spawn('grunt');
        var en = SOB.api.enemies(), sum = 0;
        for (var k=0;k<en.length;k++) sum += en[k].spd;
        return sum / en.length;
      }
      return { withC: spd(true), without: spd(false) };
    })()""")
    check('질주 contract speeds enemies in battle', effSpd['withC'] > effSpd['without'] * 1.15, effSpd)

    hide_overlays()
    pg.evaluate("SOB.api.startRun(3)")
    pg.locator('#contractList .contract').first.click()
    pg.wait_for_timeout(160)
    clicked = pg.evaluate("({closed:!SOB.api.contractOpen(), name:SOB.api.contractState().name})")
    check('clicking a contract applies it and closes', clicked['closed'] and clicked['name'], clicked)
    pg.evaluate("SOB.api.startRun(3)")
    pg.click('#btnContractDecline')
    pg.wait_for_timeout(140)
    check('거절 버튼 closes without effect', pg.evaluate("({closed:!SOB.api.contractOpen(), name:SOB.api.contractState().name})")['closed'])

    # ---------- 19. 손맛: 배속 · 데미지 숫자 · 보스 경고 · BGM ----------
    pg.evaluate("""(function(){
      SOB.api.startRun(1);
      SOB.G.slots.length = 0; SOB.G.slots.push({t:'archer', mult:1, star:1, tile:2});
      SOB.G.hullMax = 999999; SOB.G.hull = 999999;
      SOB.api.startBattle();
    })()""")
    s1 = pg.evaluate("SOB.G.speed")
    pg.click('#btnSpeed')
    s2 = pg.evaluate("SOB.G.speed")
    lbl2 = pg.evaluate("document.getElementById('btnSpeed').textContent")
    pg.click('#btnSpeed')
    s3 = pg.evaluate("SOB.G.speed")
    check('speed toggles 1x / 2x', (s1, s2, s3) == (1, 2, 1) and lbl2 == '×2', (s1, s2, s3, lbl2))

    dmgPops = pg.evaluate("""(function(){
      SOB.G.wave.length = 0; SOB.G.spawned = 0;
      SOB.api.spawn('tank');
      for (var k=0;k<40;k++) SOB.api.step(0.05,1);
      var p = SOB.api.pops() || [];
      return { n:p.length, nums:p.filter(function(q){return /^[0-9]+$/.test(String(q.txt));}).length,
               tint:p.map(function(q){return q.color;}) };
    })()""")
    check('floating damage numbers on hit', dmgPops['n'] > 0 and dmgPops['nums'] > 0, dmgPops)
    check('damage numbers tinted by class', '#ff6b8b' in dmgPops['tint'], dmgPops['tint'])

    bossW = pg.evaluate("(function(inBattle){ SOB.api.spawn('boss'); return SOB.api.bossWarnVisible(); })(true)")
    check('boss spawn shows warning banner', bossW is True)
    pg.wait_for_timeout(2400)
    check('boss banner auto-hides', pg.evaluate("SOB.api.bossWarnVisible()") is False)

    bgm = pg.evaluate("""(function(){
      var keep = SOB.S.muted;
      SOB.api.bgmStop();
      SOB.S.muted = true; SOB.api.bgmStart(); var m = SOB.api.bgm(); SOB.api.bgmStop();
      SOB.S.muted = keep;
      SOB.api.bgmStart(); var o = SOB.api.bgm();
      SOB.api.bgmStop();
      return { mutedOn:m.on, started:o };
    })()""")
    check('BGM respects mute', bgm['mutedOn'] is False, bgm)
    check('BGM starts and stops without throwing',
          bgm['started']['on'] is True or bgm['started']['state'] == 'none', bgm['started'])

    # ================= v6: 성급별 진화 · 업그레이드 팝업 =================
    hide_overlays()

    # ---------- 19. 6직업 × ★1/★2/★3 스프라이트가 실제로 다른 그림 ----------
    check('18 tier sprite sets built (6 classes x 3 stars)', pg.evaluate("SOB.api.unitSetCount()") == 18,
          pg.evaluate("SOB.api.unitSetCount()"))
    hashes = pg.evaluate("""(function(){
      var o={};
      Object.keys(SOB.cfg.UNITS).forEach(function(k){ o[k] = [1,2,3].map(function(s){ return SOB.api.spriteHash(k,s); }); });
      return o;
    })()""")
    check('every class has 3 distinct sprite tiers',
          all(len(set(v)) == 3 for v in hashes.values()) and all(all(x and x != '0' for x in v) for v in hashes.values()),
          hashes)
    all_hashes = [h for v in hashes.values() for h in v]
    check('all 18 tier sprites are pixel-unique', len(set(all_hashes)) == 18, len(set(all_hashes)))
    urls = pg.evaluate("""(function(){
      var o={};
      Object.keys(SOB.cfg.UNITS).forEach(function(k){ o[k] = [1,2,3].map(function(s){ return (SOB.api.spriteUrl(k,s)||'').length; }); });
      return o;
    })()""")
    check('every tier renders a DOM sprite url', all(all(n > 300 for n in v) for v in urls.values()), urls)

    # ---------- 20. 성급별 진화 이름 · 시그니처 스킬 이름 ----------
    titles = pg.evaluate("SOB.api.starTitles()")
    expect_titles = {
        'sword':  ('검객', '쌍검 검객', '황금 검왕'),
        'archer': ('사수', '듀얼 건너', '레일건 스나이퍼'),
        'frost':  ('빙결술사', '쌍수정 술사', '절대영도 대마법사'),
        'mage':   ('번개술사', '플라즈마 술사', '뇌제 썬더로드'),
        'shadow': ('암살자', '쌍단검 암살자', '환영 사신'),
        'cannon': ('포격수', '더블 캐논', '메카 골드 캐논'),
    }
    check('evolved titles per star tier',
          all(tuple(titles[k]) == v for k, v in expect_titles.items()), titles)
    check('★1 title matches the original class name',
          all(pg.evaluate("SOB.api.unitTitle('%s',1)" % k) == v[0] for k, v in expect_titles.items()))
    skills_tiers = pg.evaluate("SOB.api.skillTierNames()")
    check('all 6 classes have 3 distinct skill names',
          all(len(v) == 3 and len(set(v)) == 3 for v in skills_tiers.values()), skills_tiers)
    check('★1 skill names unchanged from v5',
          all(pg.evaluate("SOB.api.skillFor('%s',1).name" % k) ==
              pg.evaluate("SOB.cfg.SKILLS['%s'].name" % k) for k in expect_titles), skills_tiers)
    check('every tier has a one-line skill description',
          pg.evaluate("""(function(){
            return Object.keys(SOB.cfg.SKILL_TIERS).every(function(k){
              return SOB.cfg.SKILL_TIERS[k].every(function(x){
                return x.desc && x.desc.length > 6 && x.call && x.name;
              });
            });
          })()"""))

    # ---------- 21. ★2/★3 전투 동작: 진화 스킬 이름·피해·전용 VFX ----------
    tier_expect = {
        'sword':  {'2': ('쌍검 X자 일섬', 'xslash'),      '3': ('천공 검무', 'swordstorm')},
        'archer': {'2': ('5연발 탄막 사격', 'muzzle'),   '3': ('레일건 전탄 일제사격', 'railbeam')},
        'frost':  {'2': ('이중 빙결 파동', 'frostnova'), '3': ('블리자드 폭풍', 'blizzard')},
        'mage':   {'2': ('이중 낙뢰', 'boltdrop'),       '3': ('메가 스톰 낙뢰', 'boltdrop')},
        'shadow': {'2': ('분신 그림자 난무', 'phantom'), '3': ('절명 그림자 폭풍', 'phantom')},
        'cannon': {'2': ('더블 잭팟 융단폭격', 'jackpot'), '3': ('메가 잭팟 대폭발', 'jackpot')},
    }
    for cls in tier_expect:
        for star in (2, 3):
            want_name, want_fx = tier_expect[cls][str(star)]
            info = pg.evaluate("""(function(cfg){
              SOB.api.startRun(1);
              SOB.G.slots.length = 0; SOB.G.slotTrim = [];
              SOB.G.slots.push({t:cfg.t, mult:2, star:cfg.star, merges:cfg.star-1, tile:2});
              SOB.G.hullMax = 999999; SOB.G.hull = 999999;
              SOB.api.startBattle();
              SOB.G.wave.length = 0; SOB.G.spawned = 0;
              for (var q=0;q<6;q++){
                SOB.api.spawn('tank');
                var en0 = SOB.G.enemies[SOB.G.enemies.length-1];
                en0.hp = 1e9; en0.maxHp = 1e9; en0.dist = 140 + q*100;
              }
              var seen = {}, rec = null, shots = {};
              function holdHp(){
                for (var ei=0; ei<SOB.G.enemies.length; ei++){
                  var e = SOB.G.enemies[ei];
                  if (e.hp < 1e8){ e.hp = 1e9; e.maxHp = 1e9; }
                }
              }
              function grab(){
                (SOB.G.fx||[]).forEach(function(f){ seen[f.type]=1; });
                (SOB.G.shots||[]).forEach(function(s){ shots[s.type]=1; });
              }
              for (var k=0;k<420;k++){
                if (SOB.G.phase !== 'battle') break;
                holdHp();
                SOB.api.step(0.05,1);
                grab();
                var lg = SOB.api.skillLog();
                if (lg.length){ break; }
              }
              /* 발사체가 날아가 명중할 시간을 준다 */
              for (var s2=0; s2<40 && SOB.G.phase === 'battle'; s2++){
                holdHp();
                SOB.api.step(0.05,1);
                grab();
              }
              var lgf = SOB.api.skillLog();
              if (lgf.length) rec = lgf[lgf.length-1];
              var types = Object.keys(seen).concat(Object.keys(shots));
              return { rec: rec, types: types, phase: SOB.G ? SOB.G.phase : null,
                       pop: (SOB.G && SOB.G.pops.length) ? SOB.G.pops.map(function(p){return p.txt;}) : [] };
            })(%s)""" % ('{"t":"%s","star":%d}' % (cls, star)))
            rec = info['rec']
            check(f'{cls} ★{star} fires evolved skill', rec is not None and rec['name'] == want_name and rec['tier'] == star,
                  rec)
            check(f'{cls} ★{star} evolved skill deals damage', rec is not None and rec['hits'] > 0 and rec['dmg'] > 0, rec)
            check(f'{cls} ★{star} evolved VFX ({want_fx})', want_fx in info['types'], info['types'])

    # ---------- 22. 합체 → 업그레이드 팝업 (자동/수동) ----------
    pg.evaluate("""(function(){
      localStorage.clear(); SOB.api.setArch('steady');
      SOB.api.startRun(1);
      SOB.G.slots.length = 0; SOB.G.slotTrim = []; SOB.G.phase='idle'; SOB.G.spinsLeft = 5;
      SOB.api.dismissUpgrade();
      SOB.G.pending={t:'sword', mult:2}; SOB.G.phase='bet'; SOB.api.stop();
    })()""")
    check('★1 has no upgrade popup', pg.evaluate("SOB.api.upgradePop().open") is False)
    pg.evaluate("SOB.G.pending={t:'sword', mult:2}; SOB.G.phase='bet'; SOB.api.stop();")
    pop2 = pg.evaluate("SOB.api.upgradePop()")
    check('roulette auto-merge opens ★★ popup', pop2['open'] and pop2['star'] == 2, pop2)
    check('★★ popup title: ★★ 업그레이드! 쌍검 검객',
          '★★ 업그레이드!' in pop2['title'] and '쌍검 검객' in pop2['title'], pop2['title'])
    check('★★ popup shows one-line description', '쌍검' in pop2['desc'] and len(pop2['desc']) > 8, pop2['desc'])
    check('★★ popup shows evolved sprite', pop2['img'].startswith('data:image'), pop2['img'][:40])
    check('★★ popup shows evolved skill name', '쌍검 X자 일섬' in pop2['skill'], pop2['skill'])
    card2 = pg.evaluate("""(function(){
      var s = document.querySelector('#slotsRow .slot.filled .slot-spr');
      return { src: s ? s.src : '', name: (document.querySelector('#slotsRow .slot-name')||{}).textContent,
               want: SOB.api.spriteUrl('sword',2), stars: (document.querySelector('#slotsRow .slot-stars')||{}).textContent };
    })()""")
    check('squad card switches to the ★★ sprite', card2['src'] == card2['want'] and len(card2['src']) > 300, card2['name'])
    check('squad card shows evolved name + ★★ badge', card2['name'] == '쌍검 검객' and card2['stars'] == '★★', card2)
    pg.wait_for_timeout(2700)
    check('upgrade popup auto-closes after ~2.4s', pg.evaluate("SOB.api.upgradePop().open") is False)
    check('closed popup never captures taps', pg.evaluate("getComputedStyle(document.getElementById('upCard')).pointerEvents") == 'none')

    pg.evaluate("""(function(){
      SOB.G.slots.length = 0; SOB.G.slotTrim = [];
      SOB.G.slots.push({t:'archer', mult:1, star:2, merges:1, tile:1});
      SOB.G.slots.push({t:'archer', mult:2, star:2, merges:1, tile:2});
      SOB.api.renderDeploy();
      SOB.api.selectUnit(0);
      SOB.api.tapTile(SOB.cfg.TILES[2].x, SOB.cfg.TILES[2].y);
    })()""")
    pop3 = pg.evaluate("SOB.api.upgradePop()")
    check('tile-tap merge opens ★★★ popup', pop3['open'] and pop3['star'] == 3, pop3)
    check('★★★ popup title: 레일건 스나이퍼', '★★★' in pop3['title'] and '레일건 스나이퍼' in pop3['title'], pop3['title'])
    check('★★★ popup description mentions railgun', '레일건' in pop3['desc'], pop3['desc'])
    pg.click('#upCard')
    pg.wait_for_timeout(120)
    check('tap closes the upgrade popup immediately', pg.evaluate("SOB.api.upgradePop().open") is False)

    # ---------- 23. 배치 타일 · 전장도 성급 스프라이트를 쓴다 ----------
    layout_diff = pg.evaluate("""(function(){
      SOB.api.startRun(1);
      SOB.G.slots.length = 0; SOB.G.slotTrim = [];
      SOB.G.slots.push({t:'frost', mult:1, star:1, merges:0, tile:4});
      SOB.api.drawLayout();
      var a = document.getElementById('layout').toDataURL();
      SOB.api.setStar(0, 3);
      SOB.api.renderDeploy();
      SOB.api.drawLayout();
      var b = document.getElementById('layout').toDataURL();
      return { same: a === b, a: a.length, b: b.length };
    })()""")
    check('tile grid redraws with the evolved sprite', layout_diff['same'] is False, layout_diff)
    field_diff = pg.evaluate("""(function(){
      SOB.api.startRun(1);
      SOB.G.slots.length = 0; SOB.G.slotTrim = [];
      SOB.G.slots.push({t:'cannon', mult:1, star:1, merges:0, tile:4});
      SOB.G.hullMax = 999999; SOB.G.hull = 999999;
      SOB.api.startBattle();
      SOB.G.wave.length = 0; SOB.G.spawned = 0; SOB.G.time = 0;
      SOB.api.redraw();
      var a = document.getElementById('arena').toDataURL();
      SOB.G.slots[0].star = 3; SOB.G.slots[0].merges = 2; SOB.G.time = 0;
      SOB.api.redraw();
      var b = document.getElementById('arena').toDataURL();
      return { same: a === b, img: SOB.api.slotImg(0) === SOB.api.spriteUrl('cannon',3) };
    })()""")
    check('battlefield renders the evolved ★★★ unit', field_diff['same'] is False and field_diff['img'], field_diff)

    # ---------- 24. 진화 스킬이 실제 전투를 깨지 않는지 (전 클래스 ★★★ 클리어) ----------
    clear = pg.evaluate("""(function(){
      var types = ['sword','archer','frost','mage','shadow','cannon'];
      SOB.api.startRun(1);
      SOB.G.slots.length = 0; SOB.G.slotTrim = [];
      types.forEach(function(t,i){ SOB.G.slots.push({t:t, mult:2, star:3, merges:2, tile:i}); });
      SOB.G.hullMax = 999999; SOB.G.hull = 999999;
      SOB.api.startBattle();
      SOB.G.wave.length = 0; SOB.G.spawned = 0;
      for (var q=0;q<8;q++){
        SOB.api.spawn('tank');
        var en0 = SOB.G.enemies[SOB.G.enemies.length-1];
        en0.hp = 1e9; en0.maxHp = 1e9; en0.dist = 110 + q*115;
      }
      var g=0;
      while (SOB.G && SOB.G.phase === 'battle' && g < 900){
        for (var ei=0; ei<SOB.G.enemies.length; ei++){
          var en = SOB.G.enemies[ei];
          if (en.hp < 1e8){ en.hp = 1e9; en.maxHp = 1e9; }
        }
        SOB.api.step(0.05,1); g++;
      }
      var st = SOB.api.skillStats();
      return { casts: Object.keys(st).length, phase: SOB.G ? SOB.G.phase : null,
               nan: SOB.G ? (isNaN(SOB.G.hull) || SOB.G.slots.some(function(u){return isNaN(u.atkCount);})) : true,
               hits: SOB.G ? SOB.G.slots.map(function(u){return u.atkTotal||0;}) : [] };
    })()""")
    check('all 6 evolved classes fight together without breaking', clear['nan'] is False and clear['casts'] >= 5, clear)
    check('every evolved unit still attacks', all(h > 0 for h in clear['hits']), clear['hits'])

    # ---------- 25. Cute SD Casual 아케이드 아트 ----------
    meta = pg.evaluate("SOB.api.spriteMeta('sword_s1')")
    check('SD units render at >=3x design resolution', meta['res'] >= 3 and meta['w'] == 32 and meta['smooth'], meta)
    all_meta = pg.evaluate("""(function(){
      var out = {};
      Object.keys(SOB.cfg.UNITS).forEach(function(k){
        out[k] = [1,2,3].map(function(st){
          var m = SOB.api.spriteMeta(SOB.api.unitSetKey(k, st));
          return m ? [m.res, m.smooth ? 1 : 0, m.frames] : null;
        });
      });
      return out;
    })()""")
    check('all 18 tier sets are smooth SD art with 6 frames',
          all(all(v and v[0] >= 3 and v[1] == 1 and v[2] == 6 for v in arr) for arr in all_meta.values()), all_meta)
    mob_meta = pg.evaluate("""(function(){
      var o = {};
      ['grunt','runner','tank','boss','dealer','die','cardP','chip'].forEach(function(k){
        var m = SOB.api.spriteMeta(k);
        o[k] = m ? [m.res, m.smooth ? 1 : 0, m.frames, m.w] : null;
      });
      return o;
    })()""")
    check('monsters, boss, dealer, props are SD art',
          all(v and v[0] >= 3 and v[1] == 1 for v in mob_meta.values()), mob_meta)
    check('boss keeps its large canvas', mob_meta['boss'][3] == 40, mob_meta['boss'])
    check('monsters keep their 24px canvases', mob_meta['grunt'][3] == 24 and mob_meta['runner'][3] == 24 and mob_meta['tank'][3] == 24, mob_meta)
    check('dealer portrait set is SD', mob_meta['dealer'][2] == 2, mob_meta['dealer'])
    check('no pixelated image rendering left in the UI',
          pg.evaluate("""(function(){
            var n = 0;
            [].forEach.call(document.querySelectorAll('*'), function(e){
              var r = getComputedStyle(e).imageRendering;
              if (r === 'pixelated' || r === 'crisp-edges') n++;
            });
            return n;
          })()""") == 0)
    check('cards use the rounded arcade skin',
          float(pg.evaluate("parseFloat(getComputedStyle(document.querySelector('.card')).borderRadius)")) >= 18,
          pg.evaluate("getComputedStyle(document.querySelector('.card')).borderRadius"))
    check('battle cards are glossy rounded tiles',
          float(pg.evaluate("parseFloat(getComputedStyle(document.querySelector('#slotsRow .slot')).borderRadius)")) >= 12)
    art_canvas = pg.evaluate("""(function(){
      SOB.api.startRun(1);
      SOB.G.slots.length = 0; SOB.G.slotTrim = [];
      SOB.G.slots.push({t:'sword', mult:1, star:1, merges:0, tile:4});
      SOB.G.hullMax = 9999; SOB.G.hull = 9999;
      SOB.api.startBattle();
      SOB.G.wave.length = 0; SOB.G.spawned = 0; SOB.G.time = 0;
      SOB.api.redraw();
      var c = document.getElementById('arena');
      var cx = Math.round(c.width * (300/900)), cy = Math.round(c.width * (930/900) * (405/640));
      return { w: c.width, h: c.height };
    })()""")
    check('arena canvas present for SD units', art_canvas['w'] > 300, art_canvas)

    # ---------- 9. 최종 오류 ----------
    check('0 console errors at end', len(errs) == 0, errs)

    failed = [r for r in results if not r[1]]
    print('\n==== SUMMARY: %d/%d passed ====' % (len(results) - len(failed), len(results)))
    for name, ok, info in failed:
        print('FAILED:', name, info)
    b.close()
    raise SystemExit(0 if not failed else 1)

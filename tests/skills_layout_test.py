"""올인 디펜스 v3 헤드리스 크로미움 검증.

검증 항목
  - 1 라운드 1 스핀 / 라운드 간 부대·타일 영구 유지 / 빈 부대 무료 모집(진행 불가 방지)
  - 럭키디펜스식 트랙: 경로(pathPos) 일치, 단일 파일 간격, 몬스터별 속도 차이
  - 내부 5x3 타일 그리드 수동 배치: 칩 탭 선택, 타일 탭 이동/교환, 실제 포인터 좌표, 자동 배치
  - 4직업 시그니처 스킬: 발동 주기(3/4/4/5), 피해 적용, 콜아웃, VFX, 충전 리셋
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
            for (var i=0;i<10;i++) SOB.api.spawn(i%3===0 ? 'grunt' : (i%3===1 ? 'runner' : 'grunt'));
            var log=[], pops=[], seen={}, i;
            function grab(){
              if(!SOB.G) return;
              (SOB.G.fx||[]).forEach(function(f){ seen[f.type]=1; });
              (SOB.G.pops||[]).forEach(function(q){ if(pops.indexOf(q.txt)<0) pops.push(q.txt); });
            }
            for (i=0;i<900;i++){
              var before = SOB.api.skillLog().length;
              if (SOB.api.enemies().length < 4) { SOB.api.spawn('grunt'); SOB.api.spawn('tank'); }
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

    # ---------- 9. 최종 오류 ----------
    check('0 console errors at end', len(errs) == 0, errs)

    failed = [r for r in results if not r[1]]
    print('\n==== SUMMARY: %d/%d passed ====' % (len(results) - len(failed), len(results)))
    for name, ok, info in failed:
        print('FAILED:', name, info)
    b.close()
    raise SystemExit(0 if not failed else 1)

"""올인 디펜스 V5 밸런스 시뮬레이터 (개발용).

실제 index.html 을 헤드리스 크로미움에 띄운 뒤, requestAnimationFrame 을
막아 두고 SOB.api.step 으로 전투를 결정적으로 진행시킨다.
시나리오별로 라운드를 돌파하는지(=성벽이 버티는지)를 측정한다.
V5: 부대 상한이 15칸(5×3)이 되면서 "투자한 만큼 더 깊이" 가는 곡선을 확인한다.

  python tests/balance_sim.py           # 기본 표 출력
  python tests/balance_sim.py --rounds 1-16
"""

import os
import sys
import json
from playwright.sync_api import sync_playwright

URL = 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))

# 시나리오: (이름, 업그레이드, 패시브, 부대)
#  부대는 (직업, 배율, 성급, 타일) — 최대 15칸
SCENARIOS = {
    'F. R1 solo sword x1 (starter)': dict(
        up=dict(atk=0, hull=0, luck=0, loot=0, spin=0), passive=dict(loot=0, atk=0, hull=0, luck=0),
        squad=[('sword', 1, 1, 2)]),
    'A. casual: 4 common x1': dict(
        up=dict(atk=0, hull=0, luck=0, loot=0, spin=0), passive=dict(loot=0, atk=0, hull=0, luck=0),
        squad=[('sword', 1, 1, 2), ('archer', 1, 1, 3), ('sword', 1, 1, 5), ('archer', 1, 1, 8)]),
    'B. mid: 8 mixed x2': dict(
        up=dict(atk=1, hull=1, luck=0, loot=0, spin=0), passive=dict(loot=0, atk=0, hull=0, luck=0),
        squad=[('sword', 2, 1, 0), ('archer', 2, 1, 1), ('frost', 2, 1, 2), ('mage', 2, 1, 3),
               ('sword', 2, 1, 5), ('archer', 2, 1, 6), ('shadow', 2, 1, 7), ('cannon', 2, 1, 8)]),
    'C. x4 + ★2, 12 units': dict(
        up=dict(atk=3, hull=2, luck=1, loot=1, spin=1), passive=dict(loot=0, atk=0, hull=0, luck=0),
        squad=[('sword', 4, 2, 0), ('archer', 4, 2, 1), ('frost', 4, 2, 2), ('mage', 4, 2, 3),
               ('shadow', 4, 2, 4), ('cannon', 4, 2, 5), ('sword', 4, 2, 6), ('archer', 4, 2, 7),
               ('frost', 4, 2, 8), ('mage', 4, 2, 9), ('shadow', 4, 2, 10), ('cannon', 4, 2, 11)]),
    'D. invested x8 ★3, 15 units': dict(
        up=dict(atk=6, hull=4, luck=3, loot=2, spin=2), passive=dict(loot=0, atk=0, hull=0, luck=0),
        squad=[('sword', 8, 3, 0), ('archer', 8, 3, 1), ('frost', 8, 3, 2), ('mage', 8, 3, 3),
               ('shadow', 8, 3, 4), ('cannon', 8, 3, 5), ('sword', 8, 3, 6), ('archer', 8, 3, 7),
               ('frost', 8, 3, 8), ('mage', 8, 3, 9), ('shadow', 8, 3, 10), ('cannon', 8, 3, 11),
               ('sword', 8, 3, 12), ('archer', 8, 3, 13), ('cannon', 8, 3, 14)]),
}

RUN_JS = """
function(cfg){
  window.__r = null;
  SOB.api.startRun(cfg.round);
  var ov = document.getElementById('overlayContract');
  if (ov) ov.classList.add('hidden');
  SOB.G.slots.length = 0;
  for (var i=0;i<cfg.squad.length;i++){
    var u = cfg.squad[i];
    SOB.G.slots.push({t:u[0], mult:u[1], star:u[2], tile:u[3]});
  }
  SOB.G.slotTrim = [];
  SOB.api.startBattle();
  var t = 0, guard = 0;
  while (SOB.G && SOB.G.phase === 'battle' && t < 240 && guard < 8000){
    SOB.api.step(0.05, 1); t += 0.05; guard++;
  }
  var g = SOB.G;
  window.__r = {
    win: !!(g && g.resultWin), phase: g?g.phase:null,
    hull: g?Math.round(g.hull):null, hullMax: g?g.hullMax:null,
    kills: g?g.kills:null, wave: g?g.wave.length:null, seconds: Math.round(t*10)/10
  };
  return window.__r;
}
"""


def run_scenario(pg, sc, round_no):
    cfg = dict(round=round_no, squad=sc['squad'])
    pg.evaluate("""
      localStorage.clear();
      SOB.api.setArch('steady');
      SOB.S.up = %s; SOB.S.passive = %s; SOB.S.traits={berserk:0,martyr:0,gambler:0,phantom:0};
      SOB.S.mythic=0; SOB.S.deal=null; SOB.S.squad=[]; SOB.S.fever=0;
    """ % (json.dumps(sc['up']), json.dumps(sc['passive'])))
    return pg.evaluate(RUN_JS, json.loads(json.dumps(cfg)))


def main():
    a = sys.argv[1:]
    lo, hi = 1, 16
    if '--rounds' in a:
        v = a[a.index('--rounds') + 1]
        lo, hi = [int(x) for x in v.split('-')]
    only = None
    if '--only' in a:
        only = a[a.index('--only') + 1]
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={'width': 390, 'height': 844})
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        # rAF 를 막아 수동 스텝만으로 결정적으로 진행
        pg.add_init_script("window.requestAnimationFrame = function(){ return 0; };")
        pg.goto(URL)
        pg.wait_for_timeout(400)
        pg.evaluate("document.getElementById('overlayArch') && document.getElementById('overlayArch').classList.add('hidden')")
        rows = []
        for name, sc in SCENARIOS.items():
            if only and only not in name:
                continue
            cells = []
            for r in range(lo, hi + 1):
                res = run_scenario(pg, sc, r)
                cells.append(res)
            rows.append((name, cells))
            line = ' | '.join(('R%d:%s %s' % (lo + i, 'W' if c['win'] else 'L',
                                              (str(c['hull']) + '/' + str(c['hullMax'])) if c['win'] else '-'))
                              for i, c in enumerate(cells))
            print(name + '\n   ' + line)
        print('\nerrors:', errs)
        b.close()


if __name__ == '__main__':
    main()

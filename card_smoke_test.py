"""Exercise real Chrome card animation states without TTS."""

from playwright.sync_api import sync_playwright
from intro import ROOT, studio_svg
from cards import install_cards, prepare
from script import parse

if __name__ == "__main__":
    cues = parse(
        "[柱状图:变化||甲:-10|乙:20]甲。[折线图:变化||甲:1|乙:2|丙:3]乙。[列表:第一|第二]丙。[对比:甲|先|乙|后]丁。[公式:45\\div 3=15]戊。[代码:average.py]己。"
    )
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome", headless=True)
        p = b.new_page()
        p.set_content("<!doctype html>" + studio_svg())
        p.add_script_tag(path=str(ROOT / "assets/intro.js"))
        install_cards(p, {c.card: prepare(c.card, ROOT / "examples") for c in cues})
        print(
            p.evaluate("""() => {
     const show=(i,t,starts=[0,2])=>{draw([t,'默认','',t,4-t,0,'',i,t,4-t,starts]); return panels[i]};
     const check=(v,name)=>{if(!v)throw Error(name)};
     const bars=show(0,.15).querySelectorAll('.bar');
     const m=bars[0].transform.baseVal[0].matrix;
     check(m.d>0 && m.d<1 && m.f>0 && bars[0].y.baseVal.value===Number(bars[0].dataset.base),'negative bar');
     check(bars[1].transform.baseVal[0].matrix.d===0,'delayed bar');
     show(0,3);check(bars[1].transform.baseVal[0].matrix.d===1,'complete');
     const points=t=>show(1,t,[0,1,2]).querySelector('polyline').points.length;
     check(points(3)===3 && points(.5)===1 && points(1.5)===2,'line seek');
     for(const i of [2,3]){
     const row=show(i,1).querySelector(i===2?'.item:last-child':'section:last-child');
     check(row.style.opacity==='0','hidden');
     show(i,3);check(row.style.opacity==='1','visible');
     show(i,1.6,[0]);check(row.style.opacity==='1','fallback');
     }
     const result=show(4,3).querySelector('.result');
     check(result && result.style.backgroundSize.startsWith('100%'),'equation');
     const pre=show(5,3).querySelector('pre');
     check(pre.classList.contains('highlight') && pre.style.backgroundPositionY==='1.32em','code');
     show(5,1,[0]);check(!pre.classList.contains('highlight'),'code fallback');
     return '6 browser motion checks passed';
    }""")
        )
        b.close()

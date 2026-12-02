"""一次性：ui.js 改用原 PPT 真实图片；重做 Photoshop（简化 MV 页）；新增 mv_info/deck 页。"""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
p = root / "ui/ui.js"
s = p.read_text(encoding="utf-8")


def rep(a, b):
    global s
    assert s.count(a) == 1, a[:50]
    s = s.replace(a, b)


rep("/* ───────── Claude ───────── */", r'''const IMG = f => `../assets/ppt/${f}`;
const imgBox = (im, W=1920, H=1080, fit="cover") => `<div class="abs" style="left:${im.box[0]*W}px;top:${im.box[1]*H}px;width:${im.box[2]*W}px;height:${im.box[3]*H}px;background:url('${IMG(im.file)}') center/${fit} no-repeat"></div>`;
/* 原稿 p04 的 MV 页（1920×1080 坐标，简化）。o: img/thumb/text/info 是否显示 */
function mvSlide(o = {}){
  const t = (x,y,css,txt) => `<div class="abs" style="left:${x}px;top:${y}px;${css}">${txt}</div>`;
  const W = "color:#fff;";
  const info = [["类型","音乐 MV"],["时长","0:55"],["镜头数量","3"],["工具","即梦 · Muse · GPT · 剪映"]];
  return `<div class="abs" style="left:0;top:0;width:1920px;height:1080px;background:${C.blue}">
    ${t(96,96,W+"font:900 64px/1 Arial;letter-spacing:.08em;writing-mode:vertical-rl","MUSIC — VIDEO")}
    ${t(1740,60,W+"font:900 120px/1 Arial","01")}
    ${o.img === false ? "" : `<div class="abs" style="left:466px;top:47px;width:1231px;height:626px;background:url('${IMG("p04_144d4d84.jpg")}') center/cover"></div>`}
    ${o.thumb === false ? "" : `<div class="abs" style="left:466px;top:700px;width:338px;height:170px;background:url('${IMG("p04_dbe83807.jpg")}') center/cover"></div>`}
    ${o.text === false ? "" : t(840,696,W+"font:900 64px/1 'Microsoft YaHei'","音乐 MV")+t(840,780,W+"font:500 26px/1.5 'Microsoft YaHei';width:850px;opacity:.9","以「纸船与港口」为意象的音乐「寂寞烟火」视觉短片。")}
    ${o.info === false ? "" : info.map((r,i)=>t(466+i*300,925,W+"font:500 24px 'Microsoft YaHei'",`<div style="opacity:.7;font-size:20px">${r[0]}</div>${esc(r[1])}`)).join("")}
    ${t(96,1010,W+"font:600 22px Arial;letter-spacing:.14em","04 · MUSIC VIDEO · AI CREATIVE — 黎富城")}
  </div>`;
}

/* ───────── Claude ─────────''')

a = s.index("/* ───────── Photoshop ───────── */")
b = s.index("/* ───────── 即梦 ───────── */")
ps = r'''/* ───────── Photoshop ───────── */
const PSS = 0.375, PSW = 720, PSH = 405, PSX = 140, PSY = 230;   // 文档 = 原 PPT 页缩到 37.5%
function photoshop(s, t){
  const lt = t - s.start, k = clamp(lt / (s.end - s.start));
  const menus = ["文件","编辑","图像","图层","文字","选择","滤镜","视图"].map(m=>`<span style="margin-right:22px">${m}</span>`).join("");
  const fx = PSX + 466*PSS, fy = PSY + 47*PSS, fw = 1231*PSS, fh = 626*PSS;   // 主图最终位置
  const placed = !["panel_idle","active","drag_layer"].includes(s.state);
  let drag = "", guides = "", flash = "";
  if (s.state === "drag_layer"){
    const sx = 952, sy = 298, e = eio(k);
    const x = sx + (fx - sx) * e, y = sy + (fy - sy) * e, w = 56 + (fw - 56) * e, h = 38 + (fh - 38) * e;
    drag = `<div class="abs" style="left:${x}px;top:${y}px;width:${w}px;height:${h}px;background:url('${IMG("p04_144d4d84.jpg")}') center/cover;box-shadow:0 10px 30px rgba(0,0,0,.4)"></div>`;
    if (k > .55) guides = `<div class="abs" style="left:${fx}px;top:${PSY-20}px;width:1px;height:${PSH+40}px;background:#00E0FF;opacity:${(k-.55)*2.2}"></div>`;
  }
  if (s.state === "snapped"){ const a = 1 - k;
    guides = `<div class="abs" style="left:${fx}px;top:${PSY-20}px;width:1px;height:${PSH+40}px;background:#00E0FF;opacity:${a}"></div><div class="abs" style="left:${PSX-20}px;top:${fy}px;width:${PSW+40}px;height:1px;background:#00E0FF;opacity:${a}"></div><div class="abs" style="left:${fx-4}px;top:${fy-4}px;width:${fw+8}px;height:${fh+8}px;border:2px solid #00E0FF;opacity:${a}"></div>`; }
  if (s.state === "export") flash = `<div class="abs" style="left:${PSX}px;top:${PSY}px;width:${PSW}px;height:${PSH}px;background:#fff;opacity:${Math.max(0,1-k*3)*.85}"></div>`;
  const imgDone = placed;
  const doc = `<div class="abs" style="left:${PSX}px;top:${PSY}px;width:${PSW}px;height:${PSH}px;box-shadow:0 8px 40px rgba(0,0,0,.5);overflow:hidden"><div class="abs" style="left:0;top:0;width:1920px;height:1080px;transform:scale(${PSS});transform-origin:0 0">${mvSlide({img:imgDone,thumb:placed,info:placed,text:placed})}</div></div>`;
  const exportDown = s.state === "export" && k < .5;
  const exportBtn = `<div class="abs" style="right:28px;top:48px;width:96px;height:34px;background:${C.blue};color:#fff;border-radius:6px;font:600 16px 'Microsoft YaHei';text-align:center;line-height:34px;transform:scale(${exportDown?.92:1});box-shadow:${s.state==="export"?"0 0 0 4px rgba(26,60,255,.4)":"none"}">导出</div>`;
  const layers = [["音乐 MV 文字",placed],["缩略图",placed],["主图 · 纸船",placed],["01",true],["MUSIC — VIDEO",true],["背景",true]];
  const rows = layers.map((l,i)=>`<div class="abs" style="left:14px;top:${52+i*50}px;right:14px;height:42px;background:${i===2?"#4A4A4A":"#383838"};opacity:${l[1]?1:.25}"><div class="abs" style="left:8px;top:7px;width:44px;height:28px;background:${i>=3?C.blue:"#777"}"></div><div class="abs" style="left:64px;top:10px;font-size:14px;color:#ddd">${l[0]}</div></div>`).join("");
  return `<div class="win" style="background:#1E1E1E;color:#C8C8C8">
    <div class="abs" style="left:0;top:0;right:0;height:36px;background:#2A2A2A;padding:9px 20px;font-size:15px">${menus}</div>
    <div class="abs" style="left:0;top:36px;right:0;height:50px;background:#323232;border-bottom:1px solid #111"></div>
    ${exportBtn}
    <div class="abs" style="left:0;top:86px;width:64px;bottom:0;background:#2A2A2A">${Array.from({length:9},(_,i)=>`<div class="abs" style="left:18px;top:${20+i*52}px;width:28px;height:28px;border-radius:5px;background:${i===0?"#4A4A4A":"#3A3A3A"}"></div>`).join("")}</div>
    <div class="abs" style="left:64px;top:86px;width:870px;bottom:0;background:#282828"></div>
    <div class="abs" style="left:934px;top:86px;right:0;bottom:0;background:#2E2E2E;border-left:1px solid #111"><div class="abs" style="left:18px;top:16px;font:600 15px 'Microsoft YaHei';color:#fff">图层</div>${rows}</div>
    ${doc}${drag}${guides}${flash}
    ${dimOf(s)}</div>`;
}

'''
s = s[:a] + ps + s[b:]

rep('''const ph = (w,h,x,y,label) => `<div class="ph" style="left:${x}px;top:${y}px;width:${w}px;height:${h}px;background:#25252B;border-color:#555;color:#8A8A8A;overflow:hidden">${label}''',
    '''const ph = (w,h,x,y,label) => `<div class="abs" style="left:${x}px;top:${y}px;width:${w}px;height:${h}px;background:#25252B url('${IMG("p26_6d7719f7.png")}') center/cover;overflow:hidden">${label}''')
rep('e > .5 ? "待生成" : ""', '""')

a = s.index('    case "concept_section"')
b = s.index('    case "end"')
new = r'''    case "mv_info": h = `<div class="abs" style="left:0;top:0;width:1920px;height:1080px">${mvSlide()}</div>`; break;
    case "concept_section": h = `<div class="abs" style="left:96px;top:96px;font:700 24px Arial;letter-spacing:.12em;color:${C.blue}">CONCEPT · 概念样例 · ${esc(p.code)}</div>
      <div class="abs" style="left:96px;top:300px;font:900 220px/0.9 Arial;letter-spacing:-4px">${p.en.map(esc).join("<br>")}</div>
      <div class="abs" style="left:96px;bottom:150px;font:900 90px/1 'Microsoft YaHei'">${esc(p.title)}</div>
      <div class="abs" style="left:96px;bottom:80px;font:500 34px 'Microsoft YaHei';color:#8A8A8A">${esc(p.line)}</div>`; break;
    case "concept_sample": {
      const n = p.images.length;
      const steps = p.steps.map((st_,i)=>{ const x = n === 3 ? p.images[i].box[0]*1920 : 96 + i*600;
        return `<div class="abs" style="left:${x}px;top:${n===3?200:170}px;width:520px;border-top:2px solid ${C.black};padding-top:10px"><span style="font:900 30px Arial;color:${C.blue}">${st_[0]}</span> <span style="font:700 22px Arial;letter-spacing:.1em">${esc(st_[1])}</span><div style="font:500 22px 'Microsoft YaHei';color:#8A8A8A">${esc(st_[2])}</div></div>`; }).join("");
      h = `<div class="abs" style="left:96px;top:70px;font:900 44px 'Microsoft YaHei'">${esc(p.title)}</div>${steps}${p.images.map(im=>imgBox(im,1920,1080,"contain")).join("")}
        <div class="badge" style="left:96px;bottom:60px;font-size:20px">CONCEPT · 概念样例</div>`;
      break; }
    case "deck_concept":
      h = `<div class="abs" style="left:96px;top:96px;font:700 24px Arial;letter-spacing:.12em;color:${C.blue}">${esc(p.code)} · CONCEPT</div>
        <div class="abs" style="left:96px;top:300px;width:600px;font:900 84px/1.1 'Microsoft YaHei'">${esc(p.title)}</div>
        <div class="abs" style="left:96px;top:520px;width:600px;font:500 28px/1.6 'Microsoft YaHei';color:#8A8A8A">${esc(p.line)}</div>${p.images.map(im=>imgBox(im,1920,1080,"contain")).join("")}`; break;
    case "deck_system":
      h = p.images.map(im=>imgBox(im,1920,1080,"cover")).join("") + `<div class="abs" style="left:96px;top:96px;font:900 56px Arial">DESIGN SYSTEM</div>` + p.swatches.map((c,i)=>`<div class="abs" style="left:96px;top:${230+i*110}px;width:96px;height:96px;background:${c};outline:1px solid #8A8A8A"></div><div class="abs" style="left:216px;top:${262+i*110}px;font:600 26px Arial">${c}</div>`).join(""); break;
'''
s = s[:a] + new + s[b:]
rep('q.page === "p35"', 'q.page === "p29"')
p.write_text(s, encoding="utf-8")

r = root / "ui/render.js"
t = r.read_text(encoding="utf-8")
old = "    if (!m.state) return false;\n"
assert t.count(old) == 1
t = t.replace(old, old + """    await page.evaluate(() => Promise.all([...document.querySelectorAll('[style*="url("]')].map(e => new Promise(res => { const u = (e.getAttribute('style').match(/url\\('([^']+)'\\)/) || [])[1]; if (!u) return res(); const i = new Image(); i.onload = i.onerror = res; i.src = u; }))));\n""")
old2 = '(p.floor || "");'
assert t.count(old2) == 1
t = t.replace(old2, '(p.floor || "") + (p.code || "");')
r.write_text(t, encoding="utf-8")
print("ok")

/* 软件界面简化重绘。window.renderAt(app, t) 是 t 的纯函数；window.TL 由 render.js 注入 timeline.json。
 * 不使用任何官方图标/品牌标志；文字内容全部来自 timeline.dialogue / pages。 */
const TL = window.TL;
const C = {white:"#FFFFFF", black:"#0A0A0A", blue:"#1A3CFF", light:"#EDEDED", mid:"#8A8A8A", orange:"#D97757"};
const BEAT = TL.meta.beat;
const SIZE = {wps:[1920,1080]}, DEF = [1280,800];
const D = Object.fromEntries(TL.dialogue.map(d => [d.id, d]));
const clamp = (x,a=0,b=1) => Math.min(b, Math.max(a, x));
const eo = x => 1 - Math.pow(1 - clamp(x), 3);
const eio = x => { x = clamp(x); return x*x*(3-2*x); };
const esc = s => String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/\n/g,"<br>");
const caretOn = t => Math.floor(t / (BEAT/2)) % 2 === 0;

function typed(id, t){
  const d = D[id], n = d.char_times.filter(x => x <= t + 1e-9).length;
  return [...d.text].slice(0, n).join("");
}
function streamed(id, t){
  const d = D[id], ch = [...d.text];
  return ch.slice(0, Math.floor(clamp((t - d.t) / (d.t_end - d.t)) * ch.length + 1e-9)).join("");
}
const popS = (id, t, dur=0.22) => { const x = clamp((t - D[id].t) / dur); return x <= 0 ? 0 : 0.85 + 0.15*eo(x) + 0.08*Math.sin(Math.PI*x); };
const st = (app, t) => TL.ui.find(r => r.app === app && r.start - 1e-9 <= t && t < r.end - 1e-9) || null;

/* 小方头像：纯橙色方块+两个白色方形眼，非官方图标 */
const avatar = (x,y,s=34) => `<div class="abs" style="left:${x}px;top:${y}px;width:${s}px;height:${s}px;background:${C.orange};border-radius:${s*.22}px"><div class="abs" style="left:${s*.2}px;top:${s*.3}px;width:${s*.6}px;height:${s*.4}px;background:${C.black};border-radius:${s*.08}px"></div><div class="abs" style="left:${s*.3}px;top:${s*.42}px;width:${s*.12}px;height:${s*.16}px;background:#fff"></div><div class="abs" style="left:${s*.58}px;top:${s*.42}px;width:${s*.12}px;height:${s*.16}px;background:#fff"></div></div>`;
const lines = (x,y,w,n,col,gap=16,h=8) => Array.from({length:n},(_,i)=>`<div class="abs" style="left:${x}px;top:${y+i*gap}px;width:${w*(i===n-1?.6:1)}px;height:${h}px;border-radius:4px;background:${col}"></div>`).join("");
const dimOf = s => /dim/.test(s.state) ? `<div class="dim"></div>` : "";

const IMG = f => `../assets/ppt/${f}`;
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

/* ───────── Claude ───────── */
function chatBubbleUser(txt, x, y, w){ return `<div class="abs" style="left:${x}px;top:${y}px;max-width:${w}px;right:${1280-x-w}px;text-align:right"><span style="display:inline-block;background:#E9E6DC;border-radius:18px;padding:12px 18px;font-size:19px;line-height:1.5;text-align:left">${esc(txt)}</span></div>`; }
function claude(s, t){
  const lt = t - s.start;
  if (s.state === "boot"){
    const a = eio(lt / (s.end - s.start));
    return `<div class="win" style="background:#000"><div class="win" style="background:#F5F4EE;opacity:${a}"></div></div>`;
  }
  const side = `<div class="abs" style="left:0;top:0;width:250px;bottom:0;background:#EEECE4;border-right:1px solid #DDD9CC">
    <div class="abs" style="left:24px;top:26px;font:600 22px Georgia,serif;color:#3D3929">Claude</div>
    <div class="abs" style="left:20px;top:78px;width:210px;height:40px;border-radius:10px;background:#E2DFD2"></div>
    <div class="abs" style="left:34px;top:90px;font-size:15px;color:#3D3929">＋ 新对话</div>
    ${lines(24,150,200,8,"#DAD6C7",34,10)}</div>`;
  let chat = "", input = "", extra = "";
  const inW = 760, inX = 250 + (1030 - inW)/2;
  const box = (txt, caret) => `<div class="abs" style="left:${inX}px;top:660px;width:${inW}px;height:92px;border-radius:22px;background:#fff;border:1px solid #D8D4C6;box-shadow:0 4px 24px rgba(0,0,0,.06)">
      <div class="abs" style="left:24px;top:22px;right:80px;font-size:20px;line-height:1.5;color:#0A0A0A">${txt ? esc(txt) : `<span style="color:#9A9684">有什么想聊的？</span>`}${caret && caretOn(t) ? '<span class="caret"></span>' : ""}</div>
      <div class="abs ring" style="right:18px;bottom:16px;width:42px;height:42px;background:${txt ? C.orange : "#E5E2D6"}"></div></div>`;
  const dots = x => `<div class="abs" style="left:${x}px;top:0">${[0,1,2].map(i=>`<span style="display:inline-block;width:10px;height:10px;margin-right:8px;border-radius:50%;background:${C.orange};opacity:${.35 + .65*Math.max(0,Math.sin(t*9 - i*.9))}"></span>`).join("")}</div>`;
  const userMsg = id => chatBubbleUser(D[id].text, 330, 150, 680);
  switch (s.state){
    case "idle": input = box("", caretOn(t)); chat = `<div class="abs" style="left:250px;right:0;top:250px;text-align:center;font:500 38px Georgia,serif;color:#3D3929">今天想做点什么？</div>`; break;
    case "typing": input = box(typed(s.args.dialogue, t), true); chat = `<div class="abs" style="left:250px;right:0;top:250px;text-align:center;font:500 38px Georgia,serif;color:#3D3929">今天想做点什么？</div>`; break;
    case "sent": case "panel": case "panel_dim": case "task_card": case "notify": {
      const id = "D1"; input = box("", false); chat = userMsg(id);
      const think = lt > 0.2 && s.state === "sent";
      chat += `<div class="abs" style="left:330px;top:250px">${avatar(0,0)}${think ? `<div class="abs" style="left:52px;top:10px;width:60px;height:20px">${dots(0)}</div>` : ""}</div>`;
      if (s.state === "task_card"){
        const k = popS("D2", t);
        extra = `<div class="abs" style="left:700px;top:300px;width:420px;transform:scale(${k});transform-origin:50% 100%;opacity:${k>0?1:0};background:#fff;border:2px solid ${C.orange};border-radius:16px;padding:20px 24px;box-shadow:0 10px 36px rgba(0,0,0,.14)">
          <div style="font:700 13px Arial;letter-spacing:.1em;color:${C.orange}">TASK 01</div><div style="font-size:24px;line-height:1.4;margin-top:8px">${esc(D.D2.text)}</div></div>`;
      }
      if (s.state === "notify"){
        const k = popS("D6", t), dy = (1 - eo((t - D.D6.t)/0.25)) * -90;
        extra = `<div class="abs" style="right:30px;top:${24 + dy}px;width:420px;background:#0A0A0A;color:#fff;border-radius:14px;padding:18px 22px;font-size:20px;opacity:${k>0?1:0};box-shadow:0 12px 40px rgba(0,0,0,.3)"><span style="display:inline-block;width:12px;height:12px;background:${C.orange};margin-right:12px"></span>${esc(D.D6.text)}</div>`;
      }
      break; }
    case "desk_idle": input = box("", caretOn(t)); chat = `<div class="abs" style="left:250px;right:0;top:250px;text-align:center;font:500 38px Georgia,serif;color:#3D3929">继续下一个任务？</div>`; break;
    case "reply": input = box("", false); chat = chatBubbleUser(D.D9.text, 330, 150, 680) +
      `<div class="abs" style="left:330px;top:250px">${avatar(0,0)}<div class="abs" style="left:52px;top:0;width:620px;font-size:22px;line-height:1.6;color:#0A0A0A;background:rgba(217,119,87,.12);border-left:4px solid ${C.orange};padding:10px 16px">${esc(streamed("D10", t))}${caretOn(t)?'<span class="caret"></span>':""}</div></div>`; break;
  }
  if (s.state === "typing" && s.args.dialogue === "D9") chat = `<div class="abs" style="left:250px;right:0;top:250px;text-align:center;font:500 38px Georgia,serif;color:#3D3929">继续下一个任务？</div>`;
  return `<div class="win" style="background:#F5F4EE">${side}${chat}${input}${extra}${dimOf(s)}</div>`;
}

/* ───────── ChatGPT ───────── */
function chatgpt(s, t){
  const lt = t - s.start;
  const side = `<div class="abs" style="left:0;top:0;width:240px;bottom:0;background:#F9F9F9;border-right:1px solid #E5E5E5">${lines(24,100,190,9,"#E5E5E5",36,10)}<div class="abs" style="left:24px;top:30px;font:700 18px Arial">对话</div></div>`;
  const inW = 720, inX = 240 + (1040 - inW)/2;
  const pill = (txt, caret, active) => `<div class="abs" style="left:${inX}px;top:670px;width:${inW}px;height:68px;border-radius:34px;background:#fff;border:${active?`2px solid ${C.blue}`:"1px solid #D9D9D9"};box-shadow:${active?`0 0 0 6px rgba(26,60,255,.12)`:"0 2px 10px rgba(0,0,0,.05)"}">
    <div class="abs" style="left:30px;top:20px;right:90px;font-size:20px;white-space:nowrap;overflow:hidden">${txt ? esc(txt) : `<span style="color:#9B9B9B">给 ChatGPT 发送消息</span>`}${caret && caretOn(t) ? '<span class="caret"></span>' : ""}</div>
    <div class="abs ring" style="right:14px;top:14px;width:40px;height:40px;background:${txt ? C.black : "#D9D9D9"}"></div></div>`;
  const head = `<div class="abs" style="left:240px;right:0;top:0;height:56px;border-bottom:1px solid #EEE;padding:16px 28px;font:600 18px Arial">ChatGPT</div>`;
  let body = "";
  const ask = `<div class="abs" style="right:70px;top:110px;max-width:520px;background:#F0F0F0;border-radius:20px;padding:14px 20px;font-size:20px;line-height:1.5">${esc(D.D3.text)}</div>`;
  switch (s.state){
    case "panel_idle": body = `<div class="abs" style="left:240px;right:0;top:290px;text-align:center;font:600 34px Arial,'Microsoft YaHei'">有什么可以帮你的？</div>` + pill("", false, false); break;
    case "active_input": body = `<div class="abs" style="left:240px;right:0;top:290px;text-align:center;font:600 34px Arial,'Microsoft YaHei'">有什么可以帮你的？</div>` + pill("", caretOn(t), true); break;
    case "typing": body = `<div class="abs" style="left:240px;right:0;top:290px;text-align:center;font:600 34px Arial,'Microsoft YaHei'">有什么可以帮你的？</div>` + pill(typed("D3", t), true, true); break;
    case "sending": { const k = eio(lt/(s.end-s.start)); body = pill(D.D3.text, false, true).replace(`top:670px`, `top:${670 - 560*k}px`) .replace(/opacity:1/, "") + `<div class="abs" style="left:240px;right:0;top:290px;text-align:center;font:600 34px Arial;opacity:${1-k}">有什么可以帮你的？</div>`; break; }
    case "reply": case "reply_torn": case "panel_dim": {
      let reply = D.D4.text;
      if (s.state === "reply") reply = streamed("D4", t);
      const torn = s.state === "reply_torn", k = torn ? eio(lt/(s.end-s.start)) : 0;
      const zig = "polygon(0 0,100% 0,100% 94%,96% 100%,92% 94%,88% 100%,84% 94%,80% 100%,76% 94%,72% 100%,68% 94%,64% 100%,60% 94%,56% 100%,52% 94%,48% 100%,44% 94%,40% 100%,36% 94%,32% 100%,28% 94%,24% 100%,20% 94%,16% 100%,12% 94%,8% 100%,4% 94%,0 100%)";
      body = ask + `<div class="abs" style="left:290px;top:${220 - k*60}px;width:${torn?620:700}px;transform:translateX(${k*420}px) rotate(${k*4}deg);transform-origin:0 0;opacity:${1 - Math.max(0,k-.75)*3}">
        <div style="background:#F7F7F8;border:1px solid #E5E5E5;border-radius:16px;padding:22px 26px;font-size:24px;line-height:1.7;${torn?`clip-path:${zig};padding-bottom:44px`:""}">${esc(reply)}${s.state==="reply"&&caretOn(t)?'<span class="caret"></span>':""}</div></div>` + pill("", false, false);
      break; }
  }
  return `<div class="win" style="background:#fff">${side}${head}${body}${dimOf(s)}</div>`;
}

/* ───────── Photoshop ───────── */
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

/* ───────── 即梦 ───────── */
function jimeng(s, t){
  const lt = t - s.start, k = clamp(lt / (s.end - s.start));
  const thumb = (x,y,w,h) => `<div class="abs" style="left:${x}px;top:${y}px;width:${w}px;height:${h}px;background:#fff;overflow:hidden"><div class="abs" style="left:${w*.06}px;top:${h*.1}px;width:${w*.3}px;height:${h*.8}px;background:${C.blue}"></div><div class="abs" style="left:${w*.42}px;top:${h*.18}px;font:900 ${h*.2}px/0.95 Arial;color:#0A0A0A">AI<br>CRE</div></div>`;
  let slot = `<div class="abs" style="left:300px;top:660px;width:84px;height:84px;border:2px dashed #555;border-radius:12px;color:#777;font-size:34px;text-align:center;line-height:78px">＋</div>`;
  let prompt = `<span style="color:#777">描述你想生成的画面</span>`, canvas = "", btn = "#333";
  if (!["panel_idle","ref_drop"].includes(s.state) || s.state === "ref_drop"){
    const pop = s.state === "ref_drop" ? (0.8 + 0.2*eo(k*2) + .12*Math.sin(Math.PI*clamp(k*2))) : 1;
    slot = `<div class="abs" style="left:300px;top:660px;width:84px;height:84px;border-radius:12px;overflow:hidden;transform:scale(${pop})">${thumb(0,0,84,84)}</div>`;
  }
  if (s.state === "typing"){ prompt = esc(typed("D5", t)) + (caretOn(t) ? '<span class="caret"></span>' : ""); btn = C.blue; }
  if (["generating","unfold","fold","panel_dim"].includes(s.state)){ prompt = esc(D.D5.text); btn = C.blue; }
  const ph = (w,h,x,y,label) => `<div class="abs" style="left:${x}px;top:${y}px;width:${w}px;height:${h}px;background:#25252B url('${IMG("p26_6d7719f7.png")}') center/cover;overflow:hidden">${label}<div class="badge" style="left:14px;top:14px;font-size:12px">CONCEPT</div></div>`;
  if (s.state === "generating"){
    const p = Math.round(k*100), a = k*360;
    canvas = `<div class="abs ring" style="left:540px;top:250px;width:160px;height:160px;background:conic-gradient(${C.blue} ${a}deg,#2B2B33 0)"></div><div class="abs ring" style="left:560px;top:270px;width:120px;height:120px;background:#0F0F12"></div><div class="abs" style="left:540px;width:160px;top:318px;text-align:center;font:700 30px Arial;color:#fff">${p}%</div>`;
  } else if (s.state === "unfold" || s.state === "panel_dim"){
    const e = s.state === "unfold" ? eo(k) : 1;
    canvas = ph(720*e, 405*e, 640 - 360*e + 0, 260 - 202*e + 40, "");
  } else if (s.state === "fold"){
    const e = 1 - eio(k);
    canvas = ph(720*e + 140*(1-e), 405*e + 80*(1-e), 640 - 360*e - 70*(1-e) + 360*(1-e)*0, 300 - 160*e + 20*(1-e), "") ;
  }
  return `<div class="win" style="background:#0F0F12;color:#E8E8E8">
    <div class="abs" style="left:0;top:0;width:76px;bottom:0;background:#16161B">${Array.from({length:6},(_,i)=>`<div class="abs" style="left:22px;top:${30+i*64}px;width:32px;height:32px;border-radius:8px;background:${i===1?C.blue:"#2B2B33"}"></div>`).join("")}</div>
    <div class="abs" style="left:76px;top:0;right:0;height:56px;border-bottom:1px solid #222;padding:17px 28px;font:600 18px 'Microsoft YaHei'">图片生成</div>
    ${canvas}
    <div class="abs" style="left:280px;top:640px;width:760px;height:124px;border-radius:20px;background:#1A1A20;border:1px solid #2F2F38"></div>
    ${slot}
    <div class="abs" style="left:404px;top:668px;width:560px;font-size:21px;white-space:nowrap;overflow:hidden">${prompt}</div>
    <div class="abs" style="left:930px;top:702px;width:96px;height:36px;border-radius:18px;background:${btn};text-align:center;line-height:36px;font-size:16px;font-weight:600">生成</div>
    ${dimOf(s)}</div>`;
}

/* ───────── 剪映 ───────── */
const CLIPS = [["音乐 MV","mv"],["3D 动画","c4d"],["纪录片","docu"],["TVC","tvc"],["带货","ecom"]];
function jianying(s, t){
  const lt = t - s.start, k = clamp(lt / (s.end - s.start));
  const TX = 90, TW = 1100, TY = 520;   // 时间线
  let shown = 0;
  if (s.state === "timeline_drop") shown = Math.min(5, Math.floor(lt / (BEAT/2)) + 1) - (lt < 0 ? 1 : 0);
  else if (["scrub","scrub_end","export_progress","done"].includes(s.state)) shown = 5;
  const cw = TW / 5 - 8;
  const clips = Array.from({length:shown},(_,i)=>{
    const pop = (s.state === "timeline_drop" && i === shown-1) ? (0.7 + 0.3*eo((lt - i*BEAT/2)/0.2)) : 1;
    return `<div class="abs" style="left:${TX + i*(cw+8)}px;top:${TY+44}px;width:${cw}px;height:92px;background:${C.blue};color:#fff;border-radius:6px;padding:10px 14px;font:600 17px 'Microsoft YaHei';transform:scale(${pop});transform-origin:50% 100%;overflow:hidden">${CLIPS[i][0]}<div class="abs" style="left:0;bottom:0;right:0;height:36px;background:repeating-linear-gradient(90deg,rgba(255,255,255,.28) 0 2px,transparent 2px 22px)"></div></div>`;
  }).join("");
  let ph = 0;
  if (s.state === "scrub") ph = eio(k) * 0.82;
  else if (s.state === "scrub_end") ph = 0.82 + 0.18 * eo(k);
  else if (["export_progress","done"].includes(s.state)) ph = 1;
  const cur = Math.min(4, Math.floor(ph * 5 - 1e-9));
  const prev = shown ? `<div class="abs" style="left:0;top:0;right:0;bottom:0;background:${C.blue};display:flex;align-items:center;justify-content:center;color:#fff;font:700 34px 'Microsoft YaHei'">${CLIPS[Math.max(0,cur)][0]}</div>` : "";
  const ruler = Array.from({length:23},(_,i)=>`<div class="abs" style="left:${TX + i*TW/22}px;top:${TY+14}px;width:1px;height:${i%2?8:14}px;background:#666"></div>`).join("");
  const phx = TX + ph * TW;
  let dlg = "";
  if (s.state === "export_progress" || s.state === "done"){
    const p = s.state === "done" ? 1 : eio(k);
    dlg = `<div class="abs" style="left:420px;top:250px;width:440px;height:220px;background:#26262B;border-radius:14px;box-shadow:0 20px 60px rgba(0,0,0,.6);padding:28px 32px">
      <div style="font:600 22px 'Microsoft YaHei';color:#fff">${p>=1?"导出完成":"正在导出"}</div>
      <div class="abs" style="left:32px;top:104px;right:32px;height:14px;background:#3A3A42;border-radius:7px"><div style="width:${p*100}%;height:100%;background:${C.blue};border-radius:7px"></div></div>
      <div class="abs" style="left:32px;top:140px;font:600 20px Arial;color:#ccc">${Math.round(p*100)}%</div></div>`;
  }
  const hint = shown === 0 ? `<div class="abs" style="left:${TX}px;top:${TY+70}px;width:${TW}px;text-align:center;color:#666;font-size:20px">将素材拖到这里，开始创作</div>` : "";
  return `<div class="win" style="background:#17171A;color:#ddd">
    <div class="abs" style="left:0;top:0;right:0;height:46px;background:#1F1F23"></div>
    <div class="abs" style="right:24px;top:8px;width:96px;height:30px;border-radius:6px;background:${C.blue};color:#fff;text-align:center;line-height:30px;font-size:15px;font-weight:600">导出</div>
    <div class="abs" style="left:24px;top:68px;width:340px;height:400px;background:#1F1F23;border-radius:8px">${Array.from({length:6},(_,i)=>`<div class="abs" style="left:${16+(i%3)*104}px;top:${18+Math.floor(i/3)*100}px;width:96px;height:90px;background:#2D2D33"></div>`).join("")}</div>
    <div class="abs" style="left:390px;top:68px;width:560px;height:315px;background:#000;overflow:hidden;border-radius:6px">${prev}</div>
    <div class="abs" style="left:980px;top:68px;right:24px;height:400px;background:#1F1F23;border-radius:8px">${lines(20,30,240,9,"#2D2D33",36,10)}</div>
    <div class="abs" style="left:0;top:${TY-20}px;right:0;bottom:0;background:#1B1B1F"></div>
    ${ruler}${hint}${clips}
    <div class="abs" style="left:${phx-1}px;top:${TY+6}px;width:2px;height:150px;background:#fff"></div>
    <div class="abs" style="left:${phx-9}px;top:${TY-4}px;width:18px;height:20px;background:#fff;clip-path:polygon(0 0,100% 0,100% 55%,50% 100%,0 55%)"></div>
    ${dlg}${dimOf(s)}</div>`;
}

/* ───────── WPS 放映（也负责 PPT 页面） ───────── */
function badgeFor(t){ const b = TL.badges.find(x => x.pos === "bottom-right" && x.start <= t && t < x.end); return b ? `<div class="badge" style="right:96px;bottom:60px;font-size:20px">${esc(b.text)}</div>` : ""; }
function filmFrame(p){
  const c = TL.clips.find(x => x.project === p.project);
  if (!c) return "";
  const v = c.layout === "9:16", H = 1080, W = 1920;
  const h = v ? Math.round(H*c.frame_pct/100) : Math.round(W*c.frame_pct/100*9/16*0.9), w = v ? Math.round(h*9/16) : Math.round(h*16/9);
  const x = (W - w)/2, y = v ? 70 : 100;
  return `<div class="abs" style="left:${x}px;top:${y}px;width:${w}px;height:${h}px;background:#EDEDED;outline:1px solid #8A8A8A"></div>
    <div class="abs" style="left:${x}px;top:${y+h+24}px;font:500 24px 'Microsoft YaHei';color:#8A8A8A">${esc(p.info)}</div>`;
}
function reveal(id, t, cssBox, font, color){
  const d = D[id], p = eio((t - d.t) / d.reveal || 0), start = d.t, bar = clamp((t - d.t)/(d.reveal||BEAT));
  if (t < d.t) return "";
  return `<div class="abs" style="${cssBox};clip-path:inset(0 ${(1-p)*100}% 0 0);font:${font};color:${color}">${esc(d.text)}</div>` +
    (p < 1 ? `<div class="abs" style="${cssBox};width:${Math.max(0,0)}px"></div>` : "");
}
function page(p, t){
  const W = 1920, H = 1080; let h = "";
  switch (p.kind){
    case "cover": {
      const d1 = D.D7, d2 = D.D7b, a = clamp((t - d1.t) / d1.reveal), e1 = eio(a);
      const blockX = (-.1 + 1.2*eio(clamp((t - d1.t)/d1.reveal)))*W;
      const sweepA = t < d1.t ? 0 : (t > d1.t + d1.reveal*1.6 ? 0 : 1);
      h = `<div class="abs" style="left:96px;top:380px;width:1500px;clip-path:inset(0 ${(1-e1)*100}% 0 0);font:900 96px/1.05 Arial;letter-spacing:-1px">AI CREATIVE<br>PORTFOLIO — 2026</div>
        ${t >= d2.t ? `<div class="abs" style="left:96px;top:660px;width:1100px;clip-path:inset(0 ${(1-eio((t-d2.t)/d2.reveal))*100}% 0 0);font:500 34px/1.5 'Microsoft YaHei'">AI 驱动创意，让想象落地成作品。<br><span style="color:#8A8A8A">黎富城</span></div>` : ""}
        <div class="abs" style="left:${blockX - 520}px;top:0;width:520px;height:${H}px;background:${C.blue};opacity:${sweepA}"></div>
        <div class="abs" style="left:96px;top:120px;width:12px;height:140px;background:${C.blue}"></div>`;
      break; }
    case "toc":
      h = `<div class="abs" style="left:96px;top:96px;font:900 64px Arial">CONTENTS</div>` + p.items.map((n,i)=>`<div class="abs" style="left:${96 + (i%5)*352}px;top:${360 + Math.floor(i/5)*280}px;width:328px;border-top:2px solid #0A0A0A;padding-top:18px;font:900 72px Arial;color:${i<5?C.blue:C.black}">${n}<div style="font:500 22px 'Microsoft YaHei';color:#8A8A8A;margin-top:6px">${i<5?"真实项目":"概念样例"}</div></div>`).join("");
      break;
    case "section": {
      const checker = p.floor === "checker" ? `<div class="abs" style="left:0;top:700px;right:0;bottom:0;background:repeating-conic-gradient(#EDEDED 0 25%,#fff 0 50%) 0 0/120px 120px"></div>` : "";
      const phone = p.phone_mockup ? `<div class="abs" style="left:1500px;top:120px;width:300px;height:640px;border:6px solid #0A0A0A;border-radius:44px"><div class="abs" style="left:30px;top:30px;right:30px;bottom:30px;background:${C.blue}"></div></div>` : "";
      h = checker + phone + `<div class="abs" style="left:96px;bottom:96px;font:900 200px/0.9 Arial;letter-spacing:-4px">${p.title.map(esc).join("<br>")}</div><div class="abs" style="left:96px;top:96px;width:120px;height:14px;background:${C.blue}"></div>`;
      break; }
    case "film": h = filmFrame(p); break;
    case "part": h = `<div class="abs" style="left:0;top:0;right:0;bottom:0;background:${C.blue}"></div><div class="abs" style="left:96px;bottom:200px;font:900 150px/1 Arial;color:#fff">${esc(p.title)}</div><div class="abs" style="left:96px;bottom:110px;font:500 40px 'Microsoft YaHei';color:#fff">${esc(p.sub)}</div>`; break;
    case "mv_info": h = `<div class="abs" style="left:0;top:0;width:1920px;height:1080px">${mvSlide()}</div>`; break;
    case "concept_section": h = `<div class="abs" style="left:96px;top:96px;font:700 24px Arial;letter-spacing:.12em;color:${C.blue}">CONCEPT · 概念样例 · ${esc(p.code)}</div>
      <div class="abs" style="left:96px;top:300px;font:900 220px/0.9 Arial;letter-spacing:-4px">${p.en.map(esc).join("<br>")}</div>
      <div class="abs" style="left:96px;bottom:150px;font:900 90px/1 'Microsoft YaHei'">${esc(p.title)}</div>
      <div class="abs" style="left:96px;bottom:80px;font:500 34px 'Microsoft YaHei';color:#8A8A8A">${esc(p.line)}</div>`; break;
    case "concept_sample": {
      const n = p.images.length;
      const steps = p.steps.map((st_,i)=>{ const x = n === 3 ? p.images[i].box[0]*1920 : 96 + i*600;
        return `<div class="abs" style="left:${x}px;top:${n===3?p.images[i].box[1]*1080-130:170}px;width:${n===3?p.images[i].box[2]*1920-8:520}px;border-top:2px solid ${C.black};padding-top:10px"><span style="font:900 30px Arial;color:${C.blue}">${st_[0]}</span> <span style="font:700 22px Arial;letter-spacing:.1em">${esc(st_[1])}</span><div style="font:500 22px 'Microsoft YaHei';color:#8A8A8A">${esc(st_[2])}</div></div>`; }).join("");
      h = `<div class="abs" style="left:96px;top:70px;font:900 44px 'Microsoft YaHei'">${esc(p.title)}</div>${steps}${p.images.map(im=>imgBox(im,1920,1080,"contain")).join("")}`;
      break; }
    case "deck_concept":
      h = `<div class="abs" style="left:96px;top:96px;font:700 24px Arial;letter-spacing:.12em;color:${C.blue}">${esc(p.code)} · CONCEPT</div>
        <div class="abs" style="left:96px;top:300px;width:600px;font:900 84px/1.1 'Microsoft YaHei'">${esc(p.title)}</div>
        <div class="abs" style="left:96px;top:520px;width:600px;font:500 28px/1.6 'Microsoft YaHei';color:#8A8A8A">${esc(p.line)}</div>${p.images.map(im=>imgBox(im,1920,1080,"contain")).join("")}`; break;
    case "deck_system":
      h = p.images.map(im=>imgBox(im,1920,1080,"cover")).join("") + `<div class="abs" style="left:96px;top:96px;font:900 56px Arial">DESIGN SYSTEM</div>` + p.swatches.map((c,i)=>`<div class="abs" style="left:96px;top:${230+i*110}px;width:96px;height:96px;background:${c};outline:1px solid #8A8A8A"></div><div class="abs" style="left:216px;top:${262+i*110}px;font:600 26px Arial">${c}</div>`).join(""); break;
    case "end": {
      const r = id => { const d = D[id]; return clamp((t - d.t)/BEAT); };
      h = `<div class="abs" style="left:96px;top:300px;font:900 150px/1 'Microsoft YaHei';clip-path:inset(0 ${(1-eio(r("D11")*1.2))*100}% 0 0)">${esc(p.name)}</div>
        <div class="abs" style="left:96px;top:520px;font:600 56px 'Microsoft YaHei';color:${C.blue};opacity:${eo(r("D11")*1.5-.3)}">${esc(p.role)}</div>
        <div class="abs" style="left:96px;top:640px;font:500 44px 'Microsoft YaHei';opacity:${eo(r("D11")*1.5-.6)}">${esc(p.contact)}</div>`;
      break; }
  }
  return `<div class="win" style="background:#fff">${h}${badgeFor(t)}</div>`;
}
function wps(s, t){
  if (s.state === "window_lit"){
    const cover = TL.pages[0];
    const k = eio((t - s.start)/(s.end - s.start));
    return `<div class="win" style="background:transparent"><div class="abs" style="left:320px;top:100px;width:1280px;height:880px;background:#F3F3F3;border-radius:10px;box-shadow:0 20px 80px rgba(0,0,0,.35),0 0 0 ${k*6}px ${C.blue};opacity:${.55+.45*k};transform:scale(${.92+.08*k})">
      <div class="abs" style="left:0;top:0;right:0;height:52px;background:#E5E5E5;border-radius:10px 10px 0 0;padding:14px 22px;font:600 20px 'Microsoft YaHei'">作品集.pptx — 演示</div>
      <div class="abs" style="left:100px;top:110px;width:1080px;height:608px;overflow:hidden;background:#fff;box-shadow:0 4px 20px rgba(0,0,0,.15)"><div class="abs" style="left:0;top:0;width:1920px;height:1080px;transform:scale(.5625);transform-origin:0 0"><div class="abs" style="left:96px;top:380px;font:900 96px/1.05 Arial">AI CREATIVE<br>PORTFOLIO — 2026</div></div></div></div></div>`;
  }
  if (s.state === "slideshow"){ const p = TL.pages.find(q => q.start - 1e-9 <= t && t < q.end - 1e-9); return p ? page(p, t) : `<div class="win" style="background:#fff"></div>`; }
  if (s.state === "end_page") return page(TL.pages.find(q => q.page === "p29"), t);
  return "";
}
function monitor(s, t){ return `<div class="win" style="background:#000"></div>`; }

const APPS = {claude, chatgpt, photoshop, jimeng, jianying, wps, monitor};
window.renderAt = (app, t) => {
  const [w, h] = SIZE[app] || DEF, root = document.getElementById("root");
  root.style.width = w + "px"; root.style.height = h + "px";
  const s = st(app, t);
  root.innerHTML = s ? APPS[app](s, t) : "";
  return {w, h, state: s && s.state};
};

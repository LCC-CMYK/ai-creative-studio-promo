// 用法：
//   node ui/render.js sheet            每个 app 的每个状态抽样出图 → build/frames/ui/_test/
//   node ui/render.js frames <app> [from_frame to_frame]   逐帧输出 → build/frames/ui/<app>/%05d.png
const fs = require("fs"), path = require("path");
const puppeteer = require("puppeteer-core");
const ROOT = path.resolve(__dirname, "..");
const TL = JSON.parse(fs.readFileSync(path.join(ROOT, "build/timeline.json"), "utf8"));
const FPS = TL.meta.fps;
const EXE = ["C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Google/Chrome/Application/chrome.exe"].find(fs.existsSync);

(async () => {
  const browser = await puppeteer.launch({executablePath: EXE, headless: true, protocolTimeout: 30000, args: ["--force-device-scale-factor=1"]});
  const page = await browser.newPage();
  await page.evaluateOnNewDocument(tl => { window.TL = tl; }, TL);
  await page.goto("file:///" + path.join(__dirname, "ui.html").replace(/\\/g, "/"));
  const shot = async (app, t, out) => {
    const m = await page.evaluate((a, tt) => window.renderAt(a, tt), app, t);
    if (!m.state) return false;
    await page.evaluate(() => Promise.all([...document.querySelectorAll('[style*="url("]')].map(e => new Promise(res => { const u = (e.getAttribute('style').match(/url\('([^']+)'\)/) || [])[1]; if (!u) return res(); const i = new Image(); i.onload = i.onerror = res; i.src = u; }))));
    await page.setViewport({width: m.w, height: m.h, deviceScaleFactor: 1});
    await page.screenshot({path: out, omitBackground: true, clip: {x: 0, y: 0, width: m.w, height: m.h}});
    return true;
  };
  const mode = process.argv[2];
  if (mode === "sheet"){
    const dir = path.join(ROOT, "build/frames/ui/_test"); fs.mkdirSync(dir, {recursive: true});
    for (const r of TL.ui){
      if (r.app === "monitor") continue;
      const t = r.start + (r.end - r.start) * 0.7;
      await shot(r.app, Math.min(t, r.end - 1/FPS), path.join(dir, `${r.app}_${String(Math.round(r.start*100)).padStart(5,"0")}_${r.state}.png`));
    }
  } else if (mode === "pages"){
    const dir = path.join(ROOT, "build/frames/ui/_test/pages"); fs.mkdirSync(dir, {recursive: true});
    const seen = new Set();
    for (const p of TL.pages){
      const key = p.kind + (p.mockup || "") + (p.phone_mockup ? "ph" : "") + (p.floor || "") + (p.code || "");
      if (seen.has(key)) continue; seen.add(key);
      await shot("wps", p.start + (p.kind === "cover" ? 0.6 : 0.5), path.join(dir, `${p.page}_${p.kind}.png`));
    }
  } else if (mode === "at"){
    // node ui/render.js at <f1> <f2> ...   给 Blender 用：这些帧上所有在场的界面
    const fs_ = process.argv.slice(3).map(Number);
    for (const app of ["claude", "chatgpt", "photoshop", "jimeng", "jianying", "wps", "monitor"]){
      const dir = path.join(ROOT, "build/frames/ui", app); fs.mkdirSync(dir, {recursive: true});
      for (const f of fs_){ const out = path.join(dir, String(f).padStart(5, "0") + ".png"); if (!fs.existsSync(out)) await shot(app, f / FPS, out); }
    }
  } else if (mode === "for3d"){
    // node ui/render.js for3d [--list]   只出 3D 镜头里在场的界面帧，已有的跳过，可续渲
    const jobs = [];
    for (const sh of TL.shots.filter(x => x.render === "3d"))
      for (let f = sh.f0; f < sh.f1; f++){
        const t = f / FPS;
        for (const r of TL.ui) if (t >= r.start - 1e-9 && t < r.end - 1e-9){
          const out = path.join(ROOT, "build/frames/ui", r.app, String(f).padStart(5, "0") + ".png");
          if (!fs.existsSync(out) || fs.statSync(out).size === 0) jobs.push([r.app, f, out]);
        }
      }
    console.log("待渲染界面帧", jobs.length);
    if (!process.argv.includes("--list")){
      let n = 0;
      for (const [app, f, out] of jobs){
        fs.mkdirSync(path.dirname(out), {recursive: true});
        let ok = false;
        for (let k = 0; k < 4 && !ok; k++){
          try { await shot(app, f / FPS, out); ok = true; }
          catch (e){ console.log("重试", app, f, k + 1, String(e.message).slice(0, 80)); await new Promise(r => setTimeout(r, 500)); }
        }
        if (!ok){ console.log("浏览器卡住，退出等待重启", app, f); await browser.close().catch(() => {}); process.exit(2); }
        if (++n % 200 === 0) console.log(n + "/" + jobs.length, app, f);
      }
      console.log("完成", n);
    }
  } else if (mode === "formix"){
    // node ui/render.js formix   mix 镜头里在场的 wps 界面帧
    const jobs = [];
    for (const sh of TL.shots.filter(x => x.render === "mix"))
      for (let f = sh.f0; f < sh.f1; f++){
        const t = f / FPS;
        for (const r of TL.ui.filter(r => r.app === "wps")) if (t >= r.start - 1e-9 && t < r.end - 1e-9){
          const out = path.join(ROOT, "build/frames/ui/wps", String(f).padStart(5, "0") + ".png");
          if (!fs.existsSync(out) || fs.statSync(out).size === 0) jobs.push(f);
        }
      }
    console.log("待渲染 wps 帧", jobs.length);
    if (!process.argv.includes("--list")){
      const dir = path.join(ROOT, "build/frames/ui/wps"); fs.mkdirSync(dir, {recursive: true});
      let n = 0;
      for (const f of jobs){
        const out = path.join(dir, String(f).padStart(5, "0") + ".png");
        let ok = false;
        for (let k = 0; k < 4 && !ok; k++){
          try { await shot("wps", f / FPS, out); ok = true; }
          catch (e){ await new Promise(r => setTimeout(r, 500)); }
        }
        if (++n % 300 === 0) console.log(n + "/" + jobs.length, f);
      }
      console.log("完成", n);
    }
  } else if (mode === "frames"){
    const app = process.argv[3], dir = path.join(ROOT, "build/frames/ui", app); fs.mkdirSync(dir, {recursive: true});
    const recs = TL.ui.filter(r => r.app === app);
    const f0 = +(process.argv[4] ?? Math.floor(recs[0].start*FPS + .5)), f1 = +(process.argv[5] ?? Math.floor(recs[recs.length-1].end*FPS + .5));
    let n = 0;
    for (let f = f0; f < f1; f++){ const out = path.join(dir, String(f).padStart(5, "0") + ".png"); if (fs.existsSync(out)) continue; if (await shot(app, f / FPS, out)) n++; }
    console.log(app, "frames", f0, f1, "rendered", n);
  }
  await browser.close();
})();

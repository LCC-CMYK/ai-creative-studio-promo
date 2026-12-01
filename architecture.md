# 制作架构 · 《跟着 AI 小助手，探索一个创意工作室》

版本 v0.1 · 2026-11-30 · 依据 storyboard.md v0.2

## 1. 原则

- **单一时间源**：所有时间只在 `timeline.py` 定义，以「小节/拍」为单位书写，导出为秒和帧。其他模块只读 `build/timeline.json`，不自行写死时间。
- **确定性渲染**：每个模块都是 `f(t) → 画面/声音`，同一个 t 永远得到同一帧。可以从任意帧断点续渲。
- **源素材只读**：D:\ai创意 根目录下的 mp4 与图片不改动，所有产物写入 `production/`。

## 2. 时间约定

| 项 | 值 |
|---|---|
| BPM | 128 |
| 1 拍 | 0.46875 s = 14.0625 帧 |
| 1 小节 | 1.875 s = 56.25 帧 |
| 总长 | 83 小节 = 155.625 s → 4669 帧（0.5 s 尾音包含在第 83 小节内） |
| 帧率 | 30 fps，帧号从 0 开始 |
| 坐标 | `bar(n, beat=1, frac=0)` → 秒；小节、拍都从 1 开始 |
| 取整 | 剪辑点 `frame = round(sec × 30)`；动画关键帧保留浮点秒，由 Blender 插值 |

每个镜头区间为左闭右开 `[start_frame, end_frame)`，相邻镜头首尾帧号相等，不留缝也不重叠。

## 3. 模块与数据流

```
storyboard.md ──(人工转写)──► timeline.py ──► build/timeline.json
                                  │
            ┌─────────────────────┼──────────────────────┬────────────────┐
            ▼                     ▼                      ▼                ▼
   ui/  (HTML+Puppeteer)   blender/ (3D 场景)      audio/ (Python)   video/ (ffmpeg)
   renderAt(t) → PNG 序列   读 mascot.json +         SFX + 配乐分轨    源视频切片 +
   作为屏幕贴图              屏幕贴图 → EXR/PNG       → mix.wav         双色调 + 合成
            │                     │                      │                │
            └──────────► build/frames/ui/*  ──► blender ──┘                │
                                                  ▼                       ▼
                                       build/frames/3d/*.png ──► compose ──► final.mp4
```

| 模块 | 输入 | 输出 | 负责模型 |
|---|---|---|---|
| `timeline.py` | 分镜 | `timeline.json` | Opus |
| `mascot/` 动作系统 | `timeline.json` 中的 mascot 轨 | `mascot.json`（逐动作关键帧） | Opus |
| `ui/` 6 个界面复刻 | `timeline.json` 中的 ui 轨与台词 | `build/frames/ui/<app>/%05d.png` | Sonnet |
| `blender/` 场景 | `mascot.json` + UI 帧 | `build/frames/3d/%05d.png` | Sonnet |
| `audio/` | music + sfx 轨 | `build/audio/mix.wav`（-14 LUFS） | Sonnet |
| `video/` | clips 轨 + 3D 帧 + 音频 | `build/final.mp4` | Sonnet |

## 4. 目录

```
production/
  storyboard.md          分镜（已确认）
  architecture.md        本文件
  timeline.py            时间线定义 + 校验 + 导出
  mascot/
    actions.py           动作库（关键帧生成函数）
    solver.py            把 timeline 中的动作请求展开成关键帧，检查占位规则
  ui/                    HTML 界面与 Puppeteer 渲染脚本
  blender/               场景构建、导入 mascot.json、分段渲染脚本
  audio/                 SFX 合成与混音
  video/                 ffmpeg 切片与最终合成
  build/                 所有生成物（可整体删除重建）
    timeline.json
    mascot.json
    frames/ui/  frames/3d/  clips/  audio/
  _review/               审片用接触表
```

## 5. timeline.json 结构

```json
{
  "meta":   {"bpm":128, "fps":30, "bars":83, "duration":155.625, "frames":4669},
  "shots":  [{"id":"1-1","act":1,"start":0.0,"end":3.75,"f0":0,"f1":113,"cam":"...","desc":"..."}],
  "dialogue":[{"t":4.0,"speaker":"user","where":"claude","text":"..."}],
  "ui":     [{"app":"claude","start":...,"end":...,"state":"task_card"}],
  "clips":  [{"src":"音乐mv.mp4","in":17.2,"out":20.6,"at":54.375,"layout":"16:9","duotone_until":56.25}],
  "music":  [{"bars":[1,4],"section":"ambience"}],
  "sfx":    [{"t":7.03,"name":"ding","gain_db":-6}],
  "mascot": [{"t0":...,"t1":...,"action":"jump","args":{...},"zone":"free|col1-2|col11-12"}],
  "pages":  [{"page":"p01","start":39.375,"end":...}]
}
```

## 6. 渲染分段

- Blender 每 25 帧一段，每段新开进程：`blender -b scene.blend -P render_segment.py -- --start N --end N+24`。
- 段脚本先检查目标 PNG 是否已存在且非空，存在则跳过，因此中断后重跑即续渲。
- 镜头内纯 2D 部分（作品播放、PPT 页面）不进 Blender，由 ffmpeg 直接合成，3D 只渲染有场景或小方出现的帧，按 `shots[].render` 字段区分 `3d | 2d | mix`。
- Puppeteer 同样按帧号写文件，可断点续渲。

## 7. 合成与输出

- 双色调：`#1A3CFF` 映射暗部、`#FFFFFF` 映射亮部，在 `duotone_until` 所在帧切回原色（不做渐变，踩拍硬切）。
- 竖屏素材（纪录片 544×960、带货 720×1280）居中 9:16，两侧填 `#1A3CFF` 色块。
- 源视频音频：在 bars 28–54 期间按 clip 混入，配乐压低 12 dB；纪录片原声含旁白时整段静音。
- 最终编码：`libx264 -b:v 16M -pix_fmt yuv420p -r 30`，AAC 320k，响度 `loudnorm I=-14`。

## 8. 校验清单（`python timeline.py --check`）

1. 镜头首尾相接，覆盖 0 – 155.625 s，无缝无叠。
2. 所有剪辑点落在整帧（与拍点误差 ≤ 0.5 帧）。
3. 每个 clip 的 in/out 不超过源视频时长。
4. TVC 素材不取原片 4–6 s 及 30 s 之后。
5. 作品播放期间小方动作只能是 `sit / nod / idle / blink`，且 zone 为 `col1-2` 或 `col11-12`。
6. 概念样例区间（bars 55–72）每帧带 CONCEPT 标记。

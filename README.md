# 跟着 AI 小助手，探索一个创意工作室

AI 创意作品集 3D 宣传片的制作工程，片长 2:35。主角是橙色体素吉祥物“小方”。

- 分镜：[storyboard.md](storyboard.md)（v0.2，已确认）
- 架构：[architecture.md](architecture.md)

## 流水线

| 环节 | 文件 | 产出 |
|---|---|---|
| 时间轴（唯一时间源，128 BPM / 30 fps） | `timeline.py` | `build/timeline.json` |
| 小方动作 | `mascot/actions.py`、`mascot/solver.py` | `build/mascot.json` |
| 软件界面重绘（纯函数 `renderAt(app, t)`） | `ui/ui.html`、`ui/ui.js` | — |
| 界面逐帧渲染（Puppeteer） | `ui/render.js` | `build/frames/ui/` |
| 原 PPT 素材清单 | `tools/pptx_inventory.py` | `assets/ppt/` |
| 3D 场景与小方（Blender，逐帧读 `mascot.json`） | `blender/cfg.py`、`rig.py`、`sets.py`、`render_segment.py` | `build/frames/3d/` |
| 3D 分段渲染（每 25 帧一个进程，可续渲） | `tools/render_3d.py` | `build/frames/3d/` |

还没做的：全量渲染（先要出界面逐帧图）、PPT 页面段的小方、音效、FFmpeg 合成。

## 环境

- Python 3.13，`pip install python-pptx`
- Node.js，`npm install`（puppeteer-core，使用系统 Edge 或 Chrome）
- Blender 5.3、ffmpeg（后续阶段）

在 Windows PowerShell 里运行 Python 前先设置 `$env:PYTHONIOENCODING='utf-8'`。

## 运行

```powershell
python timeline.py
python mascot/solver.py
node ui/render.js sheet
node ui/render.js pages
node ui/render.js frames photoshop
python tools/render_3d.py --list
python tools/render_3d.py --scale 50 --samples 16
```

`build/` 和 `_review/` 是生成物，不进仓库。

## 素材说明

- `assets/ppt/` 里的图片取自作者本人的作品集 PPT，仅用于本片。
- 原始视频不在仓库里。它们放在仓库外的 `D:\ai创意\`，渲染时按路径读取，只读。

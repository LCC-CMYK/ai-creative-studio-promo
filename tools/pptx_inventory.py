"""列出 PPTX 每页的文字和图片，并把图片拷到 production/assets/ppt/。只读源文件。"""
import json, sys, hashlib
from pathlib import Path
from pptx import Presentation
from pptx.util import Emu

src = Path(sys.argv[1])
out = Path(__file__).resolve().parents[1] / "assets" / "ppt"
out.mkdir(parents=True, exist_ok=True)

prs = Presentation(str(src))
W, H = prs.slide_width, prs.slide_height
pages = []
for i, slide in enumerate(prs.slides, 1):
    texts, pics = [], []
    for sh in slide.shapes:
        if sh.has_text_frame and sh.text_frame.text.strip():
            texts.append(sh.text_frame.text.strip().replace("\n", " / "))
        if sh.shape_type == 13:  # PICTURE
            blob = sh.image.blob
            h = hashlib.md5(blob).hexdigest()[:8]
            name = f"p{i:02d}_{h}.{sh.image.ext}"
            (out / name).write_bytes(blob)
            pics.append({
                "file": name,
                "px": sh.image.size,
                "box": [round(sh.left / W, 3), round(sh.top / H, 3),
                        round(sh.width / W, 3), round(sh.height / H, 3)],
            })
        if sh.shape_type == 16 or getattr(sh, "media_type", None):
            texts.append("[media]")
    pages.append({"page": i, "texts": texts, "pics": pics})

(out / "inventory.json").write_text(json.dumps(pages, ensure_ascii=False, indent=1), encoding="utf-8")
for p in pages:
    t = " | ".join(p["texts"])[:110]
    print(f"p{p['page']:02d}  pics={len(p['pics'])}  {t}")

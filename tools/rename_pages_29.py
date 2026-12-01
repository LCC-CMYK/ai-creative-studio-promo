"""一次性：把 timeline.py 里旧的 35 页页码改成原稿 29 页页码。每处替换必须恰好命中一次。"""
from pathlib import Path

p = Path(__file__).resolve().parents[1] / "timeline.py"
s = p.read_text(encoding="utf-8")
R = [("露出 p04 蓝底", "露出 p03 目录"), ('"p05 MUSIC', '"p04 MUSIC'), ('"p07 MV', '"p06 MV'),
     ('"p08 3D', '"p07 3D'), ('"p10 C4D', '"p09 C4D'), ('"p11 DOCU', '"p10 DOCU'),
     ('"p13 纪录片', '"p12 纪录片'), ('"p14 T', '"p13 T'), ('"p16 TVC', '"p15 TVC'),
     ('"p17 E', '"p16 E'), ('"p19 带货', '"p18 带货'),
     ('"p20–22 AI', '"p19–20 AI'), ('"p23–25 AI', '"p21–22 AI'), ('"p26–28 AI', '"p23–24 AI'),
     ('"p29–31 AI', '"p25–26 AI'), ('"p32–33 AI', '"p27–28 AI'),
     ('"p35 结束页', '"p29 结束页'), ('"wps.p35"', '"wps.p29"'), ('{"page": "p35"}', '{"page": "p29"}'),
     ('"content": "concept_game_keyframe"', '"content": "p26_environment"'),
     ('item="blue_rect"', 'item="mv_image"')]
for a, b in R:
    n = s.count(a)
    assert n == 1, (a, n)
    s = s.replace(a, b)
p.write_text(s, encoding="utf-8")
print("ok", len(R))

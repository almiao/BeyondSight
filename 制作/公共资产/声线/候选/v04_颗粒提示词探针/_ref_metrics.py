# -*- coding: utf-8 -*-
"""用与 probe 同一套指标量 v03 历史本嗓，给出「参考线的颗粒带能量」。"""
import json
from pathlib import Path

from analyze import load, median_f0, roughness, spectral

OUT = Path(__file__).resolve().parent
REFS = {
    "v03 C 本嗓（明直武戏青年）": OUT.parents[0] / "v03/C01/C/本嗓.wav",
    "v03 A 本嗓（朴直外谷青年）": OUT.parents[0] / "v03/C01/A/本嗓.wav",
    "v01 C01 本嗓（第一轮陆寻）": OUT.parents[0] / "v01/C01/声线试音.wav",
}
rows = []
for name, p in REFS.items():
    x, sr = load(p)
    row = {"name": name, "path": str(p).replace("\\", "/"), "seconds": round(len(x) / sr, 2),
           "f0Hz": median_f0(x, sr), "rough30to90": roughness(x, sr)}
    row.update(spectral(x, sr))
    rows.append(row)
    print(name, row)
(OUT / "参考线指标.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")

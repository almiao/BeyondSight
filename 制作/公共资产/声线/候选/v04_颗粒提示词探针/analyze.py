# -*- coding: utf-8 -*-
"""比较 v04 探针各版本的声学代理指标，并拼一条对齐响度的同句对照。

只做同一模型内的相对比较，不代替人耳。输出：
- probe-metrics.json
- probe-同句对照.wav
- 试听编排.json
"""
import json
from pathlib import Path

import numpy as np
import soundfile as sf

OUT = Path(__file__).resolve().parent
GAP = 0.45
TARGET_DBFS = -20.0


def load(path):
    wav, sr = sf.read(str(path), dtype="float64")
    if wav.ndim > 1:
        wav = wav.mean(axis=1)
    return wav, sr


def frames(x, n, hop):
    if len(x) < n:
        x = np.pad(x, (0, n - len(x)))
    count = 1 + (len(x) - n) // hop
    idx = np.arange(n)[None, :] + hop * np.arange(count)[:, None]
    return x[idx]


def median_f0(x, sr, fmin=70.0, fmax=400.0):
    n, hop = int(0.04 * sr), int(0.01 * sr)
    fr = frames(x, n, hop) * np.hanning(n)
    energy = np.sqrt((fr ** 2).mean(axis=1))
    keep = energy > 0.35 * energy.max()
    lo, hi = int(sr / fmax), int(sr / fmin)
    f0s = []
    for f in fr[keep]:
        f = f - f.mean()
        ac = np.correlate(f, f, mode="full")[n - 1:]
        if ac[0] <= 0:
            continue
        ac = ac / ac[0]
        seg = ac[lo:hi]
        if len(seg) == 0:
            continue
        f0s.append(sr / (int(np.argmax(seg)) + lo))
    return round(float(np.median(f0s)), 1) if f0s else None


def spectral(x, sr):
    n, hop = int(0.04 * sr), int(0.02 * sr)
    fr = frames(x, n, hop) * np.hanning(n)
    spec = np.abs(np.fft.rfft(fr, axis=1)) ** 2 + 1e-12
    freqs = np.fft.rfftfreq(n, 1 / sr)
    ref = spec[:, (freqs >= 300) & (freqs < 1000)].sum(axis=1)
    band = lambda a, b: (freqs >= a) & (freqs < b)

    def ratio(a, b):
        return float(np.median(10 * np.log10(spec[:, band(a, b)].sum(axis=1) / ref)))

    def flat(a, b):
        s = spec[:, band(a, b)]
        return float(np.median(np.exp(np.mean(np.log(s), axis=1)) / np.mean(s, axis=1)))

    return {
        "presence2k4kDb": round(ratio(2000, 4000), 1),
        "grain4k10kDb": round(ratio(4000, 10000), 1),
        "air10k16kDb": round(ratio(10000, 16000), 1),
        "flatness2k5k": round(flat(2000, 5000), 3),
        "centroidHz": round(float(np.median((spec * freqs[None, :]).sum(axis=1) / spec.sum(axis=1)))),
    }


def roughness(x, sr):
    """包络在 30–90 Hz 的调制能量占比，声带不规则振动的粗略代理。"""
    env = np.abs(x)
    step = max(1, sr // 2000)
    k = len(env) // step
    env = env[: k * step].reshape(k, step).mean(axis=1)
    env = env - env.mean()
    if len(env) < 64:
        return None
    spec = np.abs(np.fft.rfft(env * np.hanning(len(env)))) ** 2
    freqs = np.fft.rfftfreq(len(env), 1 / 2000)
    total = spec[(freqs > 2) & (freqs < 300)].sum()
    return round(float(spec[(freqs >= 30) & (freqs <= 90)].sum() / (total + 1e-12)), 3)


def main():
    meta = json.loads((OUT / "生成记录.json").read_text(encoding="utf-8"))
    rows, clips = [], []
    for take in meta["takes"]:
        x, sr = load(OUT / take["file"])
        rms = np.sqrt((x ** 2).mean())
        m = {
            "id": take["id"],
            "label": take["label"],
            "cfg": take["cfg_value"],
            "seed": take["seed"],
            "seconds": round(len(x) / sr, 2),
            "f0Hz": median_f0(x, sr),
            "rmsDbfs": round(20 * np.log10(rms + 1e-12), 1),
            "rough30to90": roughness(x, sr),
        }
        m.update(spectral(x, sr))
        rows.append(m)
        clips.append((take["id"], take["label"], x * 10 ** ((TARGET_DBFS - m["rmsDbfs"]) / 20),
                      sr, TARGET_DBFS - m["rmsDbfs"]))

    timeline, cursor, chunks = [], 0.0, []
    sr_out = clips[0][3]
    for cid, label, wav, sr, gain_db in clips:
        assert sr == sr_out, "sample rate mismatch"
        timeline.append({"id": cid, "label": label, "start": round(cursor, 3),
                         "seconds": round(len(wav) / sr, 3), "gainDb": round(gain_db, 1)})
        chunks += [wav, np.zeros(int(GAP * sr))]
        cursor += len(wav) / sr + GAP
    sf.write(str(OUT / "probe-同句对照.wav"), np.concatenate(chunks), sr_out)

    (OUT / "probe-metrics.json").write_text(
        json.dumps({"note": "同一模型内的相对比较；代理指标不代替人耳", "rows": rows},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "试听编排.json").write_text(
        json.dumps({"targetDbfs": TARGET_DBFS, "gapSeconds": GAP, "timeline": timeline},
                   ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"{'id':<4}{'dur':>6}{'f0':>7}{'pres':>7}{'grain':>8}{'air':>7}{'flat':>7}{'cent':>7}{'rough':>7}")
    for r in rows:
        print(f"{r['id']:<4}{r['seconds']:>6}{str(r['f0Hz']):>7}{r['presence2k4kDb']:>7}"
              f"{r['grain4k10kDb']:>8}{r['air10k16kDb']:>7}{r['flatness2k5k']:>7}"
              f"{r['centroidHz']:>7}{r['rough30to90']:>7}")


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""VoxCPM2 音色提示词「颗粒感」探针。

同一句台词、同一模型、同一批参数，只改控制指令的写法，
检验「沙哑 / 颗粒」这类描述在文字造声里到底改变什么。
"""
import json
import sys
import time
from pathlib import Path

import soundfile as sf

MODEL_DIR = "E:/AIComedyRuntime/voice/models/VoxCPM2"
OUT = Path(__file__).resolve().parent
TEXT = "我排了三个月。你等下一炉吧。"

BASE = "古装武戏里的成年青年男主，二十岁出头，标准普通话，单人近讲干声。中音区有开阔的实声，音色明直略亮，咬字有弹性。开口利落，短句自然连起来，末字给足后收住。"

VARIANTS = [
    {
        "id": "V0",
        "label": "现状写法：干净平稳",
        "instruction": BASE,
        "cfg": 2.0,
        "seed": 418001,
    },
    {
        "id": "V1",
        "label": "只贴一个「沙哑」标签",
        "instruction": "古装武戏里的成年青年男主，二十岁出头，标准普通话，单人近讲干声。中音区有开阔的实声，音色明直略亮，略带沙哑，咬字有弹性。开口利落，末字收住。",
        "cfg": 2.0,
        "seed": 418002,
    },
    {
        "id": "V2",
        "label": "质感中置＋「很轻」限定＋录音干净兜底",
        "instruction": "古装武戏里的成年青年男主，二十岁出头，标准普通话。中音区偏低，实声扎实，声线里有一层很轻的粗砂颗粒，像砂纸磨过，不光滑也不发闷。咬字有弹性，开口利落，末字收住。单人近讲干声，录音干净、无底噪。",
        "cfg": 2.0,
        "seed": 418003,
    },
    {
        "id": "V3",
        "label": "写发声机制：声门松、气泡音",
        "instruction": "古装武戏里的成年青年男主，二十岁出头，标准普通话。发声位置偏低偏后，喉部放松，声门闭合略松，气声和实声混着出来，低音处有轻微的气泡音破裂。咬字短而实，句尾不拖。单人近讲干声，录音干净。",
        "cfg": 2.0,
        "seed": 418004,
    },
    {
        "id": "V4",
        "label": "英文声学术语写法",
        "instruction": "A twenty-something young man in a historical Chinese drama, standard Mandarin, close-mic dry studio recording. Low-mid pitch, solid chest resonance, with a slightly gravelly, grainy timbre and dry vocal fry at phrase endings. Crisp consonants, short phrases, firm final syllables. Clean recording, no background noise.",
        "cfg": 2.0,
        "seed": 418005,
    },
    {
        "id": "V5",
        "label": "反向禁用＋压低音量",
        "instruction": "古装武戏里的成年青年男主，二十岁出头，标准普通话，单人近讲干声。中低音，实声扎实。不要干净平滑，不要清亮，不要播音腔；压着音量说，声音有点糙。开口利落，末字收住。",
        "cfg": 2.0,
        "seed": 418006,
    },
    {
        "id": "V6",
        "label": "六层完整模板",
        "instruction": "古装正剧里的成年青年男主，二十岁出头，标准普通话。中低音区，音色偏干，声线带一层自然的粗砂颗粒，不刺不哑。胸腔共鸣扎实，口腔不刻意打开。咬字短、实、略硬，语速中等偏慢，音量压得住。单人近讲干声，录音干净无底噪，不用混响。",
        "cfg": 2.0,
        "seed": 418007,
    },
    {
        "id": "V7",
        "label": "完整模板＋cfg 1.2",
        "instruction": "古装正剧里的成年青年男主，二十岁出头，标准普通话。中低音区，音色偏干，声线带一层自然的粗砂颗粒，不刺不哑。胸腔共鸣扎实，口腔不刻意打开。咬字短、实、略硬，语速中等偏慢，音量压得住。单人近讲干声，录音干净无底噪，不用混响。",
        "cfg": 1.2,
        "seed": 418007,
    },
    {
        "id": "V8",
        "label": "质感中置写法换种子",
        "instruction": "古装武戏里的成年青年男主，二十岁出头，标准普通话。中音区偏低，实声扎实，声线里有一层很轻的粗砂颗粒，像砂纸磨过，不光滑也不发闷。咬字有弹性，开口利落，末字收住。单人近讲干声，录音干净、无底噪。",
        "cfg": 2.0,
        "seed": 418013,
    },
    {
        "id": "V9",
        "label": "克隆 C 本嗓＋加粗指令",
        "instruction": "声音比参考更粗粝一些，声线带轻微的砂粒感，压着音量说话。",
        "cfg": 2.0,
        "seed": 418009,
        "reference": "制作/公共资产/声线/候选/v03/C01/C/本嗓.wav",
    },
]


def main() -> int:
    from voxcpm import VoxCPM

    t0 = time.time()
    model = VoxCPM.from_pretrained(MODEL_DIR, load_denoiser=False, optimize=False)
    load_s = round(time.time() - t0, 2)
    sr = model.tts_model.sample_rate
    print(f"[load] {load_s}s  sr={sr}", flush=True)

    records = []
    for v in VARIANTS:
        ref = v.get("reference")
        ref_abs = str((OUT.parents[4] / ref).resolve()) if ref else None
        text = f"({v['instruction']}){TEXT}"
        t1 = time.time()
        wav = model.generate(
            text=text,
            cfg_value=v["cfg"],
            inference_timesteps=20,
            max_len=750,
            retry_badcase=True,
            retry_badcase_max_times=1,
            reference_wav_path=ref_abs,
            seed=v["seed"],
        )
        cost = round(time.time() - t1, 2)
        path = OUT / f"{v['id']}-{v['label'].replace('/', '_')}.wav"
        sf.write(str(path), wav, sr)
        rec = {
            "id": v["id"],
            "label": v["label"],
            "file": path.name,
            "instruction": v["instruction"],
            "text": TEXT,
            "cfg_value": v["cfg"],
            "inference_timesteps": 20,
            "max_len": 750,
            "seed": v["seed"],
            "reference": ref,
            "seconds": round(len(wav) / sr, 3),
            "generateSeconds": cost,
        }
        records.append(rec)
        print(f"[{v['id']}] {rec['seconds']}s audio in {cost}s -> {path.name}", flush=True)

    meta = {
        "model": "OpenBMB/VoxCPM2",
        "weights": MODEL_DIR,
        "loadSeconds": load_s,
        "sampleRate": sr,
        "purpose": "同一句台词下，音色提示词写法对沙哑颗粒感的实际影响",
        "text": TEXT,
        "takes": records,
    }
    (OUT / "生成记录.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("done", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

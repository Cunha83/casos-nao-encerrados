#!/usr/bin/env python3
"""Generate Orus (gemini-3.8-flash-tts) narration for Casos ep.02 and a subtle D-minor ambient noir bed."""
import array
import base64
import json
import math
import os
import subprocess
import wave
from pathlib import Path

from google import genai

ROOT = Path(__file__).resolve().parent
AUDIO_DIR = ROOT / "audio"
SCRIPT_PATH = ROOT / "script_ep02.json"

MODEL = "gemini-3.8-flash-tts"
VOICE = "Orus"


def probe_duration(path: Path) -> float:
    return float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            text=True,
        ).strip()
    )


def synth_orus(client: genai.Client, text: str, out_wav: Path) -> float:
    r = client.interactions.create(
        model=MODEL,
        input=text,
        generation_config={"speech_config": [{"voice": VOICE, "language": "pt-BR"}]},
        response_modalities=["audio"],
    )
    d = r.model_dump()
    b64 = None
    oa = d.get("output_audio")
    if isinstance(oa, dict) and oa.get("data"):
        b64 = oa["data"]
    elif isinstance(oa, (str, bytes)):
        b64 = oa
    if not b64:
        for st in d.get("steps") or []:
            for it in st.get("content") or []:
                if it.get("data"):
                    b64 = it["data"]
                    break
            if b64:
                break
    if not b64:
        raise RuntimeError(f"No audio returned for {out_wav.name}: {list(d.keys())}")
    raw = base64.b64decode(b64) if isinstance(b64, str) else b64
    out_wav.write_bytes(raw)
    return probe_duration(out_wav)


def synthesize_ambient_noir(out_wav: Path, sr: int = 48000, duration: float = 60.0) -> float:
    """Pure-stdlib somber D-minor documentary drone/pad loop (zero numpy DLLs)."""
    n = int(round(duration * sr))
    left = [0.0] * n
    right = [0.0] * n
    two_pi = 2.0 * math.pi
    inv_sr = 1.0 / sr

    # Slow evolving dark chord cycle: Dm -> Bb -> Gm -> A7 (15s each)
    chords = [
        (73.42, 110.00, 146.83, 174.61),  # Dm
        (58.27, 116.54, 146.83, 174.61),  # Bb
        (98.00, 116.54, 146.83, 196.00),  # Gm
        (55.00, 110.00, 138.59, 164.81),  # A
    ]
    seg_len = duration / len(chords)
    overlap = 2.5

    for ci, freqs in enumerate(chords):
        t_start = ci * seg_len
        i0 = int(max(0, (t_start - overlap) * sr))
        i1 = int(min(n, (t_start + seg_len + overlap) * sr))
        span = (i1 - i0) * inv_sr
        for idx in range(i0, i1):
            st = (idx - i0) * inv_sr
            env = math.sin(math.pi * max(0.0, min(1.0, st / span))) ** 1.4
            t = idx * inv_sr
            val_l = 0.0
            val_r = 0.0
            for fi, f in enumerate(freqs):
                w = two_pi * f
                # Gentle detune & slow breathing LFO
                lfo = 0.85 + 0.15 * math.sin(two_pi * (0.07 + 0.02 * fi) * t)
                val_l += math.sin(w * t) * lfo * (0.35 if fi == 0 else 0.18)
                val_r += math.sin((w * 1.002) * t + 0.4) * lfo * (0.35 if fi == 0 else 0.18)
            left[idx] += val_l * env
            right[idx] += val_r * env

    # Subtle distant soft pulse every 3.0s (very restrained documentary tension)
    for beat_i in range(int(duration / 3.0)):
        i0 = int(beat_i * 3.0 * sr)
        i1 = min(n, i0 + int(1.6 * sr))
        for idx in range(i0, i1):
            nt = (idx - i0) * inv_sr
            att = min(1.0, nt / 0.04)
            dec = math.exp(-nt * 2.8)
            pulse = math.sin(two_pi * 55.0 * nt) * att * dec * 0.22
            left[idx] += pulse
            right[idx] += pulse

    peak = max(max(abs(x) for x in left), max(abs(x) for x in right))
    scale = (0.35 / peak) if peak > 0 else 1.0
    xf = int(0.8 * sr)
    pcm = array.array("h")
    for idx in range(n):
        fade = 1.0
        if idx < xf:
            fade = idx / xf
        elif idx >= n - xf:
            fade = (n - 1 - idx) / xf
        lv = max(-1.0, min(1.0, left[idx] * scale * fade))
        rv = max(-1.0, min(1.0, right[idx] * scale * fade))
        pcm.append(int(lv * 32767))
        pcm.append(int(rv * 32767))

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return duration


def main() -> None:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY not set in environment.")
    client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})

    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    data = json.loads(SCRIPT_PATH.read_text(encoding="utf-8"))
    manifest = {"voice": VOICE, "model": MODEL, "scenes": [], "shorts": {}}

    for s in data["scenes"]:
        sid = s["id"]
        out_wav = AUDIO_DIR / f"{sid}.wav"
        if sid == "c01" and out_wav.exists() and out_wav.stat().st_size > 10000:
            dur = probe_duration(out_wav)
            print(f"[reuse] {sid}.wav: {dur:.2f}s")
        else:
            print(f"Synthesizing {sid} with {MODEL}/{VOICE}...")
            dur = synth_orus(client, s["narration"], out_wav)
            print(f"  -> {sid}.wav: {dur:.2f}s")
        manifest["scenes"].append({"id": sid, "name": s["name"], "badge": s["badge"], "file": out_wav.name, "vo_duration": round(dur, 3)})

    # Short 1 closing question
    s1_close_wav = AUDIO_DIR / "short1_closing.wav"
    if not s1_close_wav.exists():
        print("Synthesizing short1_closing.wav...")
        s1_c_dur = synth_orus(client, "Como alguém some no meio da multidão?", s1_close_wav)
    else:
        s1_c_dur = probe_duration(s1_close_wav)
    print(f"  -> short1_closing.wav: {s1_c_dur:.2f}s")
    manifest["shorts"]["short1_closing"] = {"file": s1_close_wav.name, "duration": round(s1_c_dur, 3)}

    amb_wav = AUDIO_DIR / "ambient_noir.wav"
    amb_dur = synthesize_ambient_noir(amb_wav)
    manifest["ambient_file"] = amb_wav.name
    manifest["ambient_duration"] = round(amb_dur, 3)

    (AUDIO_DIR / "audio_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    total_vo = sum(x["vo_duration"] for x in manifest["scenes"])
    print(f"DONE. Total raw VO: {total_vo:.2f}s ({total_vo/60:.2f} min)")


if __name__ == "__main__":
    main()

import argparse
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np
from scipy.signal import butter, filtfilt, sosfiltfilt


def _soft_saw(phase: np.ndarray) -> np.ndarray:
    """Dente de serra suavizada (somente primeiros 6 harmonicos para calor de cordas)."""
    out = np.zeros_like(phase, dtype=np.float32)
    for k in range(1, 7):
        sign = 1.0 if (k % 2 == 1) else -1.0
        out += (sign / k) * np.sin(k * phase)
    return out * 0.62


def _build_pad_strings(duration: float, sr: int) -> tuple[np.ndarray, np.ndarray]:
    """Camada 1: Pad/cordas sombrias em Re menor (ciclos de 16s: Dm -> Bbmaj7 -> Gm -> Asus4)."""
    n = int(round(duration * sr))
    pad_l = np.zeros(n, dtype=np.float32)
    pad_r = np.zeros(n, dtype=np.float32)

    # Progressao de acordes (4s cada, 16s por ciclo)
    chords = [
        [146.83, 174.61, 220.00, 293.66],  # Dm (D3, F3, A3, D4)
        [116.54, 174.61, 220.00, 293.66],  # Bbmaj7 (Bb2, F3, A3, D4)
        [196.00, 233.08, 293.66, 146.83],  # Gm (G3, Bb3, D4, D3)
        [110.00, 164.81, 220.00, 293.66],  # Asus4 (A2, E3, A3, D4)
    ]
    seg_s = 4.0
    xfade_s = 1.4
    detune_up = 2.0 ** (4.0 / 1200.0)    # +4 cents
    detune_dn = 2.0 ** (-4.0 / 1200.0)   # -4 cents

    t_global = np.arange(n, dtype=np.float32) / sr
    num_segs = int(np.ceil(duration / seg_s))
    for i in range(num_segs):
        c_idx = i % len(chords)
        freqs = chords[c_idx]
        s_start = max(0, int(round((i * seg_s - xfade_s * 0.5) * sr)))
        s_end = min(n, int(round(((i + 1) * seg_s + xfade_s * 0.5) * sr)))
        if s_end <= s_start:
            continue
        length = s_end - s_start
        t_loc = t_global[s_start:s_end] - (i * seg_s - xfade_s * 0.5)
        dur_loc = length / sr

        # Envelope de crossfade suave (cosseno)
        env = np.ones(length, dtype=np.float32)
        fade_n = min(int(xfade_s * sr), length // 2)
        if i > 0 and fade_n > 0:
            env[:fade_n] = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, fade_n, dtype=np.float32))
        if i < num_segs - 1 and fade_n > 0:
            env[-fade_n:] = 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, fade_n, dtype=np.float32))

        chord_l = np.zeros(length, dtype=np.float32)
        chord_r = np.zeros(length, dtype=np.float32)
        for j, f in enumerate(freqs):
            ph0 = 0.7 * j + 0.3 * i
            # L: leve detune para cima, R: leve detune para baixo + mistura de triangulo
            ph_l = 2.0 * np.pi * (f * detune_up) * t_global[s_start:s_end] + ph0
            ph_r = 2.0 * np.pi * (f * detune_dn) * t_global[s_start:s_end] + ph0 + 0.45
            weight = 0.32 if j == 0 else (0.26 if j < 3 else 0.18)
            chord_l += weight * (_soft_saw(ph_l) + 0.35 * np.sin(ph_l))
            chord_r += weight * (_soft_saw(ph_r) + 0.35 * np.sin(ph_r))

        pad_l[s_start:s_end] += chord_l * env
        pad_r[s_start:s_end] += chord_r * env

    # Respiracao lenta
    breath = 0.80 + 0.20 * np.sin(2.0 * np.pi * 0.08 * t_global)
    pad_l *= breath
    pad_r *= (0.80 + 0.20 * np.sin(2.0 * np.pi * 0.08 * t_global + 0.7))

    # Filtro passa-baixa em ~950 Hz (presenca clara nos medios-graves e medios)
    sos_lp = butter(4, 950.0 / (sr / 2.0), btype="low", output="sos")
    pad_l = sosfiltfilt(sos_lp, pad_l).astype(np.float32)
    pad_r = sosfiltfilt(sos_lp, pad_r).astype(np.float32)
    # Remove sub-rumble excessivo < 55 Hz
    sos_hp = butter(2, 55.0 / (sr / 2.0), btype="high", output="sos")
    pad_l = sosfiltfilt(sos_hp, pad_l).astype(np.float32)
    pad_r = sosfiltfilt(sos_hp, pad_r).astype(np.float32)

    return pad_l * 0.55, pad_r * 0.55


def _felt_piano_note(freq: float, dur_s: float, sr: int, vel: float = 1.0) -> np.ndarray:
    """Nota de piano abafado (felt piano) com ataque 18ms e decaimento 2.2s."""
    n = int(round(dur_s * sr))
    t = np.arange(n, dtype=np.float32) / sr
    atk_n = max(1, int(0.018 * sr))
    env = np.exp(-t / 0.95)
    env[:atk_n] *= np.linspace(0.0, 1.0, atk_n, dtype=np.float32) ** 0.7
    # Decaimento mais rapido nos harmonicos superiores
    tone = (
        1.00 * np.sin(2.0 * np.pi * freq * t)
        + 0.42 * np.exp(-t / 0.52) * np.sin(2.0 * np.pi * (freq * 2.001) * t)
        + 0.16 * np.exp(-t / 0.30) * np.sin(2.0 * np.pi * (freq * 3.003) * t)
        + 0.06 * np.exp(-t / 0.18) * np.sin(2.0 * np.pi * (freq * 4.006) * t)
    )
    # Leve toque mecanico de feltro nos primeiros 25ms
    out = tone * env * vel
    fade_out = min(n, int(0.08 * sr))
    if fade_out > 0:
        out[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)
    return out


def _apply_stereo_delay(sig_l: np.ndarray, sig_r: np.ndarray, sr: int) -> tuple[np.ndarray, np.ndarray]:
    """Multi-tap feedback delay estereo simples para profundidade de documentario."""
    out_l = sig_l.copy()
    out_r = sig_r.copy()
    n = len(sig_l)
    taps = [
        (0.32, 0.34, 0.16),
        (0.49, 0.14, 0.30),
        (0.74, 0.20, 0.18),
        (1.08, 0.11, 0.15),
        (1.45, 0.08, 0.09),
    ]
    for delay_s, g_l, g_r in taps:
        d = int(round(delay_s * sr))
        if d < n:
            out_l[d:] += sig_r[:-d] * g_l
            out_r[d:] += sig_l[:-d] * g_r
    sos_d = butter(2, 2200.0 / (sr / 2.0), btype="low", output="sos")
    out_l = sosfiltfilt(sos_d, out_l).astype(np.float32)
    out_r = sosfiltfilt(sos_d, out_r).astype(np.float32)
    return out_l, out_r


def _build_felt_piano(duration: float, sr: int) -> tuple[np.ndarray, np.ndarray]:
    """Camada 2: Motivo minimalista de piano abafado em Re menor."""
    n = int(round(duration * sr))
    dry_l = np.zeros(n, dtype=np.float32)
    dry_r = np.zeros(n, dtype=np.float32)

    # Padrao de 16s alinhado aos acordes Dm -> Bbmaj7 -> Gm -> Asus4
    # (tempo_no_ciclo, frequencia, vel, pan -1..1)
    notes_hz = {
        "D4": 293.66,
        "F4": 349.23,
        "A4": 440.00,
        "E4": 329.63,
        "C4": 261.63,
        "G4": 392.00,
    }
    pattern = [
        (0.10, "D4", 0.90, -0.25),
        (1.60, "A4", 0.72, 0.25),
        (2.85, "F4", 0.78, -0.10),
        (4.15, "D4", 0.85, 0.15),
        (5.75, "F4", 0.68, -0.30),
        (7.10, "E4", 0.74, 0.20),
        (8.25, "G4", 0.82, -0.18),
        (9.85, "D4", 0.70, 0.22),
        (11.20, "C4", 0.66, -0.20),
        (12.35, "E4", 0.84, 0.18),
        (13.95, "A4", 0.68, -0.12),
        (15.10, "E4", 0.60, 0.10),
    ]
    cycle_s = 16.0
    note_dur = 2.4
    num_cycles = int(np.ceil(duration / cycle_s))

    # Pre-computa cada nota unica uma vez para velocidade
    cache = {}
    for _, name, _, _ in pattern:
        if name not in cache:
            cache[name] = _felt_piano_note(notes_hz[name], note_dur, sr, vel=1.0)

    for c in range(num_cycles):
        base_t = c * cycle_s
        for offset_t, name, vel, pan in pattern:
            t0 = base_t + offset_t
            if t0 >= duration:
                break
            idx = int(round(t0 * sr))
            wav = cache[name]
            take = min(len(wav), n - idx)
            gl = vel * np.sqrt(0.5 * (1.0 - pan))
            gr = vel * np.sqrt(0.5 * (1.0 + pan))
            dry_l[idx : idx + take] += wav[:take] * gl
            dry_r[idx : idx + take] += wav[:take] * gr

    wet_l, wet_r = _apply_stereo_delay(dry_l, dry_r, sr)
    return wet_l * 0.62, wet_r * 0.62


def _build_pulse_and_tick(duration: float, sr: int) -> tuple[np.ndarray, np.ndarray]:
    """Camada 3: Batida grave macia (1.6s) com harmonico 195 Hz + relogio abafado (0.8s)."""
    n = int(round(duration * sr))
    sig_l = np.zeros(n, dtype=np.float32)
    sig_r = np.zeros(n, dtype=np.float32)

    # Batida grave macia pre-computada (0.55s)
    bd_n = int(0.55 * sr)
    tb = np.arange(bd_n, dtype=np.float32) / sr
    atk = max(1, int(0.015 * sr))
    env_b = np.exp(-tb / 0.14)
    env_b[:atk] *= np.linspace(0.0, 1.0, atk, dtype=np.float32)
    # 65-130 Hz + harmonico claro em 195 Hz para audibilidade em notebook/celular
    kick_wave = (
        0.58 * np.sin(2.0 * np.pi * (65.0 + 65.0 * np.exp(-tb * 14.0)) * tb)
        + 0.34 * np.sin(2.0 * np.pi * 195.0 * tb) * np.exp(-tb / 0.09)
    ) * env_b
    b_k, a_k = butter(3, 420.0 / (sr / 2.0), btype="low")
    kick_wave = filtfilt(b_k, a_k, kick_wave).astype(np.float32) * 0.42

    step_bd = int(round(1.6 * sr))
    for i, start in enumerate(range(0, n, step_bd)):
        take = min(bd_n, n - start)
        accent = 1.0 if (i % 2 == 0) else 0.72
        sig_l[start : start + take] += kick_wave[:take] * accent
        sig_r[start : start + take] += kick_wave[:take] * accent

    # Pulso sutil tipo relogio abafado (600-1400 Hz) a cada 0.8s
    rng = np.random.default_rng(196608)
    tk_n = int(0.075 * sr)
    tt = np.arange(tk_n, dtype=np.float32) / sr
    env_t = np.exp(-tt / 0.012)
    env_t[: max(1, int(0.003 * sr))] *= np.linspace(0.0, 1.0, max(1, int(0.003 * sr)), dtype=np.float32)
    b_tk, a_tk = butter(2, [600.0 / (sr / 2.0), 1400.0 / (sr / 2.0)], btype="band")
    tick_a = filtfilt(b_tk, a_tk, rng.standard_normal(tk_n) * env_t).astype(np.float32) * 0.36
    tick_b = filtfilt(b_tk, a_tk, rng.standard_normal(tk_n) * env_t).astype(np.float32) * 0.24
    # Adiciona corpo tonal discreto no tick para soar como relogio mecanico abafado
    tick_a += (0.045 * np.sin(2.0 * np.pi * 880.0 * tt) * env_t).astype(np.float32)
    tick_b += (0.032 * np.sin(2.0 * np.pi * 740.0 * tt) * env_t).astype(np.float32)

    step_tk = int(round(0.8 * sr))
    for i, start in enumerate(range(int(0.4 * sr), n, step_tk)):
        take = min(tk_n, n - start)
        if i % 2 == 0:
            sig_l[start : start + take] += tick_a[:take] * 0.88
            sig_r[start : start + take] += tick_a[:take] * 0.68
        else:
            sig_l[start : start + take] += tick_b[:take] * 0.68
            sig_r[start : start + take] += tick_b[:take] * 0.88

    return sig_l, sig_r


def _build_ambience(duration: float, sr: int) -> tuple[np.ndarray, np.ndarray]:
    """Camada 4: Ambiencia minima de arquivo (ruido rosa filtrado suavemente)."""
    n = int(round(duration * sr))
    rng = np.random.default_rng(1969)
    b_pink = np.array([0.049922035, -0.095993537, 0.050612699, -0.004408786])
    a_pink = np.array([1.0, -2.494956002, 2.017265875, -0.522189400])
    b_bp, a_bp = butter(2, [220.0 / (sr / 2.0), 1800.0 / (sr / 2.0)], btype="band")
    tex_l = filtfilt(b_bp, a_bp, filtfilt(b_pink, a_pink, rng.standard_normal(n))).astype(np.float32)
    tex_r = filtfilt(b_bp, a_bp, filtfilt(b_pink, a_pink, rng.standard_normal(n))).astype(np.float32)
    return tex_l * 0.032, tex_r * 0.032


def synthesize_music_wav(wav_path: Path, duration: float, sr: int = 48000) -> None:
    pad_l, pad_r = _build_pad_strings(duration, sr)
    pno_l, pno_r = _build_felt_piano(duration, sr)
    pul_l, pul_r = _build_pulse_and_tick(duration, sr)
    amb_l, amb_r = _build_ambience(duration, sr)

    sig_l = pad_l + pno_l + pul_l + amb_l
    sig_r = pad_r + pno_r + pul_r + amb_r
    n = len(sig_l)

    fi = min(n, int(0.15 * sr))
    fo = min(n, int(0.80 * sr))
    if fi > 0:
        r_in = np.linspace(0.0, 1.0, fi, dtype=np.float32)
        sig_l[:fi] *= r_in
        sig_r[:fi] *= r_in
    if fo > 0:
        r_out = np.linspace(1.0, 0.0, fo, dtype=np.float32)
        sig_l[-fo:] *= r_out
        sig_r[-fo:] *= r_out

    stereo = np.stack([sig_l, sig_r], axis=1)
    peak = float(np.max(np.abs(stereo))) + 1e-12
    stereo = (stereo / peak) * 0.85
    pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)

    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def probe_duration(path: Path) -> float:
    return float(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            text=True,
        ).strip()
    )


def render_isolated(raw_wav: Path, out_path: Path) -> None:
    cmd = ["ffmpeg", "-y", "-i", str(raw_wav), "-af", "loudnorm=I=-16:TP=-1.5:LRA=8"]
    if out_path.suffix.lower() == ".mp3":
        cmd.extend(["-c:a", "libmp3lame", "-b:a", "192k"])
    cmd.append(str(out_path))
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def mix_with_voice(voice_path: Path, music_raw_wav: Path, mix_out: Path, bed_dur: float) -> None:
    fade_start = max(0.0, bed_dur - 0.8)
    # Normaliza a trilha internamente (-16 LUFS), abre pocket em 1800 Hz, posiciona em -12 dB
    # e aplica ducking suave via sidechaincompress controlado pela voz
    fc = (
        f"[0:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,apad=whole_dur={bed_dur:.3f},asplit=2[vo_mix][vo_sc];"
        "[1:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
        "loudnorm=I=-16:TP=-1.5:LRA=8,aresample=48000,"
        "equalizer=f=1800:t=q:w=1.0:g=-3.5,"
        f"volume=-8dB,afade=t=in:st=0:d=0.15,afade=t=out:st={fade_start:.3f}:d=0.8[mus_pre];"
        "[mus_pre][vo_sc]sidechaincompress=threshold=0.04:ratio=2.8:attack=25:release=350[mus_duck];"
        "[vo_mix][mus_duck]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
        "loudnorm=I=-15:TP=-1.5:LRA=8[out]"
    )
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(voice_path),
        "-i",
        str(music_raw_wav),
        "-filter_complex",
        fc,
        "-map",
        "[out]",
        "-c:a",
        "libmp3lame",
        "-b:a",
        "192k",
        str(mix_out),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    parser = argparse.ArgumentParser(description="Gera trilha discreta de documentario policial em Re menor.")
    parser.add_argument("--duration", type=float, required=True, help="Duracao da trilha em segundos.")
    parser.add_argument("--out", required=True, help="Arquivo de saida da trilha isolada (.wav ou .mp3).")
    parser.add_argument("--mix-voice", help="Arquivo de voz opcional para mixar com a trilha.")
    parser.add_argument("--mix-out", help="Arquivo de saida da mixagem voz + trilha (.mp3).")
    args = parser.parse_args()

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as td:
        raw_wav = Path(td) / "music_raw.wav"
        synthesize_music_wav(raw_wav, args.duration, sr=48000)
        render_isolated(raw_wav, out_path)
        print(f"TRILHA_ISOLADA: {out_path.resolve()} | Duracao: {probe_duration(out_path):.2f}s")

        if args.mix_voice and args.mix_out:
            voice_path = Path(args.mix_voice)
            mix_out = Path(args.mix_out)
            mix_out.parent.mkdir(parents=True, exist_ok=True)
            mix_with_voice(voice_path, raw_wav, mix_out, args.duration)
            print(f"MIX_VOZ_TRILHA: {mix_out.resolve()} | Duracao: {probe_duration(mix_out):.2f}s")


if __name__ == "__main__":
    main()

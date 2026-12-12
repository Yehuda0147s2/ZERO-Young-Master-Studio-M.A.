"""Music & Audio Intelligence Studio — SMF MIDI composer, pure-Python WAV synthesizer/mixer, and PCM analyzer."""

from __future__ import annotations

import math
import struct
import wave
from pathlib import Path
from typing import Any


MOOD_PROGRESSIONS: dict[str, dict[str, Any]] = {
    "educational_inspiring": {
        "bpm": 104,
        "scale_midi": [60, 62, 64, 67, 69, 72],  # C major pentatonic
        "bass_roots": [48, 45, 41, 43],  # C3, A2, F2, G2
    },
    "tech_focus": {
        "bpm": 116,
        "scale_midi": [57, 60, 62, 64, 67, 69],  # A minor pentatonic
        "bass_roots": [45, 41, 48, 43],
    },
    "documentary_calm": {
        "bpm": 86,
        "scale_midi": [62, 64, 66, 69, 71, 74],  # D major pentatonic
        "bass_roots": [50, 47, 43, 45],
    },
    "shorts_energetic": {
        "bpm": 124,
        "scale_midi": [64, 67, 69, 71, 74, 76],  # E minor pentatonic
        "bass_roots": [40, 48, 45, 47],
    },
}


def _midi_note_to_hz(note: int) -> float:
    return 440.0 * (2.0 ** ((note - 69) / 12.0))


def _encode_vlq(value: int) -> bytes:
    """Encode non-negative integer as Standard MIDI Variable-Length Quantity."""
    buf = [value & 0x7F]
    value >>= 7
    while value > 0:
        buf.append((value & 0x7F) | 0x80)
        value >>= 7
    buf.reverse()
    return bytes(buf)


def build_standard_midi_bytes(
    *,
    notes: list[dict[str, Any]],
    bpm: int = 104,
    ticks_per_beat: int = 480,
) -> bytes:
    """Build a genuine SMF Format 1 MIDI binary (.mid) from scheduled note events."""
    tempo_us = int(60_000_000 / max(40, min(220, bpm)))
    # Track 0: tempo & time signature meta track
    t0_events = bytearray()
    t0_events.extend(_encode_vlq(0) + b"\xFF\x51\x03" + tempo_us.to_bytes(3, "big"))
    t0_events.extend(_encode_vlq(0) + b"\xFF\x58\x04\x04\x02\x18\x08")
    t0_events.extend(_encode_vlq(0) + b"\xFF\x2F\x00")
    t0_chunk = b"MTrk" + struct.pack(">I", len(t0_events)) + bytes(t0_events)

    # Track 1: melodic & bass note events sorted by tick
    raw_midi_msgs: list[tuple[int, bytes]] = []
    beats_per_sec = bpm / 60.0
    for n in notes:
        start_tick = max(0, int(round(float(n["start_sec"]) * beats_per_sec * ticks_per_beat)))
        end_tick = max(start_tick + 60, int(round(float(n["end_sec"]) * beats_per_sec * ticks_per_beat)))
        ch = max(0, min(15, int(n.get("channel", 0))))
        pitch = max(21, min(108, int(n["midi"])))
        vel = max(16, min(127, int(n.get("velocity", 88))))
        raw_midi_msgs.append((start_tick, bytes([0x90 | ch, pitch, vel])))
        raw_midi_msgs.append((end_tick, bytes([0x80 | ch, pitch, 0])))

    raw_midi_msgs.sort(key=lambda item: item[0])
    t1_events = bytearray()
    prev_tick = 0
    for tick, msg in raw_midi_msgs:
        delta = max(0, tick - prev_tick)
        prev_tick = tick
        t1_events.extend(_encode_vlq(delta) + msg)
    t1_events.extend(_encode_vlq(0) + b"\xFF\x2F\x00")
    t1_chunk = b"MTrk" + struct.pack(">I", len(t1_events)) + bytes(t1_events)

    header = b"MThd" + struct.pack(">IHHH", 6, 1, 2, ticks_per_beat)
    return header + t0_chunk + t1_chunk


def analyze_wav_file(wav_path: Path) -> dict[str, Any]:
    """Perform genuine PCM inspection on a .wav file: duration, peak/RMS dBFS, silence ratio, clipping."""
    with wave.open(str(wav_path), "rb") as wf:
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        nframes = wf.getnframes()
        raw = wf.readframes(nframes)

    if sampwidth != 2 or nframes == 0:
        return {
            "path": str(wav_path),
            "valid_wav": True,
            "channels": channels,
            "sample_rate": framerate,
            "sample_width_bytes": sampwidth,
            "duration_seconds": round(nframes / max(1, framerate), 3),
            "peak_dbfs": -96.0,
            "rms_dbfs": -96.0,
            "silence_ratio": 1.0,
            "clipping_samples": 0,
            "clipping_detected": False,
        }

    total_samples = len(raw) // 2
    samples = struct.unpack(f"<{total_samples}h", raw)
    max_abs = 0
    sum_sq = 0.0
    silent_count = 0
    clipping_count = 0
    silence_threshold = int(32767 * 0.005)  # -46 dBFS
    clip_threshold = 32700

    for s in samples:
        a = abs(s)
        if a > max_abs:
            max_abs = a
        if a <= silence_threshold:
            silent_count += 1
        if a >= clip_threshold:
            clipping_count += 1
        norm = s / 32768.0
        sum_sq += norm * norm

    peak_norm = max(1e-6, max_abs / 32768.0)
    rms_norm = max(1e-6, math.sqrt(sum_sq / max(1, total_samples)))
    peak_dbfs = round(20.0 * math.log10(peak_norm), 2)
    rms_dbfs = round(20.0 * math.log10(rms_norm), 2)

    return {
        "path": str(wav_path),
        "valid_wav": True,
        "channels": channels,
        "sample_rate": framerate,
        "sample_width_bytes": sampwidth,
        "duration_seconds": round(nframes / max(1, framerate), 3),
        "peak_amplitude": round(max_abs / 32768.0, 4),
        "peak_dbfs": peak_dbfs,
        "rms_dbfs": rms_dbfs,
        "silence_ratio": round(silent_count / max(1, total_samples), 4),
        "clipping_samples": clipping_count,
        "clipping_detected": clipping_count > 0,
    }


def _write_mono_wav(path: Path, samples: list[float], sample_rate: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = bytearray(len(samples) * 2)
    for i, val in enumerate(samples):
        clamped = max(-0.96, min(0.96, val))
        struct.pack_into("<h", pcm, i * 2, int(clamped * 32767))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(pcm))


class MusicAudioStudio:
    """Modular music production engine connected to shared timelines with MIDI, stems, SFX, and mastering."""

    def compose_soundtrack(
        self,
        *,
        outputs_dir: Path,
        seed_text: str,
        mood: str = "educational_inspiring",
        duration_seconds: float = 12.0,
        sample_rate: int = 22050,
    ) -> dict[str, Any]:
        preset = MOOD_PROGRESSIONS.get(mood, MOOD_PROGRESSIONS["educational_inspiring"])
        bpm = int(preset["bpm"])
        scale = list(preset["scale_midi"])
        bass_roots = list(preset["bass_roots"])
        dur = max(4.0, min(45.0, float(duration_seconds)))
        beat_sec = 60.0 / bpm
        seed_offset = sum(ord(c) for c in seed_text)

        notes: list[dict[str, Any]] = []
        t = 0.0
        step = 0
        while t < dur - 0.15:
            # Melody note every half-beat or beat
            note_len = beat_sec * (0.5 if step % 3 == 1 else 1.0)
            mel_midi = scale[(seed_offset + step * 2 + (step // 4)) % len(scale)]
            notes.append(
                {
                    "track": "melody",
                    "channel": 0,
                    "midi": mel_midi,
                    "hz": round(_midi_note_to_hz(mel_midi), 2),
                    "start_sec": round(t, 3),
                    "end_sec": round(min(dur, t + note_len * 0.92), 3),
                    "velocity": 86,
                }
            )
            # Bass root every 2 beats
            if step % 2 == 0:
                bass_midi = bass_roots[(step // 2 + seed_offset) % len(bass_roots)]
                notes.append(
                    {
                        "track": "bass",
                        "channel": 1,
                        "midi": bass_midi,
                        "hz": round(_midi_note_to_hz(bass_midi), 2),
                        "start_sec": round(t, 3),
                        "end_sec": round(min(dur, t + beat_sec * 1.9), 3),
                        "velocity": 78,
                    }
                )
            t += note_len
            step += 1

        # Stage 1: Write real SMF MIDI file
        midi_path = outputs_dir / "06_soundtrack.mid"
        midi_path.parent.mkdir(parents=True, exist_ok=True)
        midi_bytes = build_standard_midi_bytes(notes=notes, bpm=bpm)
        midi_path.write_bytes(midi_bytes)

        # Stage 2: Render separate stems (melody_pad, bass_pulse, transition_sfx) cleanly
        total_frames = int(dur * sample_rate)
        melody_buf = [0.0] * total_frames
        bass_buf = [0.0] * total_frames
        sfx_buf = [0.0] * total_frames

        for n in notes:
            s_idx = max(0, int(n["start_sec"] * sample_rate))
            e_idx = min(total_frames, int(n["end_sec"] * sample_rate))
            hz = float(n["hz"])
            target = melody_buf if n["track"] == "melody" else bass_buf
            dur_n = max(0.05, n["end_sec"] - n["start_sec"])
            for i in range(s_idx, e_idx):
                local_t = (i - s_idx) / sample_rate
                env = min(1.0, local_t / 0.025) * min(1.0, max(0.0, (dur_n - local_t) / 0.08))
                if n["track"] == "melody":
                    wave_v = 0.65 * math.sin(2.0 * math.pi * hz * local_t) + 0.25 * math.sin(
                        4.0 * math.pi * hz * local_t
                    )
                    target[i] += wave_v * env * 0.34
                else:
                    wave_v = 0.8 * math.sin(2.0 * math.pi * hz * local_t) + 0.15 * math.sin(
                        6.0 * math.pi * hz * local_t
                    )
                    target[i] += wave_v * env * 0.38

        # Subtle intro + chapter transition chimes every 4 seconds
        chime_times = [round(k * 4.0, 2) for k in range(int(dur // 4) + 1) if k * 4.0 < dur - 0.5]
        for ct in chime_times:
            s_idx = int(ct * sample_rate)
            c_len = int(0.45 * sample_rate)
            for j in range(c_len):
                if s_idx + j >= total_frames:
                    break
                lt = j / sample_rate
                env = math.exp(-6.0 * lt)
                sfx_buf[s_idx + j] += 0.24 * env * (
                    math.sin(2.0 * math.pi * 880.0 * lt) + 0.5 * math.sin(2.0 * math.pi * 1318.5 * lt)
                )

        # Master mix with soft-knee limiting (preserving original stems separately so mix is reversible)
        master_buf = [0.0] * total_frames
        for i in range(total_frames):
            fade = min(1.0, i / (0.15 * sample_rate)) * min(
                1.0, max(0.0, (total_frames - i) / (0.35 * sample_rate))
            )
            mixed = (melody_buf[i] * 0.85 + bass_buf[i] * 0.78 + sfx_buf[i] * 0.65) * fade
            master_buf[i] = math.tanh(mixed * 1.15) * 0.82

        stems_dir = outputs_dir / "audio_stems"
        melody_wav = stems_dir / "stem_melody.wav"
        bass_wav = stems_dir / "stem_bass.wav"
        sfx_wav = stems_dir / "stem_sfx.wav"
        master_wav = outputs_dir / "06_soundtrack_master.wav"

        _write_mono_wav(melody_wav, melody_buf, sample_rate)
        _write_mono_wav(bass_wav, bass_buf, sample_rate)
        _write_mono_wav(sfx_wav, sfx_buf, sample_rate)
        _write_mono_wav(master_wav, master_buf, sample_rate)

        analysis = analyze_wav_file(master_wav)
        return {
            "mood": mood,
            "bpm": bpm,
            "duration_seconds": dur,
            "note_count": len(notes),
            "midi_file": midi_path,
            "master_wav": master_wav,
            "stems": [melody_wav, bass_wav, sfx_wav],
            "reversible_stems": True,
            "analysis": analysis,
        }

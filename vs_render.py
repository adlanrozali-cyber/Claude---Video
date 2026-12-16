"""Enjin utama: video mentah -> video TikTok 9:16 (zoom, chip, sarikata, bar kemajuan, SFX, beat)."""
import json, math, os, re, subprocess, tempfile, shutil
import numpy as np
from vs_config import load_style, hex_to_rgb
import vs_sfx as sfx
import vs_overlays as overlays
from vs_analyze import scene_cuts


class RenderError(RuntimeError):
    pass


def _run(cmd, timeout=None):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RenderError("FFmpeg gagal:\n" + " ".join(cmd[:6]) + " ...\n" + r.stderr[-1500:])
    return r


def probe(path):
    r = _run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration",
              "-of", "json", path])
    j = json.loads(r.stdout)
    v = [s for s in j["streams"] if s["codec_type"] == "video"][0]
    return {"duration": float(j["format"]["duration"]), "width": v["width"], "height": v["height"],
            "has_audio": any(s["codec_type"] == "audio" for s in j["streams"])}


# ---------------------------------------------------------------- pemilihan babak
def auto_segments(video, style, target=60.0, win=5.5):
    """Pilih babak terbaik daripada video panjang: tenaga suara + banyak perubahan gambar. Asas sahaja."""
    info = probe(video)
    cuts = scene_cuts(video, style["scene_threshold"])
    sr = 8000
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-vn", "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"],
                       capture_output=True)
    a = np.frombuffer(r.stdout, dtype=np.int16).astype(np.float32) / 32768 if r.stdout else np.zeros(sr)
    n = int(info["duration"] // win)
    scores = []
    for i in range(n):
        seg = a[int(i * win * sr):int((i + 1) * win * sr)]
        rms = float(np.sqrt((seg ** 2).mean())) if len(seg) else 0
        nc = sum(1 for c in cuts if i * win <= c < (i + 1) * win)
        scores.append((rms, nc, i))
    if not scores:
        return [(0, min(info["duration"], target))]
    mr = max(s[0] for s in scores) or 1
    mc = max(s[1] for s in scores) or 1
    ranked = sorted(scores, key=lambda s: -(0.6 * s[0] / mr + 0.4 * s[1] / mc))
    need = max(1, int(target // win)); chosen = []
    for rms, nc, i in ranked:
        if all(abs(i - j) > 1 for j in chosen):
            chosen.append(i)
        if len(chosen) >= need:
            break
    return [(i * win, win) for i in sorted(chosen)]


def build_pieces(video, info, style, mode, segments=None, target=60.0, max_seconds=None, chunk=10.0):
    pieces = []
    if mode == "keep_all":
        total = min(info["duration"], max_seconds) if max_seconds else info["duration"]
        t = 0.0
        while t < total - 0.05:
            d = min(chunk, total - t)
            pieces.append({"src": t, "dur": d, "off": t, "zoom": "breath"})
            t += d
    else:
        segs = segments if (mode == "segments" and segments) else auto_segments(video, style, target)
        off = 0.0
        for k, (s, d) in enumerate(segs):
            d = min(d, info["duration"] - s)
            if max_seconds and off + d > max_seconds:
                d = max_seconds - off
            if d <= 0.2:
                break
            pieces.append({"src": float(s), "dur": float(d), "off": off, "zoom": "in" if k % 2 == 0 else "out"})
            off += d
    return pieces


def zoom_expr(style, piece, pulses):
    z = style["zoom"]; d = piece["dur"]; off = piece["off"]
    if piece["zoom"] == "in":
        return f"1+{z['ramp']}*t/{d:.3f}"
    if piece["zoom"] == "out":
        return f"1+{z['ramp']}-{z['ramp']}*t/{d:.3f}"
    e = f"{z['base']}+{z['amp']}*sin(2*PI*(t+{off:.3f})/{z['period']})"
    for p in pulses:
        if off - 1 < p < off + d:
            e += f"+{z['pulse']}*exp(-9*(t+{off:.3f}-{p:.3f}))*gt(t+{off:.3f},{p:.3f})"
    return e


# ---------------------------------------------------------------- sarikata -> kumpulan perkataan
def caption_groups(caps, style, pieces):
    """caps (masa pada video ASAL) -> senarai {start,end,words} pada garis masa OUTPUT."""
    g = max(1, style["caption"]["group"]); out = []
    for c in caps:
        if c.get("words"):
            toks = [(w["w"], w["s"], w["e"]) for w in c["words"] if w["w"]]
        else:
            words = c["text"].split()
            if not words:
                continue
            wts = [len(w) + 2 for w in words]; tot = sum(wts); t = c["start"]; toks = []
            for w, wt in zip(words, wts):
                dd = (c["end"] - c["start"]) * wt / tot
                toks.append((w, t, t + dd)); t += dd
        for i in range(0, len(toks), g):
            grp = toks[i:i + g]
            s, e = grp[0][1], grp[-1][2]
            mid = (s + e) / 2
            for p in pieces:
                if p["src"] <= mid < p["src"] + p["dur"]:
                    os_ = p["off"] + max(0, s - p["src"])
                    oe = p["off"] + min(p["dur"], e - p["src"])
                    if oe - os_ > 0.15:
                        out.append({"start": os_, "end": oe, "words": [x[0] for x in grp]})
                    break
    return out


def norm_chips(chips, pieces):
    """Terima [{start,end,text}] (garis masa output) atau ['teks', ...] (satu setiap babak)."""
    out = []
    for i, c in enumerate(chips or []):
        if isinstance(c, str):
            if i < len(pieces):
                p = pieces[i]
                out.append({"start": p["off"] + 0.15, "end": p["off"] + p["dur"] - 0.2, "text": c})
        else:
            out.append(c)
    return out


# ---------------------------------------------------------------- render
def render(video, out_path, style=None, chips=None, captions=None, mode="keep_all", segments=None,
           target=60.0, max_seconds=None, workdir=None, progress=None):
    style = style or load_style()
    W, H, FPS = style["width"], style["height"], style["fps"]
    info = probe(video)
    work = workdir or tempfile.mkdtemp(prefix="vstudio_")
    os.makedirs(work, exist_ok=True)
    say = progress or (lambda m: print(m, flush=True))

    pieces = build_pieces(video, info, style, mode, segments, target, max_seconds)
    if not pieces:
        raise RenderError("Tiada babak untuk dirender.")
    total = pieces[-1]["off"] + pieces[-1]["dur"]
    chips = norm_chips(chips, pieces)
    groups = caption_groups(captions, style, pieces) if (captions and style["caption"]["enabled"]) else []

    pulses = []
    if mode == "keep_all":
        pulses = [c for c in scene_cuts(video, style["scene_threshold"]) if c < total]

    # sprite PNG
    items = []
    for i, c in enumerate(chips):
        png = os.path.join(work, f"chip{i}.png"); size = overlays.make_chip(png, c["text"], style)
        items.append({"png": png, "s": c["start"], "e": c["end"], "x": style["chip"]["x"], "y": style["chip"]["y"],
                      "kind": "chip", "hl": "*" in c["text"] or any(h.lower() in c["text"].lower() for h in style["highlight_words"])})
    for i, g in enumerate(groups):
        png = os.path.join(work, f"cap{i}.png"); size = overlays.make_caption(png, g["words"], style)
        items.append({"png": png, "s": g["start"], "e": g["end"], "x": (W - size[0]) // 2, "y": style["caption"]["y"],
                      "kind": "cap", "hl": False})

    # video per babak
    ct, cb = style["crop_top"], style["crop_bottom"]
    vparts = []
    for pi, p in enumerate(pieces):
        say(f"Render babak {pi + 1}/{len(pieces)} ...")
        d, off = p["dur"], p["off"]
        pre = []
        if style["mirror"] == "flip":
            pre.append("hflip")
        if ct or cb:
            pre.append(f"crop=iw:trunc(ih*{1 - ct - cb:.4f}/2)*2:0:trunc(ih*{ct:.4f})")
        Z = zoom_expr(style, p, pulses)
        chain = ",".join(pre + [f"fps={FPS}",
                f"scale=w='trunc(iw*max({W}/iw,{H}/ih)*({Z})/2)*2':h=-2:eval=frame",
                f"crop={W}:{H}", "eq=contrast=1.06:saturation=1.12", "setsar=1"])
        fg = [f"[0:v]{chain}[b0]"]; last = "b0"; inputs = []; k = 0
        if style["progress_bar"]:
            # bar kemajuan: sumber warna + overlay (selamat untuk semua versi FFmpeg)
            acc = style["accent"].replace("#", "0x")
            k += 1
            inputs += ["-f", "lavfi", "-i", f"color=c={acc}:s={W}x8:r={FPS}:d={d:.3f}"]
            fg.append(f"[{last}][{k}:v]overlay=x='-{W}+{W}*(t+{off:.3f})/{total:.3f}':y=0:eof_action=pass:format=auto[b{k}]")
            last = f"b{k}"
        for it in items:
            if it["e"] <= off or it["s"] >= off + d:
                continue
            s = max(0.0, it["s"] - off); e = min(d, it["e"] - off)
            if e - s < 0.2:
                continue
            k += 1
            inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{d:.3f}", "-i", it["png"]]
            fg.append(f"[{k}:v]format=rgba,fade=in:st={s:.3f}:d=0.12:alpha=1,fade=out:st={max(s, e - 0.12):.3f}:d=0.12:alpha=1[o{k}]")
            if it["kind"] == "chip":
                xe = f"'{it['x']}-600*pow(max(0,1-(t-{s:.3f})/0.35),3)'"; ye = str(it["y"])
            else:
                xe = str(it["x"]); ye = f"'{it['y']}+40*pow(max(0,1-(t-{s:.3f})/0.14),2)'"
            fg.append(f"[{last}][o{k}]overlay=x={xe}:y={ye}:enable='between(t,{s:.3f},{e:.3f})':format=auto[b{k}]")
            last = f"b{k}"
        fg.append(f"[{last}]format=yuv420p[v]")
        fgp = os.path.join(work, f"fg{pi}.txt"); open(fgp, "w").write(";\n".join(fg))
        outp = os.path.join(work, f"p{pi}.mp4")
        _run(["ffmpeg", "-v", "error", "-y", "-ss", f"{p['src']:.3f}", "-t", f"{d:.3f}", "-i", video] + inputs +
             ["-filter_complex_script", fgp, "-map", "[v]", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", outp])
        vparts.append(outp)

    lst = os.path.join(work, "list.txt")
    open(lst, "w").write("".join(f"file '{os.path.abspath(v)}'\n" for v in vparts))
    vonly = os.path.join(work, "vonly.mp4")
    _run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", vonly])

    # ---- audio
    say("Menyediakan audio ...")
    voice_raw = os.path.join(work, "voice_raw.wav"); voice = os.path.join(work, "voice.wav")
    if info["has_audio"]:
        parts = []; labs = []
        for i, p in enumerate(pieces):
            parts.append(f"[0:a]atrim=start={p['src']:.3f}:duration={p['dur']:.3f},asetpts=PTS-STARTPTS,"
                         f"afade=t=in:d=0.04,afade=t=out:st={max(0, p['dur'] - 0.06):.3f}:d=0.06[a{i}]"); labs.append(f"[a{i}]")
        parts.append("".join(labs) + f"concat=n={len(pieces)}:v=0:a=1[out]")
        gp = os.path.join(work, "vg.txt"); open(gp, "w").write(";\n".join(parts))
        _run(["ffmpeg", "-v", "error", "-y", "-i", video, "-filter_complex_script", gp, "-map", "[out]", "-ar", "44100", "-ac", "2", voice_raw])
        _run(["ffmpeg", "-v", "error", "-y", "-i", voice_raw, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", voice])
    else:
        _run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", f"{total:.2f}", voice])

    lib = sfx.build_library(os.path.join(work, "sfx"))
    ev = []
    if style["sfx"]["enabled"]:
        v = style["sfx"]["volume"]
        ev.append(("boom", 0.0, 0.7 * v))
        cut_times = [p["off"] for p in pieces[1:]] if mode != "keep_all" else [c for c in pulses if c > 0.5]
        last_t = -9
        for t in cut_times:
            if t - last_t < 1.0:
                continue
            ev += [("whoosh", max(0, t - 0.12), 0.7 * v), ("boom", t, 0.35 * v)]; last_t = t
        for it in items:
            if it["kind"] == "chip":
                ev.append(("pop", it["s"] + 0.15, 0.6 * v))
                if it["hl"]:
                    ev.append(("sparkle", it["s"] + 0.3, 0.45 * v))
            elif style["sfx"]["tick_on_caption"]:
                ev.append(("tick", it["s"], 0.5 * v))
        if chips:
            ev.append(("riser", max(0, chips[-1]["start"] - 0.9), 0.5 * v))
    names = sorted(set(e[0] for e in ev))
    inp = ["-i", voice]; fc = ["[0:a]asplit=2[voice][vsc]"]; idx = 1; labs = []
    if style["beat"]["enabled"]:
        beat = os.path.join(work, "beat.wav"); sfx.build_beat(beat, total, style["beat"]["bpm"])
        inp += ["-i", beat]; idx += 1
        fc += [f"[1:a]volume={style['beat']['volume']}[mus]", "[mus][vsc]sidechaincompress=threshold=0.03:ratio=10:attack=15:release=350[duck]"]
        labs.append("[duck]")
    else:
        fc.append("[vsc]anullsink")
    nidx = {}
    for n in names:
        inp += ["-i", lib[n]]; nidx[n] = idx; idx += 1
    for n in names:
        c = sum(1 for e in ev if e[0] == n)
        fc.append(f"[{nidx[n]}:a]asplit={c}" + "".join(f"[{n}{j}]" for j in range(c)) if c > 1 else f"[{nidx[n]}:a]anull[{n}0]")
    cn = {}
    for n, t, vol in ev:
        j = cn.get(n, 0); cn[n] = j + 1; ms = int(t * 1000)
        fc.append(f"[{n}{j}]volume={vol:.3f},adelay={ms}|{ms}[e{len(labs)}]"); labs.append(f"[e{len(labs)}]")
    fc.append("[voice]" + "".join(labs) + f"amix=inputs={1 + len(labs)}:duration=longest:normalize=0,alimiter=limit=0.95,loudnorm=I=-14:TP=-1.5:LRA=11[aout]")
    gp = os.path.join(work, "afg.txt"); open(gp, "w").write(";\n".join(fc))
    mix = os.path.join(work, "mix.m4a")
    _run(["ffmpeg", "-v", "error", "-y"] + inp + ["-filter_complex_script", gp, "-map", "[aout]", "-t", f"{total:.3f}",
                                              "-c:a", "aac", "-b:a", "192k", mix])
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    _run(["ffmpeg", "-v", "error", "-y", "-i", vonly, "-i", mix, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "copy",
          "-t", f"{total:.3f}", "-movflags", "+faststart", out_path])
    say(f"Siap: {out_path} ({total:.1f}s)")
    return {"output": out_path, "duration": total, "pieces": len(pieces), "workdir": work}

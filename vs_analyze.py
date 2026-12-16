"""Analisis video rujukan -> profil GAYA (rentak potongan, warna aksen, kedudukan teks, kelantangan).
Hanya meniru gaya/rentak. Tidak menyalin klip, footage atau teks daripada video rujukan."""
import json, re, subprocess, os, tempfile
import numpy as np
from PIL import Image

def _probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", path],
                       capture_output=True, text=True)
    return float(r.stdout.strip() or 0)

def scene_cuts(path, thr=0.3):
    r = subprocess.run(["ffmpeg", "-v", "info", "-i", path, "-vf", f"select='gt(scene,{thr})',showinfo", "-an", "-f", "null", "-"],
                       capture_output=True, text=True)
    ts = [float(x) for x in re.findall(r"pts_time:([0-9.]+)", r.stderr)]
    out = []
    for t in ts:
        if not out or t - out[-1] > 0.6:
            out.append(t)
    return out

def loudness(path):
    r = subprocess.run(["ffmpeg", "-v", "info", "-i", path, "-af", "volumedetect", "-vn", "-f", "null", "-"], capture_output=True, text=True)
    m = re.search(r"mean_volume: (-?[0-9.]+) dB", r.stderr)
    return float(m.group(1)) if m else None

def _dominant_accent(frames):
    """Cari warna terang & tepu yang paling kerap (biasanya warna highlight teks)."""
    bucket = {}
    for im in frames:
        a = np.asarray(im.convert("HSV")).reshape(-1, 3)
        mask = (a[:, 1] > 150) & (a[:, 2] > 200)
        rgb = np.asarray(im.convert("RGB")).reshape(-1, 3)[mask]
        for px in rgb[::7]:
            k = tuple((px // 40) * 40 + 20)
            bucket[k] = bucket.get(k, 0) + 1
    if not bucket:
        return "#FFD60A"
    k = max(bucket, key=bucket.get)
    return "#%02X%02X%02X" % tuple(int(x) for x in k)

def _text_zone(frames):
    """Anggar di mana teks berada: atas / tengah / bawah, ikut tenaga tepi (edge) per baris."""
    rows = np.zeros(3)
    for im in frames:
        g = np.asarray(im.convert("L"), dtype=float)
        gy = np.abs(np.diff(g, axis=0)); h = gy.shape[0]
        for i in range(3):
            rows[i] += gy[i * h // 3:(i + 1) * h // 3].mean()
    return ["atas", "tengah", "bawah"][int(rows.argmax())]

def analyze(path, out_json=None):
    dur = _probe(path)
    cuts = scene_cuts(path)
    tmp = tempfile.mkdtemp()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-vf", "fps=1/3,scale=270:-1", os.path.join(tmp, "f%03d.jpg")])
    frames = [Image.open(os.path.join(tmp, f)) for f in sorted(os.listdir(tmp))[:40]]
    avg_shot = dur / (len(cuts) + 1) if dur else 0
    pace = "laju" if avg_shot < 2.5 else ("sederhana" if avg_shot < 5 else "perlahan")
    prof = {
        "name": "dari_rujukan_" + os.path.splitext(os.path.basename(path))[0][:20],
        "accent": _dominant_accent(frames) if frames else "#FFD60A",
        "zoom": {"mode": "breath", "base": 1.05, "amp": 0.05 if pace != "perlahan" else 0.03,
                 "period": 8.0 if pace == "perlahan" else 5.0 if pace == "sederhana" else 3.5,
                 "pulse": 0.06 if pace == "laju" else 0.045},
        "scene_threshold": 0.25 if pace == "laju" else 0.30,
        "beat": {"enabled": True, "bpm": 120 if pace == "laju" else 96 if pace == "sederhana" else 80, "volume": 0.5},
        "_analisis": {"tempoh_saat": round(dur, 1), "bilangan_potongan": len(cuts), "purata_shot_saat": round(avg_shot, 2),
                      "rentak": pace, "zon_teks_dominan": _text_zone(frames) if frames else None,
                      "min_kelantangan_dB": loudness(path)},
    }
    zone = prof["_analisis"]["zon_teks_dominan"]
    if zone == "atas":
        prof["caption"] = {"y": 300}
    elif zone == "tengah":
        prof["caption"] = {"y": 900}
    if out_json:
        os.makedirs(os.path.dirname(out_json) or ".", exist_ok=True)
        json.dump(prof, open(out_json, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    return prof

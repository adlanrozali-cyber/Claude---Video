"""Cipta bunyi sendiri (bebas hak cipta) guna FFmpeg. Tiada fail audio luar diperlukan."""
import os, subprocess

def _gen(expr, dur, path, af=None):
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"aevalsrc='{expr}':d={dur}:s=44100"]
    if af:
        cmd += ["-af", af]
    subprocess.run(cmd + [path], check=True)

def build_library(folder):
    os.makedirs(folder, exist_ok=True)
    p = lambda n: os.path.join(folder, n + ".wav")
    if os.path.exists(p("boom")):
        return {n: p(n) for n in ("whoosh", "boom", "pop", "sparkle", "riser", "tick")}
    _gen("(random(0)*2-1)*0.5*sin(PI*t/0.5)^2+0.25*sin(2*PI*(300*t+3400*t*t))*sin(PI*t/0.5)", 0.5, p("whoosh"), "highpass=f=400,lowpass=f=9000,volume=1.4")
    _gen("sin(2*PI*58*t)*exp(-7*t)*0.9+0.5*(random(0)*2-1)*exp(-35*t)", 0.6, p("boom"), "lowpass=f=900,volume=1.5")
    _gen("sin(2*PI*(500+1400*t)*t)*exp(-28*t)", 0.25, p("pop"), "volume=0.9")
    _gen("(sin(2*PI*1568*t)+0.7*sin(2*PI*2093*t)*gt(t,0.07)+0.5*sin(2*PI*2637*t)*gt(t,0.14))*exp(-6*t)*0.35", 0.9, p("sparkle"))
    _gen("(random(0)*2-1)*(t/0.7)^2*0.6", 0.7, p("riser"), "highpass=f=1200,lowpass=f=8000,volume=0.9")
    _gen("sin(2*PI*2200*t)*exp(-90*t)", 0.1, p("tick"), "volume=0.6")
    return {n: p(n) for n in ("whoosh", "boom", "pop", "sparkle", "riser", "tick")}

def build_beat(path, seconds, bpm=96):
    b = 60.0 / bpm
    expr = (f"0.55*sin(2*PI*(48+110*exp(-mod(t,{b})*28))*mod(t,{b}))*exp(-mod(t,{b})*8)"
            f"+0.16*(random(1)*2-1)*exp(-mod(t+{b/2},{b})*55)"
            f"+0.05*(sin(2*PI*220*t)+sin(2*PI*277.2*t)+sin(2*PI*329.6*t))")
    _gen(expr, seconds + 1, path, "lowpass=f=9000")

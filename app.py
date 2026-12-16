"""Video Studio - antara muka web (Streamlit). Direka untuk digunakan dari telefon."""
import importlib.util, os, shutil, tempfile
import streamlit as st

from vs_config import load_style, BUILTIN_PROFILES
from vs_render import render, RenderError
from vs_transcribe import parse_srt, transcribe
from vs_analyze import analyze
from vs_checker import check_texts
from vs_ideas import suggest_chips

HAS_WHISPER = importlib.util.find_spec("faster_whisper") is not None

st.set_page_config(page_title="Video Studio", page_icon="🎬")
st.title("🎬 Video Studio")
ss = st.session_state
ss.setdefault("profiles", dict(BUILTIN_PROFILES))
ss.setdefault("result", None)
ss.setdefault("ideas", "")

tab1, tab2 = st.tabs(["Buat video", "Tiru gaya rujukan"])


def save_upload(f, folder):
    path = os.path.join(folder, os.path.basename(f.name))
    with open(path, "wb") as out:
        out.write(f.getbuffer())
    return path


# ------------------------------------------------------------ tab 2: tiru gaya
with tab2:
    st.write("Muat naik video rujukan. Sistem hanya meniru **gaya** (rentak potongan, warna aksen, "
             "kedudukan teks), bukan menyalin klip atau teks.")
    ref = st.file_uploader("Video rujukan", type=["mp4", "mov"], key="ref")
    if ref and st.button("Analisis gaya"):
        work = tempfile.mkdtemp()
        try:
            with st.spinner("Menganalisis ..."):
                prof = analyze(save_upload(ref, work), None)
            name = "rujukan_" + os.path.splitext(os.path.basename(ref.name))[0][:15]
            ss.profiles[name] = prof
            st.json(prof)
            st.success(f"Disimpan sebagai '{name}'. Pilih di tab 'Buat video'. "
                       "(Profil hilang bila app tidur / dimulakan semula.)")
        except Exception as e:
            st.error(f"Gagal analisis: {e}")
        finally:
            shutil.rmtree(work, ignore_errors=True)

# ------------------------------------------------------------ tab 1: buat video
with tab1:
    up = st.file_uploader("Video mentah", type=["mp4", "mov", "m4v"])
    prof_name = st.selectbox("Gaya", list(ss.profiles.keys()))
    mode = st.selectbox("Mod", ["keep_all", "auto", "segments"],
                        help="keep_all = tiada potongan | auto = pilih sorotan | segments = babak manual")
    c1, c2 = st.columns(2)
    flip = c1.checkbox("Putar cermin (tulisan boleh dibaca)", value=False)
    preview = c2.number_input("Pratonton (saat, 0 = penuh)", 0, 600, 12,
                              help="Cuba 12 saat dulu supaya cepat. Tukar ke 0 untuk video penuh.")
    segs_txt = st.text_input("Babak manual, cth 3.5-9, 25-30.5") if mode == "segments" else ""
    target = st.number_input("Sasaran panjang (saat)", 20, 180, 60) if mode == "auto" else 60

    chips_txt = st.text_area(
        "Chip (satu setiap baris). Guna *bintang* untuk highlight kuning.\n"
        "Mod keep_all: `0.3-3.6 | STOP SCROLL`. Mod lain: ayat sahaja, satu setiap babak.",
        height=140)

    with st.expander("Cadangan ayat (pilihan)"):
        prod = st.text_input("Produk", "baju bersulam")
        if st.button("Cadangkan ayat"):
            ss.ideas = "\n".join(suggest_chips(prod or "baju"))
        if ss.ideas:
            st.code(ss.ideas, language=None)
        st.caption("Tanpa ANTHROPIC_API_KEY, templat tetap digunakan (percuma).")

    srt = st.file_uploader("Sarikata .srt (pilihan)", type=["srt"])
    if HAS_WHISPER:
        auto_tr = st.checkbox("Transkrip suara automatik (percuma, agak perlahan)")
    else:
        auto_tr = False
        st.caption("Transkrip suara automatik belum dipasang. Guna fail .srt, atau lihat README untuk aktifkan.")

    if st.button("Hasilkan video", type="primary", disabled=up is None):
        ss.result = None
        work = tempfile.mkdtemp()
        try:
            vp = save_upload(up, work)
            style = load_style(ss.profiles[prof_name], {"mirror": "flip"} if flip else {})

            chips = []
            for line in chips_txt.splitlines():
                line = line.strip()
                if not line:
                    continue
                if "|" in line:
                    a, t = line.split("|", 1)
                    try:
                        s, e = a.strip().split("-")
                        chips.append({"start": float(s), "end": float(e), "text": t.strip()})
                        continue
                    except ValueError:
                        pass
                chips.append(line)

            caps = None
            if srt:
                caps = parse_srt(save_upload(srt, work))
            elif auto_tr:
                with st.spinner("Transkrip suara ..."):
                    caps = transcribe(vp, "ms")

            texts = [c if isinstance(c, str) else c["text"] for c in chips] + [c["text"] for c in (caps or [])]
            for t, m in check_texts(texts):
                st.warning(f"{t!r}: {m}")

            segs = None
            if mode == "segments" and segs_txt.strip():
                segs = []
                for x in segs_txt.split(","):
                    a, b = x.strip().split("-")
                    segs.append((float(a), float(b) - float(a)))

            out = os.path.join(work, "output.mp4")
            with st.spinner("Merender ... (jangan tutup / kunci skrin, video panjang ambil masa)"):
                render(vp, out, style, chips, caps, mode, segs, target, preview or None,
                       workdir=os.path.join(work, "tmp"), progress=st.write)
            with open(out, "rb") as f:
                ss.result = f.read()
        except RenderError as e:
            st.error(str(e))
        except Exception as e:
            st.error(f"Ralat: {e}")
        finally:
            shutil.rmtree(work, ignore_errors=True)

    if ss.result:
        st.video(ss.result)
        st.download_button("Muat turun", ss.result, "video_tiktok.mp4", mime="video/mp4")

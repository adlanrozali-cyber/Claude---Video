"""Semak ayat (chip/sarikata) untuk frasa yang selalu ditanda oleh TikTok Shop. Ini panduan awal, bukan jaminan."""
import re

RULES = [
    (r"\bno\.?\s*1\b|\bnombor\s*satu\b(?!\s*,?\s*bang)|paling\s+(murah|laris|best)|terbaik\s+di", "Claim 'terbaik/nombor 1/paling murah' perlu bukti."),
    (r"\b(original|ori|tulen|authentic|100%\s*ori)\b", "Claim 'original/tulen' hanya jika awak ada bukti atau kebenaran jenama."),
    (r"stok\s+(nak\s+)?habis|terhad|\b\d+\s*helai\s*(saja|je|sahaja)\b|siapa\s+lambat|last\s+stock", "Urgensi/kekurangan palsu boleh ditanda. Guna hanya jika benar."),
    (r"\b\d+\+?\s*(lebih\s*)?(dah\s*)?(terjual|dijual|jual)\b|dah\s+jual", "Angka jualan mesti benar dan boleh dibuktikan."),
    (r"100%|jamin|guarantee|pasti\s+(putih|kurus|sembuh)", "Elak jaminan mutlak."),
    (r"viral|trending\s+no", "Elak claim 'viral' yang tak boleh disahkan."),
    (r"wa\.me|whatsapp|\bwsp\b|\bwts\b|t\.me|telegram|\b01\d[- ]?\d{7,8}\b|bit\.ly|link\s+di\s+bio", "Elak hubungi pembeli di luar TikTok / pautan luar."),
    (r"\b(nike|adidas|puma|gucci|palace|stussy|st[uü]ssy|carhartt|mlb|yankees|monster|mercedes|petronas|supreme)\b", "Nama jenama: pastikan produk tulen atau awak dibenarkan jual (risiko barang tiruan)."),
]

def check_texts(texts):
    """texts: senarai string. Pulangkan senarai (teks, amaran)."""
    out = []
    for t in texts:
        for pat, msg in RULES:
            if re.search(pat, t, re.I):
                out.append((t, msg))
    return out

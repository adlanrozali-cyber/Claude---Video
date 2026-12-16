"""PILIHAN: minta Claude cadangkan ayat chip (hook) yang menarik. Perlu ANTHROPIC_API_KEY.
Tanpa kunci, guna templat tetap. Ayat sentiasa disemak oleh checker sebelum digunakan."""
import os, json

TEMPLATES = ["STOP SCROLL  ·  TENGOK DETAIL NI", "{warna} · TENGOK DETAIL", "PILIH WARNA FAVORIT KORANG",
             "DEPAN *SULAM*, BELAKANG LAIN", "KOMEN SAIZ & WARNA"]

def suggest_chips(product_desc, n=6, model="claude-sonnet-5-5"):
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return TEMPLATES[:n]
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=key)
        msg = client.messages.create(
            model=model, max_tokens=500,
            messages=[{"role": "user", "content":
                f"Tulis {n} ayat pendek (maks 5 perkataan, Bahasa Malaysia santai) untuk tag video TikTok jualan baju. "
                f"Produk: {product_desc}. Jangan guna claim 'original', 'no.1', 'stok terhad', nombor jualan atau nama jenama. "
                f"Letak *bintang* sekeliling perkataan penting. Pulangkan JSON array sahaja."}])
        txt = "".join(b.text for b in msg.content if b.type == "text")
        return json.loads(txt[txt.index("["):txt.rindex("]") + 1])
    except Exception as e:  # jatuh balik kepada templat
        print("Cadangan AI gagal, guna templat:", e)
        return TEMPLATES[:n]

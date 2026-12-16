# Video Studio (versi web, guna dari telefon)

Hasilkan video TikTok 9:16 (zoom, chip ayat, sarikata, SFX, beat) terus dari browser.

## Pasang dari iPhone (sekali sahaja)
1. Daftar akaun percuma di github.com. Buat repository baru (boleh Private).
2. Add file > Upload files, pilih SEMUA fail dalam zip ini, kemudian Commit.
3. Pergi share.streamlit.io, log masuk dengan GitHub, New app. Pilih repo, branch main, Main file path: app.py. Deploy.
4. Bila siap, buka link app di Safari > Share > Add to Home Screen.

## Fon (pilihan)
Letak Poppins-Bold.ttf dan Poppins-Medium.ttf (Google Fonts) di tempat yang sama dengan app.py untuk rupa teks yang sama seperti video contoh. Tanpa itu, DejaVu digunakan.

## Transkrip suara automatik (pilihan)
Edit requirements.txt di GitHub, tambah satu baris: faster-whisper
App akan build semula dan kotak "Transkrip suara automatik" muncul. Kalau build gagal, buang baris itu.

## Cadangan ayat AI (pilihan, berbayar kecil)
Di Streamlit: App > Settings > Secrets, tulis: ANTHROPIC_API_KEY = "kunci-awak"

## Nota
- Free tier ada had CPU/RAM. Cuba Pratonton 12 saat dahulu.
- App tidur selepas lama tidak digunakan. Buka link semula untuk bangunkan.
- Awak bertanggungjawab atas claim dalam ayat dan hak ke atas rakaman.

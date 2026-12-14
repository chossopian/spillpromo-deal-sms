# LOG — SpillPromo Linq SMS (Project 3)

## 2026-12-13 ~00:00 WIB — v1 selesai dibangun (belum deploy)

Scaffold di `~/workspace/shipmas-linq-sms/`, ditulis dari nol kecuali
`search_engine.py`, `parse.py`, `fetch_snapshot.py` (disalin verbatim
dari proyek 2 — satu engine, tiga pintu) dan `data/deals.json`
(snapshot 50 deal, 12 Des 2026 23:30 WIB).

### Yang diverifikasi dari dokumentasi resmi Linq (12 Des 2026)

- Quickstart: `POST /v3/messages` (`to` + `message.parts`, tanpa
  `from`), `POST /v3/chats/{chat_id}/messages` (`parts`), dan
  `POST /v3/webhook-subscriptions` (`target_url` +
  `subscribed_events`, pin `?version=2026-02-03`).
  Sumber: https://docs.linqapp.com/channel/imessage/getting-started/quickstart/
- Envelope webhook 2026-02-03 + contoh payload `message.received`
  (`data.chat.id`, `data.chat.health_status.status`,
  `data.sender_handle.handle`, `data.parts[].value`).
  Sumber: https://docs.linqapp.com/channel/imessage/guides/webhooks/events/
- Aturan opt-out: keyword STOP/UNSUBSCRIBE/OPTOUT/CANCEL/END/QUIT
  (whole message, case-sensitive, kecuali OPT OUT yang fleksibel),
  403 code 2024, konfirmasi sekali dengan `override_optout=true`,
  `health_status` OPTED_OUT dibersihkan saat penerima membalas lagi.
  Sumber: audit prompt di halaman quickstart yang sama.
- Basis kode: `https://api.linqapp.com/api/partner/v3`.

### Bug yang ketemu dan diperbaiki saat tes

1. **Double `/v3` di URL API** — klien awal memakai path
   `/v3/chats/...` padahal base URL sudah berakhir `/v3`, jadi
   URL jadinya `.../v3/v3/chats/...`. Ketahuan dari smoke test
   (stub mencatat path lengkap). Diperbaiki: path jadi
   `/chats/...`, `/messages`, `/webhook-subscriptions`. Smoke test
   sekarang meng-assert path persisnya.
2. **Smoke test `ROOT` salah** — `ROOT` mengarah ke folder
   `tests/` sehingga `server.py` tidak ketemu (exit 2).
   Diperbaiki ke parent folder.
3. **Parser budget "Rp200.000"** — sudah diperbaiki di proyek 2
   (prefix "Rp" dikenali sebagai penanda budget); dipakai ulang
   di sini tanpa perubahan.

### Hasil tes (semua lolos, diverifikasi)

- Unit: `python3 -m unittest discover -s tests` → **48/48 OK**
  (sms_format 10, optout 10, handler 16, webhook_auth 6,
  contacts 6).
- Smoke end-to-end: `python3 tests/smoke_test.py` → **SMOKE OK**
  (server asli + stub API Linq di localhost; webhook
  `message.received` sunscreen → 2 send tercatat stub: pesan 1
  tanpa link, pesan 2 berisi 4 link; header auth terkirim;
  contacts=1).
- Grep kunci: tidak ada nilai kunci di file mana pun
  (`LINQ_API_KEY` hanya muncul sebagai nama env var).

### Yang belum dites (butuh Cos + sandbox, lihat README)

- Daftar sandbox di dashboard.linqapp.com/sandbox-signup (API key
  + nomor) — TIDAK dilakukan di sini; itu Cos yang lakukan, 13 Des.
- Deploy Dokploy + subscribe webhook + tes SMS live (iPhone dan
  Android Indonesia, hari pertama).
- Bentuk exact snippet "Copy snippet" tidak ada di proyek ini
  (itu milik proyek 2, Fetch.ai). Proyek Linq tidak memakai
  MS_INGEST_KEY.
- Verifikasi signature webhook mengikuti konvensi Standard
  Webhooks (Svix-style); belum diuji terhadap pengiriman Linq
  beneran (butuh secret dari dashboard).

### Keputusan desain

- Stdlib Python saja, tanpa framework — deploy Dokploy cukup
  `python:3.12-slim`, tidak ada instalasi dependensi.
- Store kontak JSON lokal (cukup buat hackathon; produksi pakai DB).
- Parser aturan Bahasa Indonesia (bukan LLM): deterministik, tidak
  butuh API key buat jalan/dites.
- Pesan pertama tanpa link diterapkan sebagai assert di kode +
  test, bukan sebagai catatan.

## 2026-12-14 14:11 WIB — sandbox terdaftar, menunggu aktivasi via SMS
- Signup sandbox di dashboard.linqapp.com/sandbox-signup selesai sampai langkah 4/4. Email katakbontol3@gmail.com terverifikasi (kode 860016 dari Cos), akun "Muhamad Sopian".
- Nomor sandbox US: +1 (415) 294-6405. Langkah aktivasi: kirim SMS "Activate" ke nomor itu dari HP Cos (idealnya nomor terdaftar +6281287000344).
- API key belum terlihat — Developer Settings baru muncul setelah aktivasi. Menunggu Cos mengirim SMS aktivasi.

## 2026-12-14 14:18 WIB — sandbox AKTIF
- Pendaftaran selesai via browser (cloud 2): akun Muhamad Sopian, katakbontol3@gmail.com, member sejak Des 2026. Email terverifikasi kode 860016. Tidak ada password yang diminta, tidak ada CAPTCHA.
- Nomor sandbox US: +1 (415) 294-6405 ("Your Linq virtual number"). Status aktif, "Sandbox mode — 8 days left · Dec 22" (hidup sampai 22 Des 2026).
- Token API "SpillPromo Deal SMS" terdaftar, exp 13 Jan 2027, status "Never used". PENTING: nilai token hanya ditampilkan sekali saat dibuat, dan browser menutup dialognya tanpa menyalin nilainya — nilai token TIDAK tersimpan di mana pun. Untuk mendapatkannya, rotate token di dashboard (API Tokens), nilai baru tampil sekali. Cos yang rotate + simpan nilainya (ke env Dokploy LINQ_API_KEY, atau via Secure Vault untuk subscribe webhook).
- Deploy key GitHub disiapkan: /home/hatch/.ssh/id_ed25519_linq_sms (publik di bawah). Repo GitHub baru masih harus dibuat Cos (akses GitHub Muse hanya repo spillpromo).

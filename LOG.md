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

## 2026-12-14 14:32 WIB — repo dibuat + kode ter-push
- Repo chossopian/spillpromo-deal-sms dibuat Cos. Deploy key (muse-linq-sms) terverifikasi write access.
- Commit 99804e8 (root): v1, 28 files, push master OK. Secret scan sebelum push: bersih, satu-satunya hit placeholder test LINQ_API_KEY=<redacted>.
- Berikutnya (Cos): rotate token di dashboard Linq untuk dapat nilai LINQ_API_KEY, lalu Dokploy deploy (Compose, repo ini, port 80, env LINQ_API_KEY, domain sms.spillpromo.id, grey-cloud dulu) → cek /healthz. Setelah itu subscribe webhook + SMS test.

## 2026-12-14 14:41 WIB — DEPLOY LIVE, terverifikasi
- Dokploy deploy selesai oleh Cos. GET https://sms.spillpromo.id/ → 200 (service spillpromo-linq-sms, v1, 50 snapshot deals, contacts 0/100). GET /healthz → 200 {"ok": true}.
- Catatan: webhook_signature_verification=false (LINQ_WEBHOOK_SECRET belum di-set di Dokploy; verifikasi signature mati sampai secret diisi — bukan blocker untuk subscribe webhook).
- Berikutnya: subscribe webhook POST /v3/webhook-subscriptions ke https://sms.spillpromo.id/webhook/linq via scripts/subscribe_webhook.py — butuh LINQ_API_KEY, diminta via Secure Vault (konektor custom.linq, Bearer, api.linqapp.com).

## 2026-12-14 14:42 WIB — WEBHOOK TERDAFTAR
- Linq tersambung (konektor custom.linq, Bearer API key di Secure Vault). Helper di ~/workspace/custom-connectors/custom.linq/bin/ (subscribe_webhook.py + list_subscriptions.py), doc CONNECTOR.md lengkap.
- POST /v3/webhook-subscriptions OK: id 45ad6228-08ad-47d4-9412-bfc2cb495b2c, active, target https://sms.spillpromo.id/webhook/linq?version=2026-02-03, events message.received + message.failed. Diverifikasi via GET list (2 subscriptions; satunya milik Linq sendiri, sandbox-welcome chat.created).
- Signing secret diterbitkan saat pembuatan subscription dan TIDAK disimpan di mana pun (tidak di file, log, atau chat). Verifikasi signature tetap mati (LINQ_WEBHOOK_SECRET belum di-set) — webhook tetap jalan. Kalau mau dihidupkan nanti, jalurnya hapus + buat ulang subscription lalu salin secret-nya ke env Dokploy saat pembuatan.
- Berikutnya: live SMS test dari HP Cos ke +1 (415) 294-6405, lalu buat Project 3 di app Shipmas + ship v1.

## 2026-12-14 14:50 WIB — ROOT CAUSE + FIX, balasan terkirim manual
- Log container: webhook 07:46:21Z -> search_first_failed. API key BUKAN penyebab: tidak ada warning "LINQ_API_KEY is not set" saat startup, key di env sudah terisi.
- Penyebab asli: bentuk body kirim salah. linq_client.send_to_chat mengirim {"parts": [...]} top-level; live API menolak dengan HTTP 400 code 1005 ("at least one message part is required"). Bentuk yang benar {"message": {"parts": [...]}} — terverifikasi live: wrapped -> 202, bare -> 400. Contoh quickstart langkah 4 menunjukkan top-level parts (menyesatkan); smoke stub lokal menerima bentuk salah, jadi 48/48 + smoke lolos padahal salah.
- Balasan manual terkirim dengan bentuk benar via konektor custom.linq (key vault): pesan 1 (4 deal sunscreen, tanpa link) 14:50:30 WIB + pesan 2 (4 link /go) 14:50:36 WIB, keduanya status "sent" di Linq. Isi pesan dibuat dari modul service sendiri (parse+search+sms_format), identik dengan yang seharusnya dikirim service.
- Fix: commit 6991c4d (linq_client.py + smoke stub assert wrapper message), push OK. Tests 48/48, smoke OK. Helper konektor send_message.py diperbaiki juga; CONNECTOR.md dilengkapi operasi Send message terverifikasi.
- Berikutnya (Cos): redeploy di Dokploy (ambil commit terbaru), lalu tes ulang SMS baru. Chat yang sama sudah tidak "new" lagi (links_allowed), jadi tes ulang akan memakai jalur single-message-with-links.

## 2026-12-14 14:52 WIB — RETEST LOLOS, fix terverifikasi live
- Cos redeploy di Dokploy (ambil commit 6991c4d) lalu kirim SMS ulang "cari sunscreen budget 200 ribu" 14:52:33 WIB.
- Service membalas OTOMATIS: pesan 1 (4 deal sunscreen, tanpa link) 14:52:35 WIB + pesan 2 (4 link /go) 14:52:36 WIB, keduanya status "sent" di Linq. Jeda ~2 detik dari inbound — webhook end-to-end jalan, bukan kiriman manual.
- Status Project 3: deploy live + webhook aktif + SMS test LOLOS. Berikutnya: buat Project 3 di app Shipmas (Linq Main, teks di PROJECT3_TEXT.md) → ship v1 → feedback; tanya tim Linq di Discord soal perpanjangan nomor untuk judging 21–23 Des (nomor hidup sampai 22 Des).

## 2026-12-14 15:00 WIB — Balasan TIDAK PERNAH sampai ke HP Cos (delivery, bukan service)
- Screenshot HP Cos 14:59: 6x kirim "cari sunscreen budget 200 ribu" (14:45 terkirim, 2x gagal kirim, 14:53 gagal, 14:55 gagal, 14:57 terkirim, 14:58 "Diterima"), NOL balasan masuk.
- Cek API Linq 15:00: chat tidak berubah sejak 14:57 — hanya 2 inbound (14:46:20, 14:52:33). Upaya 14:57/14:58 tidak pernah sampai ke Linq. Keempat balasan outbound (2 manual 14:50 + 2 service 14:52) status "sent", delivered_at null. Bahkan pesan "Activated" Linq sendiri dari 14:15 (45 menit lalu) juga masih "sent", tidak pernah delivered.
- Kesimpulan: service jalan (webhook masuk, balas 2 detik, Linq terima kirim). Yang putus adalah jalur SMS internasional US-ID ke nomor Cos (+6289632230344): kedua arah tidak stabil. Ini di luar service.
- Koreksi pesan ke Cos: status "terkirim" di Linq = terkirim dari sisi Linq, BUKAN sampai di HP. Perlu dikoreksi.
- Langkah berikut: tanya tim Linq di Discord soal pengiriman SMS ke Indonesia (+62) + perpanjangan nomor untuk judging 21-23 Des. Untuk demo/submission, bukti utama adalah tampilan chat/API Linq, bukan HP Cos (juri kemungkinan US, jalur US-US normal).

## 2026-12-14 15:04 WIB — Project 3 dibuat + v1 SHIPPED di app Shipmas
- Project "SpillPromo Deal SMS" dibuat (Main: Linq "One Text Away", tanpa Power-Up). Form app berbeda dari perkiraan: langkah create hanya minta Project name + "What does it do?" (satu kalimat); panel Ship v1 hanya minta Public demo URL + "What did you build?" (max 200 karakter). Tidak ada kolom Who/problem/What changed/Why better.
- Pemetaan (diputuskan Wowo dari teks yang sudah disetujui Cos): What does it do? = gabungan who + problem; What did you build? = teks v1 dengan "the Linq number" diganti nomor asli +1 (415) 294-6405 (125 karakter).
- v1 ter-ship, terverifikasi "v1 shipped! / FIRST SHIP", demo URL https://sms.spillpromo.id/ (dibuka, live, JSON service, contacts 1). Tester task tersimpan: "Text the Linq number: ask for sunscreen under Rp200.000 and check the deals and links."
- Status feedback P3: Given 2/2, Received 0/2, Linked 0/1, inbox kosong. Teks "Why is it better" tidak terpakai (tidak ada kolomnya).
- Sisa: tunggu feedback masuk + link; tanya Linq di Discord soal perpanjangan nomor + pengiriman ke Indonesia.

## 2026-12-14 15:29 WIB — Pesan ke #help-linq TERKIRIM
- Login Alook (katakbontol3@gmail.com, display "Katak Bontol") via email sign-in + kode sekali pakai dari Cos. Pesan terkirim sebagai satu pesan utuh di channel #help-linq, terverifikasi tampil di layar jam 15:29 WIB. Channel: https://alook.ai/c/channels/1Str_0j3xgfKg4p6j-fH6/KfBOd04WfDc4OCc6T9fdC
- Isi: (1) nomor sandbox +1 (415) 294-6405 habis 22 Des vs judging 21-23 Des, event sandbox sampai 1 Jan PT — minta perpanjangan nomor sekarang atau klaim nomor event; (2) SMS ke Indonesia +62 tidak sampai + inbound flaky.
- Menunggu jawaban tim Linq. JANGAN ubah nomor / re-ship v1 sebelum mereka jawab.

## 2026-12-14 15:46 WIB — Balasan di #help-linq (Raven + NERDCONF)
- Raven 15:29: Linq team akan jawab kedua poin di channel; tim NERDCONF juga akan ikut. Fakta dikonfirmasi: event Sandbox Merry Shipmas (linqapp.com/s/events/merry-shipmas) jalan sampai 1 Jan 2027 PT.
- NERDCONF 15:46: "Keep your shipped number for now. We're checking whether Linq can extend it and support SMS both ways in Indonesia. The January 1 date covers the event sandbox. Outbound SMS to +62 requires international service, and "sent" doesn't confirm delivery."
- Artinya: jangan ganti nomor / jangan re-ship v1 dulu. Masih ditunggu jawaban lengkap tim Linq atas kedua poin. Watermark pantauan diperbarui supaya cron tidak melapor ulang.

## 2026-12-15 13:15 WIB — Landing page manusia di GET / (review tester P3)
- Penyebab: review pertama P3 (@o2663981944, 15 Des 11:14 WIB) tidak bisa ngetes — GET / mengembalikan JSON mentah, nomor tidak terlihat, tester mengira "not found". Demo link di app Shipmas mengarah ke halaman ini.
- Perubahan (server.py saja): GET / kini mengembalikan halaman HTML kecil (inline CSS, tanpa dependensi eksternal, mobile-friendly): nama service, nomor +1 (415) 294-6405 besar dengan link sms:+14152946405, 3 langkah cara pakai + contoh "sunscreen under Rp200.000", catatan nomor demo sampai 22 Des 2026, dan catatan jujur bahwa pengiriman SMS internasional (mis. ke Indonesia) bisa lambat/tidak stabil — balasan biasanya instan di nomor US. Info JSON service pindah ke GET /info (bentuk sama seperti / sebelumnya). GET /healthz tetap JSON {"ok": true}; webhook + semua perilaku SMS tidak disentuh (linq_client.py, sms_format.py, optout.py, contacts.py, data/deals.json tidak berubah).
- Tes: suite unittest 49/49 OK (48 lama + 1 baru tests/test_landing.py); smoke test OK (termasuk asersi baru: GET / HTML memuat nomor + sms: link + contoh query, GET /info JSON contacts=1); curl lokal: GET / 200 text/html memuat nomor, GET /info 200 JSON, GET /healthz 200 {"ok": true}, path lain 404 JSON.
- Commit: 44e2f86. Berikutnya (Cos): redeploy di Dokploy agar landing page tayang di sms.spillpromo.id; setelah itu balas review tester + link ke v1, dan tambahkan nomor ke instruksi tester di app Shipmas.

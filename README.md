# SpillPromo Linq SMS — Project 3, Merry Shipmas

Deal SpillPromo lewat SMS / iMessage. User kirim SMS ke nomor Linq
kita ("cari sunscreen budget 200 ribu"), layanan membalas dengan
deal terbaik + link belinya. Challenge: **Linq "One Text Away"**
(USD 2.000). Satu mesin pencari deal dengan web (proyek 1) dan agen
Fetch.ai (proyek 2) — satu engine, tiga pintu.

## Cara kerja (30 detik)

1. User SMS/chat nomor Linq kita **duluan** (inbound-first, agen
   tidak bisa memulai percakapan).
2. Layanan membalas **pesan pertama TANPA link**: daftar deal +
   harga + tanggal snapshot. Link ditolak Linq di pesan pertama
   chat baru, jadi link dikirim sebagai **pesan susulan**.
3. Pesan susulan berisi link `spillpromo.id/go/...` buat tiap deal.
4. Balas `STOP` kapan saja buat berhenti; balas `START` buat lanjut.

## Struktur

| File | Isi |
|---|---|
| `server.py` | Webhook server (stdlib `http.server`, tanpa framework). `GET /`, `GET /healthz`, `POST /webhook/linq`. |
| `handler.py` | Orkestrasi event: parse envelope → opt-out → parse pesan → cari → balas (aturan tanpa-link, cap 100, dedupe event). |
| `linq_client.py` | Linq Partner API v3: `POST /chats/{chat_id}/messages`, Bearer `LINQ_API_KEY` dari env. |
| `webhook_auth.py` | Verifikasi signature Standard Webhooks (aktif kalau `LINQ_WEBHOOK_SECRET` diset). |
| `sms_format.py` | Format balasan SMS + guard `has_link()` (pesan pertama dijamin tanpa link, dites). |
| `optout.py` | Deteksi opt-out: keyword Linq (STOP, UNSUBSCRIBE, OPTOUT, CANCEL, END, QUIT, OPT OUT) + niat berhenti percakapan + varian Indonesia (BERHENTI, "berhenti kirim"). |
| `contacts.py` | Store kontak JSON: cap 100 kontak unik, flag `links_allowed`, flag `opted_out`. |
| `search_engine.py` | Mesin pencari — disalin verbatim dari proyek 2 (port Python dari `search.js` web). Satu engine, tiga pintu. |
| `parse.py` | Parser Bahasa Indonesia — disalin verbatim dari proyek 2. |
| `fetch_snapshot.py` | Ambil snapshot deal fresh dari API SpillPromo (kredensial via helper konektor yang sudah ada, tidak ada kunci di file). |
| `data/deals.json` | Snapshot 50 deal asli, 12 Des 2026 23:30 WIB. Bukan feed live — tanggalnya selalu disebut di balasan. |
| `scripts/subscribe_webhook.py` | Daftarkan webhook ke Linq. |
| `tests/` | 48 unit test + `smoke_test.py` (server asli + stub API Linq). |

## Jalan lokal

```sh
python3 -m unittest discover -s tests        # 48 test
python3 tests/smoke_test.py                  # end-to-end vs stub Linq
LINQ_API_KEY=... PORT=8081 ./run.sh          # server (tanpa key tetap
                                             # jalan; balasan gagal
                                             # sampai key diset)
```

## Deploy Dokploy (VPS 2)

1. Push repo ini ke GitHub (publik, seperti proyek 1 dan 2).
2. Dokploy → Create → Application → repo ini, branch `main`.
3. Build Type: **Dockerfile**, port aplikasi **80**, tanpa build
   command. Env: `LINQ_API_KEY=<kunci dari sandbox Linq>`,
   opsional `LINQ_WEBHOOK_SECRET=<secret webhook>`.
4. Domains: `sms.spillpromo.id` (atau subdomain lain) → Deploy.
   Buat record DNS-nya **grey-cloud dulu** (proxied memutus ACME
   Traefik), proxy-kan lagi setelah sertifikat terbit — sama seperti
   proyek 1.
5. Cek `https://sms.spillpromo.id/healthz` → `{"ok": true}`.

## Subscribe webhook

Setelah deploy dan `LINQ_API_KEY` didapat dari sandbox:

```sh
WEBHOOK_TARGET_URL=https://sms.spillpromo.id/webhook/linq \
  python3 scripts/subscribe_webhook.py
```

Ini mendaftarkan `target_url` (dengan `?version=2026-02-03` yang
mematok format payload) + event `message.received` dan
`message.failed`. Simpan subscription id yang dicetak buat
list/delete nanti.

## Tes live (hari pertama, wajib)

1. **Cos SMS/chat nomor Linq dari HP-nya sendiri DULUAN**
   (inbound-first — layanan tidak bisa memulai).
   Kirim: `cari sunscreen budget 200 ribu`
   Harapan: balasan 1 (daftar deal, tanpa link) lalu balasan 2
   (link belinya). Cek di HP: pesan 1 benar-benar tanpa link.
2. Kirim `STOP` → balasan konfirmasi berhenti, sekali saja.
3. Kirim `START` → layanan lanjut lagi.
4. **Tes nomor Indonesia beneran, hari pertama:**
   - iPhone + iMessage aktif → chat nomor AS lewat internet,
     seharusnya jalan (wajib dibuktikan, bukan diasumsikan).
   - Android → SMS internasional ke nomor AS: kemungkinan butuh
     international plan di sisi Linq, atau mahal buat pengirim.
     Kalau SMS ke +62 tidak dibalas, itu temuan yang dicatat
     jujur di submission — jangan dipaksakan.
5. Catat di LOG.md: nomor Linq, tanggal daftar, hasil tes iPhone /
   Android, dan apakah perpanjangan nomor ditanyakan ke tim Linq
   di Discord (nomor sandbox mati 7 hari setelah daftar).

## Aturan yang diterapkan sebagai kode

- **Pesan pertama tanpa link** — `sms_format.first_message()`
  di-assert tanpa link di test; handler mengirim link hanya sebagai
  pesan susulan setelah pesan pertama sukses.
- **Opt-out** — keyword persis Linq + niat berhenti; konfirmasi
  sekali dengan `override_optout=true`; 403 code 2024 dihormati,
  tidak pernah di-retry; balasan normal dari kontak yang opt-out
  membuka lagi (sesuai perilaku Linq).
- **Cap 100 kontak unik** — kontak ke-101 dicatat `cap_hit` dan
  tidak dibalas.
- **Dedupe event** — `event_id` diingat supaya retry Linq (sampai
  30 menit) tidak membalas dua kali.
- **Inbound-first** — tidak ada kode yang memulai percakapan.
- **Kunci dari env saja** — `LINQ_API_KEY` dan
  `LINQ_WEBHOOK_SECRET` tidak pernah di-hardcode, tidak pernah
  diminta lewat chat, tidak pernah ditulis ke file. Grep proyek
  ini: tidak ada nilai kunci di mana pun.
- **Data jujur** — jawaban selalu menyebut tanggal snapshot;
  diskon >= 90% membawa label "cek harga asli"; kalau tidak ada
  deal, jawabannya jujur "Belum ketemu", tidak pernah mengarang.

## 30-second judge walkthrough

1. Buka HP, kirim SMS/iMessage ke nomor Linq SpillPromo:
   `cari sunscreen budget 200 ribu`.
2. Terima balasan 1: 4 deal sunscreen di bawah Rp200.000 dengan
   harga coret, harga diskon, dan label "cek harga asli" di
   diskon -96% — tanpa link.
3. Terima balasan 2: link beli tiap deal
   (`spillpromo.id/go/...`).
4. Kirim `STOP` → konfirmasi berhenti. Kirim `START` → lanjut lagi.

## Catatan internasional (dari brief persiapan)

- Dokumen Linq tidak menyatakan dukungan kontak internasional
  secara eksplisit. Sumber pihak ketiga: fallback RCS/SMS Linq di
  luar AS dan Kanada butuh international plan — balasan SMS/RCS ke
  nomor +62 kemungkinan besar tidak jalan di sandbox.
- iMessage lewat internet: iPhone Indonesia dengan iMessage aktif
  bisa chat nomor AS gratis lewat data/Wi-Fi. Ini pengetahuan umum
  telekomunikasi, bukan klaim Linq — **wajib dites hari pertama
  dengan nomor Indonesia beneran**.
- Bukti "dipakai orang beneran" jalur ini realistisnya dari
  (a) pengguna iPhone Indonesia, (b) builder/juri lain di event,
  (c) Cos sendiri (domisili AS). Jangan janjikan volume dari
  channel SpillPromo buat jalur ini.

# Project 3 — Teks untuk aplikasi Merry Shipmas

Challenge: **Linq — "One Text Away"** (USD 2.000). Project 3 of 3.

## Form "Create your project" (ingat batas karakter form ~80 untuk problem)

**App name:**
```
SpillPromo Deal SMS
```

**Who is it for?**
```
Indonesian bargain hunters on Shopee
```

**What problem does it solve?**
```
Text the agent for a deal and get verified live discounts by SMS.
```
(65 karakter — aman dari batas form.)

## 30-second judge walkthrough

1. Buka HP, kirim SMS/iMessage ke nomor Linq SpillPromo:
   `cari sunscreen budget 200 ribu`.
2. Terima balasan 1: 4 deal sunscreen di bawah Rp200.000 dengan
   harga coret, harga diskon, dan label "cek harga asli" di
   diskon -96% — tanpa link.
3. Terima balasan 2: link beli tiap deal
   (`spillpromo.id/go/...`).
4. Kirim `STOP` → konfirmasi berhenti. Kirim `START` → lanjut lagi.

## Version log v1 (untuk form "Ship New Version")

**What changed in v1?** (max 200 karakter)
```
First working version. Text the Linq number for a deal and get verified live discounts by SMS, links in a follow-up message.
```
(124 karakter.)

**Why is it better?** (max 500 karakter)
```
Shoppers who live on SMS and iMessage can find verified live discounts without opening an app or a website. The first reply has no links, then the buy links follow. STOP and START work.
```
(185 karakter.)

## Feedback task (untuk "Ask for feedback")

**What should testers try?** (3–120 karakter)
```
Text the Linq number: ask for sunscreen under Rp200.000 and check the deals and links.
```
(86 karakter.)

## Catatan

- Public link proyek ini = nomor Linq + URL webhook
  (`https://sms.spillpromo.id/webhook/linq`) — bukan halaman web
  yang bisa dibuka. Di form "Mark as built", isi link dengan
  halaman/dokumen yang menunjukkan nomor + cara tes (atau URL
  webhook); juri mengetes dengan mengirim SMS ke nomor itu.
- Gerbang feedback 2/2/1 berlaku per proyek seperti proyek 1 dan 2.
- Nomor sandbox hidup 7 hari sejak daftar (13 Des → ~20 Des).
  Tanyakan perpanjangan ke tim Linq di Discord sebelum submit
  19 Des 14:59 WIB, supaya juri masih bisa mengetes live saat
  penjurian 21–23 Des.

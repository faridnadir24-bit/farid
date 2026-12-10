# ARCHITECTURE

Satu proses Python (FastAPI) menyajikan API dan berkas statis; tidak ada layanan terpisah. Alasan pemilihan: engine ilmiah asli berupa Python/SciPy-HiGHS, sehingga memanggilnya langsung menjaga reproduksibilitas; memisahkan API dan frontend Node tidak memberi manfaat nyata bagi prototipe ini. Rekomendasi awal Next.js/Recharts/PostgreSQL **tidak dipakai** (keterbatasan sumber daya dan tanpa kebutuhan nyata); SQLite cukup untuk satu plot demonstrasi.

![arsitektur](competition_docs/diagrams/arsitektur.png)
![alir ledger](competition_docs/diagrams/alir-ledger.png)

## Model data ledger (SQLite)
`plots` (anggaran B, batas c⁺, potensi R, flag demo) · `tx` (status, massa, reservasi, debit) · `returns` (ID unik, massa produk, konsentrasi, kredit, verified) · `audit` (append-only, `hash = SHA256(prev|ts|tx|event|detail)`).

## Keputusan desain ledger
- Seluruh perubahan di `BEGIN IMMEDIATE`…`COMMIT`; kegagalan → `ROLLBACK`.
- `approve_reserve` menghitung x_maks dari D + reservasi dan langsung mencadangkan anggaran (status Approved dan Reserved tercatat di audit dalam satu transaksi) sehingga persetujuan ganda tidak mungkin.
- Debit dibebankan dengan c⁺ saat dikirim; kredit = min(massa produk × konsentrasi, debit × r_ij), nol untuk P dan rute ekspor. ID pengembalian unik mencegah kredit ganda.
- Fail-closed: data tidak valid, saldo melampaui anggaran, atau c⁺ nol → penolakan dengan alasan; tidak ada perubahan tersimpan.

## API
`/api/meta, /datasets, /validate-csv, /balance, /recovery, /inverse, /optimize, /risk/{curve,simulate,delay-grid,montecarlo,sensitivity,counterexamples}, /reproduction, /ledger/*, /downloads/*`. Validasi gagal → HTTP 422; pelanggaran aturan ledger → 409.

## Keterbatasan arsitektur
Tanpa autentikasi/peran pengguna (demonstrasi tunggal); SQLite tunggal-penulis; antarmuka tidak memiliki pengujian regresi visual berbasis piksel.

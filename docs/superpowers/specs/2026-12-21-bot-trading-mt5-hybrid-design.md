# Desain Bot Trading MT5 — Pendekatan Hybrid (Python otak + MQL5 otot)

**Tanggal:** 21 Desember 2026  
**Status:** Draft — menunggu persetujuan  
**Tempat berkas:** `docs/superpowers/specs/2026-12-21-bot-trading-mt5-hybrid-design.md`

---

## 1. Intent dan why

Membangun bot trading MetaTrader 5 yang melakukan eksekusi jual beli secara otomatis, dengan otak analisis berupa LLM inference. Jika LLM tidak tersedia atau gagal, sistem beralih ke strategi fallback berbasis aturan. Semua logika harus dapat diuji kembali (backtest) pada data historis sebelum dipasang ke akun trading nyata.

Alasan hybrid: LLM dan backtest lebih nyaman dikerjakan di Python (ekosistem kaya), sementara eksekusi order di MT5 lebih andal dijalankan secara native oleh Expert Advisor MQL5. Fallback lebih terjamin karena EA masih bisa berdiri sendiri meski sisi Python terputus.

---

## 2. Goals, non-goals, dan anti-goals

### Goals
1. EA MQL5 di MT5 dapat membuka, memodifikasi, dan menutup posisi jual/beli secara otomatis berdasarkan sinyal dari Python.
2. Python menghasilkan sinyal buy/sell/hold menggunakan LLM inference.
3. Tersedia strategi fallback (rule-based) di Python dan di MQL5 jika LLM gagal atau sinyal tidak tiba.
4. Backtest pada data historis dapat dijalankan sepenuhnya di Python sebelum deploy live.
5. Manajemen risiko terpusat: lot size, stop loss, take profit, dan batas posisi terbuka.

### Non-goals (tidak dalam scope awal)
- Trading multi-simbol sekaligus dalam satu EA (fokus satu simbol dulu).
- Integrasi broker selain MetaTrader 5.
- Antarmuka GUI (dashboard web/desktop).
- Copy trading atau signal sharing antar user.

### Anti-goals (hal yang membuat proyek gagal meski teknisnya berjalan)
- Bot menggantung 100% pada LLM tanpa fallback yang dapat diverifikasi.
- Backtest hanya simulasi LLM tanpa data historis nyata (overfitting palsu).
- Eksekusi order terjadi tanpa konfirmasi risiko (SL/TP/lot).

---

## 3. Constraints

- MetaTrader 5 harus terinstal dan berjalan di komputer/VPS tempat EA ditempatkan.
- Python berjalan di mesin yang sama dengan MT5 (atau jaringan lokal yang bisa dijangkau oleh MQL5 WebRequest/socket).
- LLM inference bisa berupa model lokal (Ollama) atau API cloud (OpenAI/Anthropic); harus dapat dipilih via konfigurasi, tanpa ubah kode.
- Setiap sinyal yang mengakibatkan order harus dilengkapi stop loss dan take profit (tidak ada order "naked").
- Backtest harus menghasilkan metrik kuantitatif: win rate, profit factor, drawdown maksimal, total return.

---

## 4. Approaches yang dipertimbangkan (ringkasan)

| Pendekatan | Kelebihan | Kekurangan | Keputusan |
|---|---|---|---|
| A. Semua MQL5 (EA tunggal) | Native MT5, mudah di VPS | MQL5 terbatas untuk LLM/backtest, WebRequest lambat | Ditinggalkan |
| B. Semua Python bridge | Python kaya untuk LLM/backtest | Python harus selalu jalan sampingan MT5, lebih banyak titik gagal | Ditinggalkan |
| C. Hybrid (Python otak + MQL5 otot) | Pemisahan tugas jelas, fallback terjamin, backtest nyaman | Dua bahasa dipelihara, perlu sinkronisasi status | **Dipilih** |

---

## 5. Arsitektur yang dipilih (Hybrid)

### 5.1 Komponen Python — "otak"

Bertanggung jawab atas analisis dan keputusan, bukan eksekusi order langsung.

1. **Market Data Fetcher**
   - Membaca candle historis dan real-time dari MT5 lewat library `MetaTrader5` (untuk live dan backtest) atau dari file CSV (untuk backtest cepat).
   - Output: OHLCV + indikator dasar (RSI, MA, ATR) yang akan disertakan ke prompt LLM.

2. **LLM Inference Client**
   - Mendukung dua backend: Ollama (lokal) dan OpenAI-compatible API (cloud).
   - Mengirim prompt yang berisi: kondisi pasar saat ini, indikator, posisi terbuka, dan instruksi sistem (buy/sell/hold + alasan singkat).
   - Menerima respons terstruktur (JSON): `signal`, `confidence`, `stop_loss_pips`, `take_profit_pips`, `reasoning`.

3. **Rule-Based Fallback (Python)**
   - Digunakan saat LLM timeout/error atau respons tidak valid.
   - Contoh aturan: beli jika RSI < 30 dan tren naik (MA20 > MA50), jual jika RSI > 70 dan tren turun.
   - Output format sinyal sama dengan LLM agar dapat diteruskan ke MQL5 tanpa perubahan.

4. **Signal Generator & Publisher**
   - Memilih apakah akan menggunakan LLM atau fallback (berdasarkan ketersediaan dan konfidensi minimum).
   - Menulis sinyal ke file bersama (misalnya `signals.json`) yang dapat dibaca EA MQL5.
   - Menulis heartbeat (`heartbeat.json`) agar EA tahu Python masih hidup.

5. **Backtest Engine**
   - Berjalan di Python, menggunakan library `vectorbt` atau `backtrader`.
   - Mengulang data historis candle demi candle, memutuskan sinyal (LLM direkam/replay atau fallback), menghitung P&L, SL/TP, dan metrik performa.
   - Output: laporan backtest (HTML/JSON/CSV) dengan metrik utama.

### 5.2 Komponen MQL5 — "otot" (Expert Advisor)

Berjalan di dalam MT5. Tidak tahu apa itu LLM; hanya tahu sinyal dan risiko.

1. **Signal Consumer**
   - Membaca `signals.json` dari folder bersama dengan Python.
   - Validasi timestamp sinyal (jangan jalankan sinyal kedaluwarsa, misal > 2 menit).

2. **Order Executor**
   - Membuka posisi buy/sell dengan lot size dari konfigurasi risiko.
   - Mengatur Stop Loss dan Take Profit segera pada saat order dibuka.
   - Modifikasi posisi jika sinyal baru mencoba menutup atau membalik.

3. **Fallback Executor (MQL5 side)**
   - Jika `heartbeat.json` menunjukkan Python mati, atau sinyal tidak tiba dalam batas waktu, EA beralih ke fallback bawaan MQL5 (aturan sederhana: MA crossover atau RSI ekstrem).
   - Fallback MQL5 harus tersendiri, tidak mengandalkan Python sama sekali.

4. **Risk Manager**
   - Melotong ukuran posisi agar tidak melebihi modal yang dialokasikan.
   - Membatasi maksimal posisi terbuka per simbol.
   - Mencegah order baru jika ada position yang sedang bereaksi pada sinyal baru.

5. **Heartbeat & Watchdog**
   - Memantau kesehatan Python. Jika mati, aktifkan fallback MQL5 dan tulis notifikasi ke log/journal MT5.

### 5.3 Saluran komunikasi

File-based (shared folder) sebagai opsi paling sederhana dan andal:

| Berkas | Penulis | Pembaca | Isi |
|---|---|---|---|
| `signals.json` | Python | MQL5 EA | `signal`, `price`, `sl`, `tp`, `timestamp`, `source` (llm/fallback) |
| `heartbeat.json` | Python | MQL5 EA | `last_seen`, `status` |
| `positions.json` | MQL5 EA | Python (opsional, untuk monitoring) | daftar posisi terbuka, ticket, profit |

Alternatif: local HTTP socket atau named pipe jika file-based terasa terlambat. Keputusan detail diserahkan pada builder.

### 5.4 Alur eksekusi live

1. Python ambil data pasar terbaru dari MT5.
2. Python tanya LLM (atau fallback) → dapatkan sinyal.
3. Python tulis `signals.json` + `heartbeat.json`.
4. MQL5 EA (tiap tick atau candle baru) baca `signals.json`.
5. Jika sinyal valid dan tidak kedaluwarsa → EA buka/modifikasi order dengan SL/TP.
6. Jika Python tidak tersedia → EA pakai fallback MQL5.

### 5.5 Alur fallback

- **Level 1:** LLM error → pakai Rule-Based Fallback di Python.
- **Level 2:** Python proses mati / sinyal tidak tiba → pakai Fallback di MQL5 EA.
- **Level 3:** Keduanya gagal → EA tidak buka posisi baru, hanya kelola posisi yang sudah ada (SL/TP tetap berfungsi), dan tulis peringatan ke journal MT5.

### 5.6 Alur backtest

1. Ekspor data historis MT5 (CSV) untuk simbol dan timeframe target.
2. Jalankan backtest di Python: simulasi sinyal LLM (replay catatan LLM yang telah direkam) dan fallback.
3. Terapkan SL/TP dan manajemen risiko yang sama seperti live.
4. Hasilkan metrik: total return, win rate, profit factor, max drawdown, jumlah trades.
5. Bandingkan hasil LLM vs fallback. Pilih yang akan digunakan di live.

---

## 6. Kontrak berkas (file contract) — contoh

`signals.json`:
```json
{
  "symbol": "XAUUSD",
  "signal": "buy",
  "price": 2650.50,
  "stop_loss": 2640.00,
  "take_profit": 2670.00,
  "confidence": 0.75,
  "source": "llm",
  "timestamp": "2026-12-21T10:00:00Z",
  "reasoning": "RSI oversold dengan support di zona 2640"
}
```

`heartbeat.json`:
```json
{
  "last_seen": "2026-12-21T10:00:00Z",
  "status": "ok"
}
```

---

## 7. Manajemen risiko (tanggung jawab MQL5)

- Lot size per order: konfigurasi (misal 0.01 lot atau persen dari saldo).
- Stop loss wajib pada setiap order buka.
- Take profit wajib pada setiap order buka.
- Maksimal posisi terbuka: 1 per simbol (default).
- Jika margin mencukupi tidak terpenuhi → EA tidak membuka order baru.

---

## 8. Apa yang masih terbuka (left to builder / human)

Berikut adalah pilihan yang belum saya tetapkan dan perlu diisi oleh Anda atau pembangun sebelum implementasi:

1. **Simbol dan timeframe target** (contoh: XAUUSD M15, EURUSD H1).
2. **Backend LLM default** (Ollama model mana? atau API cloud dengan kunci apa?).
3. **Folder bersama** untuk berkas sinyal di antara Python dan MT5.
4. **Aturan fallback spesifik** (indikator apa, ambang batas berapa).
5. **Konfigurasi risiko awal** (lot size, SL default, TP default, max posisi).
6. **Backtest library** (vectorbt vs backtrader vs custom).

Saya akan menandai masing-masing sebagai "pilihan saya" atau "perlu Anda tentukan" saat Anda menyetujui desain.

---

## 9. Tanggung jawab pembangun (sesuai desain ini)

- Membuat skrip Python untuk LLM client, fallback, signal publisher, dan backtest engine.
- Membuat Expert Advisor MQL5 untuk signal consumer, order executor, fallback MQL5, dan risk manager.
- Membuat skrip utilitas untuk ekspor data historis MT5 ke CSV.
- Menyusun `config.yaml` atau `.env` untuk semua parameter yang belum ditentukan di atas.
- Memastikan backtest dapat dijalankan dengan satu perintah dan menghasilkan laporan metrik.

---

## 10. Persetujuan

Desain ini perlu disetujui oleh Anda sebelum ada kode ditulis. Jika ada bagian yang ingin diubah (misal simbol, timeframe, backend LLM, atau lokasi berkas desain), silakan sampaikan sekarang.

**Apakah Anda menyetujui desain di atas sebagai dasar implementasi?** Setelah disetujui, saya akan menulis rencana implementasi (plan) dan baru kemudian mulai coding.

Catatan pemanggilan yang saya buat (untuk Anda periksa saat membaca):
- Platform: MetaTrader 5 (MQL5 EA) + Python di sisi luar.
- Arsitektur: Hybrid, komunikasi lewat berkas bersama.
- Backtest: sepenuhnya di Python, sebelum live.
- Tidak ada GUI, tidak ada multi-simbol, tidak ada broker selain MT5 dalam scope ini.
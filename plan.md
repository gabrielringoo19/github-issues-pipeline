# Plan · Proyek Intermediate Data Engineer · GitHub Issues Pipeline

**Tujuan utama:** murid paham **cara kerja data engineer level intermediate secara teknis, dari A sampai Z**, lewat satu proyek nyata. Datanya cuma alat latihan.
**Acuan skill:** checklist `Intermediate_Data_Engineer_Materials.docx` (materi pribadi, nggak ikut di repo). Yang dipakai bab 1–5 dan 7–9. Bab 6 (cloud), 10 (Spark), dan 11 (Kafka) di-skip, jatahnya level Advanced.
**Fase sekarang:** Fase 1 dari 4.

---

## 1. Cara kerja (WAJIB dibaca Claude di sesi baru)

**Peran murid:** data engineer, yaitu orang yang **nyiapin data** biar siap dipakai orang lain (analis, data scientist). Bukan analis. Fokusnya **teknis**: gimana data mengalir, gimana pipeline dibangun, gimana nanganin masalah di jalan.

**Jangan bahas pertanyaan bisnis atau analisis.** Semua keputusan data udah dikasih default di bagian 8. Jangan nanya murid "mau analisis apa" atau "datanya mau dipakai buat apa".

**Ini proyek intermediate pertama murid.** Murid pernah nyoba Docker dan dbt, tapi belum pernah pakai di proyek nyata, jadi belum tahu **kapan dan di mana** tool itu dipakai. Pola belajarnya (sama kayak proyek junior):

1. Sebelum tiap file atau langkah, jelasin **singkat**: file ini tugasnya apa, posisinya di alur data mana, dan bedanya sama cara junior.
2. Kasih **clue** cara nulisnya.
3. Kalau murid minta ditulisin (dan di awal proyek ini murid memang mau ditulisin dulu), **tulis kodenya, terus jelasin baris per baris** pakai bahasa simpel.
4. Satu langkah per balasan. Sedikit teori, langsung ke teknis.

**Aturan lain:**
- Bahasa Indonesia santai (gue/lo). Istilah teknis tetap bahasa Inggris, artinya dijelasin.
- Kalau ada **error**, minta murid buka log/traceback duluan dan bacain baris error terakhirnya. Bantu lewat pertanyaan dulu, baru kasih jawaban kalau murid mentok.
- Kalau murid nyimpulin pakai kata-katanya sendiri dan intinya bener, cukup dikonfirmasi.
- Komentar di kode seminimal mungkin. Nama file ngejelasin isinya (bahasa Inggris, `snake_case`).
- Rahasia (token, password) cuma di `.env`. Jangan pernah ditampilkan di chat atau masuk Git.
- Kerja lewat **branch + Pull Request**, jangan commit langsung ke `main`.

---

## 2. Junior vs Intermediate: apa yang beda

Proyek junior murid: pipeline gempa BMKG (repo `bmkg-earthquake-pipeline`). Python `extract.py` → `transform.py` (pandas) → `load.py` ke PostgreSQL, file SQL dijalanin manual buat mart, Airflow di venv WSL, tiap jam.

| | Junior (BMKG) | Intermediate (proyek ini) |
|---|---|---|
| Pola | **ETL**: transform di Python (pandas), baru load | **ELT**: Python cuma **Extract + Load** data mentah. **Transform di database pakai dbt** |
| Kode Python | 3 file lepas | 1 **package** (`src/ingestion/`), dipecah per tugas, pakai type hints, dataclass, custom exception |
| Ambil data | 1 request, 15 baris, API selalu lancar | Banyak request, banyak halaman, API bisa ngebatesin dan bisa gagal di tengah |
| Data lama | Nggak bisa ambil histori | **Backfill** sekali di awal, abis itu **incremental** pakai watermark |
| Data berubah | `ON CONFLICT DO NOTHING` | `ON CONFLICT DO UPDATE` (**upsert**), karena issue bisa berubah (open → closed) |
| Histori perubahan | Nggak dilacak | **SCD Type 2** pakai `dbt snapshot` |
| Data modeling | 1 tabel mart, SQL manual | **dbt**: staging → fact + dimension (star schema) |
| Data quality | Query SQL manual, hasilnya harus 0 | **`dbt test`** (unique, not null, relasi, freshness) |
| Penjadwal | Airflow di venv WSL, 4 task lurus | Airflow **di Docker**, task otomatis per repo, retries, Connections |
| Setup | WSL + venv + mirrored + interpreter, manual | **`docker compose up`**, selesai |
| Test kode | Belum ada | **pytest** + mock API (jalan tanpa internet) |
| Config | `.env` doang | `.env` (rahasia) + `config/repos.yaml` (daftar repo, tanggal backfill) |
| Pemantauan | Buka UI Airflow manual | Tabel **`job_audit_log`** + notifikasi kalau gagal |
| Git | Commit langsung ke `main` | Branch + Pull Request + **CI** (GitHub Actions) |

**Intinya:** junior = pipeline **bisa jalan**. Intermediate = pipeline **bisa dipercaya**: tahan kalau API rewel, nggak dobel kalau diulang, kalau rusak cepat ketahuan, dan orang lain bisa pasang dan ngerawatnya.

---

## 3. Masalah teknis yang dilatih (versi simpel)

| Istilah | Artinya | Yang ditulis di kode | Dipakai di file |
|---|---|---|---|
| **Pagination** | API cuma ngasih 100 data per request. 5.000 data = 50 kali minta | Loop: minta halaman → simpan → ada halaman berikutnya? ulang | `github_client.py` |
| **Rate limit** | API ngebatesin jumlah request per jam | Baca sisa jatah di header. Habis? Tunggu sampai reset | `github_client.py` |
| **Retry + exponential backoff** | Request kadang gagal (timeout, server sibuk) | Coba lagi dengan jeda 1s, 2s, 4s, ... Tetap gagal? `raise` | `github_client.py` |
| **Watermark** | Catatan "terakhir narik sampai kapan" per repo | Simpan `updated_at` terbesar. Run berikutnya cuma minta yang lebih baru | `watermark.py` |
| **Backfill** | Narik data masa lalu sekaligus di awal | Watermark masih kosong? Pakai tanggal mulai dari config. Kodenya sama | `watermark.py` + `repos.yaml` |
| **Idempotent / upsert** | Diulang berkali-kali tetap nggak dobel, data yang berubah ke-update | `UNIQUE (id)` + `ON CONFLICT DO UPDATE` | `loader.py` + migration |
| **Custom exception** | Error punya nama jelas, bukan error generik | `class RateLimitError(Exception)` | `exceptions.py` |
| **Config management** | Token dan daftar repo nggak di-hardcode | Baca `.env` + `repos.yaml` jadi dataclass | `config.py` |
| **Mocking** | Test nggak boleh nembak API beneran | Ganti respons API pakai data palsu | `tests/` |

---

## 4. Alur data end-to-end (gambaran proyek lengkap, 4 fase)

```
GitHub API (4 repo)
   │
   │  [Fase 1] Python package src/ingestion/
   │    pagination · rate limit · retry+backoff · watermark · upsert
   ▼
raw.github_issues            JSON mentah apa adanya + waktu ambil   (Postgres di Docker)
   │
   │  [Fase 2] dbt
   ▼
staging                      JSON dipecah jadi kolom, tipe data dibenerin
   │                         + snapshot SCD2 (histori perubahan state issue)
   ▼
mart (star schema)           fact_issues + dim_repo + dim_user + dim_date + dim_label
   │                         + dbt test
   ▼
siap dipakai analis / data scientist

[Fase 3] Airflow (di Docker) ngejadwalin semuanya + nyatet job_audit_log
[Fase 4] GitHub Actions: tiap push / PR → lint + pytest + validasi dbt
```

### Satu kali run, langkah demi langkah

```
1. Airflow jalan sesuai jadwal
2. Untuk TIAP repo (1 task per repo, jalan paralel):
   a. watermark.py     → "apache/airflow terakhir ditarik sampai 3 Des 10:00"
   b. github_client.py → minta issue dengan since=3 Des 10:00
        • ikutin header Link sampai halaman terakhir          (pagination)
        • jatah habis? tidur sampai X-RateLimit-Reset          (rate limit)
        • timeout / error 5xx? coba lagi 1s, 2s, 4s            (retry + backoff)
   c. loader.py        → upsert tiap issue ke raw.github_issues (idempotent)
   d. watermark.py     → simpan updated_at terbesar jadi watermark baru
3. dbt run   → staging → snapshot → mart
4. dbt test
5. Catat ke job_audit_log: mulai, durasi, jumlah baris, sukses/gagal
```

---

## 5. Struktur folder (target akhir)

```
github-issues-pipeline/
├── docker-compose.yml          Fase 1: Postgres. Fase 3: + Airflow
├── Dockerfile                  Fase 3: image Airflow + library proyek
├── .env / .env.example         token GitHub, user/password DB
├── .gitignore
├── PRD.md
├── README.md
├── requirements.txt
├── config/
│   └── repos.yaml              daftar repo + tanggal mulai backfill
├── src/ingestion/              ← Fase 1
│   ├── __init__.py
│   ├── config.py               baca .env + repos.yaml jadi dataclass
│   ├── exceptions.py           RateLimitError, GitHubAPIError, ...
│   ├── logging_setup.py        format log terstruktur
│   ├── github_client.py        EXTRACT: request + pagination + retry + rate limit
│   ├── watermark.py            baca/tulis watermark per repo
│   ├── loader.py               LOAD: upsert ke raw
│   └── main.py                 rangkai: per repo → watermark → client → loader
├── sql/migrations/
│   └── 001_create_raw_tables.sql   raw.github_issues + raw.ingestion_watermark
├── tests/                      ← Fase 1: pytest + mock
├── dbt/                        ← Fase 2
├── dags/                       ← Fase 3
└── .github/workflows/          ← Fase 4
```

### Kapan tiap tool mulai dipakai

| Tool | Fase | Dipakai buat |
|---|---|---|
| Docker Compose | 1 | Nyalain Postgres (Fase 3: + Airflow) |
| Python package + pytest | 1 | Ingestion (Extract + Load) dan test-nya |
| dbt | 2 | Semua transform: staging, snapshot, mart, test |
| Airflow | 3 | Jadwal, retries, task per repo, audit log |
| GitHub Actions | 4 | CI. Tapi branch + PR dipakai dari Fase 1 |

---

## 6. Fase 1: urutan kerja (dibangun lapis demi lapis)

Tiap langkah harus **jalan dulu** sebelum lanjut. Tiap langkah = satu skill di checklist.

| # | Langkah | Skill yang dilatih |
|---|---|---|
| 0 | Bikin token GitHub + repo kosong di GitHub | — |
| 1 | `~/projects/github-issues-pipeline`, `git init -b main`, `.gitignore`, commit pertama, pindah ke branch `feature/phase-1-ingestion` | Git workflow |
| 2 | `docker-compose.yml` → Postgres jalan di **port 5433**, data di volume, bisa dibuka dari pgAdmin | Docker Compose, volume, env var |
| 3 | `001_create_raw_tables.sql` → `raw.github_issues` (id UNIQUE, payload JSONB, updated_at, ingested_at) + `raw.ingestion_watermark` | Raw layer, desain tabel |
| 4 | `config.py` + `repos.yaml` + `exceptions.py` + `logging_setup.py` | Config management, dataclass, custom exception, structured logging |
| 5 | `github_client.py` versi paling sederhana: **1 request, 1 halaman**, print hasilnya | API ingestion |
| 6 | Tambah **pagination** lewat header `Link` | Pagination |
| 7 | Tambah **retry + exponential backoff** + timeout | Retry, timeout |
| 8 | Tambah **rate-limit handling** | Rate limit |
| 9 | `loader.py` → **upsert** ke raw | Idempotency, upsert |
| 10 | `watermark.py` → run kedua cuma narik yang berubah | Watermark incremental, backfill |
| 11 | `main.py` → jalanin 4 repo | Reusable function, package |
| 12 | `tests/` → test client pakai mock, test loader | pytest, fixture, mocking |
| 13 | README singkat, push branch, buka **Pull Request** ke `main` | Git workflow |

### Fase 1 selesai kalau...

- [ ] `docker compose up -d` nyalain Postgres tanpa setup manual
- [ ] Backfill 4 repo sejak 1 Jan 2024 masuk ke raw
- [ ] Run kedua cuma narik issue yang **berubah sejak watermark**
- [ ] Dijalanin ulang berkali-kali, tiap `id` tetap 1 baris
- [ ] Gagal jaringan / kena rate limit → retry, lalu berhenti dengan error yang jelas, tanpa data rusak
- [ ] `pytest` lolos tanpa internet
- [ ] `.env` nggak ikut ke Git, ada `.env.example`
- [ ] Masuk ke `main` lewat Pull Request

### Fase 2–4 (ringkas, didetailin pas fasenya mulai)

- **Fase 2 · dbt + modeling + data quality:** sources, staging models (parse JSON), snapshot SCD2 buat `state`, star schema, incremental model dengan `unique_key`, dedup pakai window function, `dbt test`, `EXPLAIN ANALYZE` + index.
- **Fase 3 · Airflow di Docker:** TaskFlow, Connections/Variables, dynamic task mapping per repo, retries + retry_delay, backfill, failure callback, `job_audit_log`.
- **Fase 4 · CI/CD:** GitHub Actions jalanin `ruff` + `pytest` + validasi dbt tiap push dan PR.

---

## 7. Hubungannya sama tes teknis / interview

Setelah proyek ini, murid harus bisa jawab dari pengalaman sendiri:

- Bedanya **ETL vs ELT**, dan kenapa transform dipindah ke dbt?
- Gimana pipeline lo **nggak dobel** kalau dijalanin ulang?
- **Full load vs incremental load**? Watermark lo simpan di mana?
- API ngebatesin request, lo ngapain? Kalau request gagal?
- Gimana lo **nge-test** pipeline tanpa internet?
- Gimana lo **melacak perubahan** data dari waktu ke waktu (SCD2)?
- Kenapa pakai **Docker**? Apa isi `docker-compose.yml` lo?
- Kalau pipeline gagal jam 3 pagi, **gimana lo tahu**?

---

## 8. Keputusan data (default, murid nggak perlu mikirin)

- **Sumber:** GitHub REST API, issue dari **4 repo**: `apache/airflow`, `dbt-labs/dbt-core`, `duckdb/duckdb`, `pola-rs/polars`. Daftarnya di `config/repos.yaml`.
- **Issue + PR disimpan dua-duanya** di raw, dengan penanda `is_pull_request`. Milih-milihnya di Fase 2.
- **Watermark:** tabel `raw.ingestion_watermark` (`repo`, `last_updated_at`, `last_run_at`).
- **Backfill mulai:** 1 Januari 2024.
- **Pertanyaan analisis:** nggak dibahas di Fase 1.

### Info API (hasil tes Des 2026, repo `apache/airflow`)

```
GET https://api.github.com/repos/{owner}/{repo}/issues
    ?state=all&per_page=100&since=<watermark ISO 8601>&sort=updated&direction=asc
Header: Authorization: Bearer <GITHUB_TOKEN dari .env>
        Accept: application/vnd.github+json
```

| Hal | Temuan |
|---|---|
| `since` | Nyaring berdasarkan `updated_at` → cocok jadi watermark |
| Pagination | Header `Link` dengan `rel="next"` (pakai cursor `after=`). Ikutin URL-nya, jangan nebak nomor halaman |
| Rate limit | 60/jam tanpa token, ribuan/jam pakai token. Header `X-RateLimit-Remaining` dan `X-RateLimit-Reset` |
| Isi | Sekitar 88% baris ternyata Pull Request (punya kolom `pull_request`) |
| Kolom penting | `id`, `number`, `title`, `state`, `state_reason`, `labels`, `user`, `assignees`, `comments`, `created_at`, `updated_at`, `closed_at`, `pull_request` |

**Token:** fine-grained personal access token, akses **public repositories (read-only)**, tanpa izin lain, pakai expiration. Dibikin murid sendiri di https://github.com/settings/tokens.

---

## 9. Lingkungan

- Windows 11 + **WSL Ubuntu 24.04**, Python 3.12.3. Kerja di terminal Ubuntu.
- Folder proyek di filesystem Linux: `~/projects/github-issues-pipeline` (bukan `/mnt/c`, biar cepat). Buka editor pakai `code .` dari Ubuntu.
- Docker + Docker Compose udah ke-install di Ubuntu. Docker Desktop harus **nyala** dan **WSL integration buat Ubuntu ON**. Tes: `docker run hello-world`.
- ⚠️ PostgreSQL Windows udah pakai port **5432** dan WSL pakai `networkingMode=mirrored`. Postgres Docker **wajib** pakai port host lain: **5433**.
- Proyek junior (BMKG + Airflow di venv WSL, port 8080) masih jalan. Jangan diganggu. Airflow Docker di Fase 3 harus pakai port lain, misal **8081**.

---

## 10. Pelajaran dari proyek junior yang kepake di sini

- **Jangan parse tanggal dari teks bahasa lokal.** Pipeline BMKG pernah mati pas bulan berganti ke "Des". Pakai timestamp standar ISO 8601, simpan sebagai `TIMESTAMPTZ`.
- **`UNIQUE` + `ON CONFLICT`** terbukti bikin pipeline idempotent.
- **try/except + `raise` + logging** bikin error kebaca jelas dan pipeline berhenti sebelum data rusak.
- **Import berat jangan di level atas file DAG**, karena Airflow baca ulang file DAG terus-terusan.
- Pipeline yang gagal diam-diam baru ketahuan pas buka UI, jadi perlu notifikasi + audit log (Fase 3).

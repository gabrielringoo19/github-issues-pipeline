# PRD · GitHub Issues Pipeline · Fase 1

Catatan keputusan data sebelum implementasi. Sumber: `plan.md` bagian 8.

## Peran

Data engineer: nyiapin data biar siap dipakai analis / data scientist. Analisis bisnis di luar scope.

## Arsitektur layer (ELT)

```
GitHub API → raw → staging → mart → siap dipakai analis
```

| Layer | Isi | Fase |
|---|---|---|
| raw | Semua data persis dari API (JSON) + waktu ambil | 1 |
| staging | JSON dipecah jadi kolom, dipilah, + snapshot SCD2 | 2 |
| mart | Star schema siap pakai | 2 |

## Keputusan data

### Issue + PR

Raw nyimpen **issue + PR**, dengan penanda `is_pull_request`. Pemilahan di staging (Fase 2).
Alasan: endpoint `/issues` ngembaliin campur, buang PR nggak ngirit request; kalau dibuang lalu dibutuhin, harus backfill ulang.

### Repo

4 repo, didaftar di `config/repos.yaml` (bukan hardcode, kode jalan buat N repo):
`apache/airflow`, `dbt-labs/dbt-core`, `duckdb/duckdb`, `pola-rs/polars`.
Selama ngoding/ngetes pakai 1 repo kecil dulu.

### Watermark

Tabel `raw.ingestion_watermark` (`repo`, `last_updated_at`, `last_run_at`), satu baris per repo.
**Aturan wajib:** update watermark di transaksi yang sama dengan load ke raw, setelah load berhasil. Gagal → rollback dua-duanya → run berikutnya ngulang dari watermark lama, upsert nyegah dobel.

### Backfill

Mulai **1 Januari 2024** (`config/repos.yaml`). Watermark kosong → pakai tanggal ini.
Catatan teknis: `since` nyaring pakai `updated_at`, jadi yang ketarik = issue yang **berubah** sejak 2024-01-01 (termasuk issue lama yang masih disentuh).

### Pembersihan di raw (satu-satunya)

Karakter null `\u0000` dibuang dari semua string di `payload` sebelum disimpan. Postgres nggak bisa nyimpen karakter ini di `JSONB`/`TEXT` (ketemu di issue `duckdb/duckdb`, Des 2026). Selain ini, payload disimpan persis dari API.

## Config

`.env` = rahasia + koneksi (nggak masuk Git). `config/repos.yaml` = daftar repo + tanggal backfill (masuk Git).

| Variabel `.env` | Contoh | Keterangan |
|---|---|---|
| `GITHUB_TOKEN` | _(rahasia)_ | Fine-grained token, public repos read-only |
| `POSTGRES_HOST` | `localhost` | Python jalan di host, bukan di container |
| `POSTGRES_PORT` | `5433` | Port host; 5432 udah dipakai Postgres Windows |
| `POSTGRES_DB` | `github_issues` | Dibaca juga oleh image Postgres resmi |
| `POSTGRES_USER` | `pipeline` | Dibaca juga oleh image Postgres resmi |
| `POSTGRES_PASSWORD` | _(rahasia)_ | Wajib diisi sebelum `docker compose up` |

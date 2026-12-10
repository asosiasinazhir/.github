# Asosiasi Nazhir Indonesia (ANI) — `.github` Organization Profile & Governance

Repositori ini mengelola profil publik resmi organisasi GitHub [**Asosiasi Nazhir Indonesia (ANI)**](https://github.com/asosiasinazhir), dokumen tata kelola *open-source* bawaan organisasi, serta *starter workflow templates* untuk seluruh repositori di bawah organisasi `asosiasinazhir`.

## Struktur Direktori

```text
.github/
├── .github/
│   ├── CODEOWNERS                            # Penanggung jawab ulasan PR per tim DPP & Divisi Inovasi
│   ├── dependabot.yml                        # Pembaruan otomatis versi GitHub Actions mingguan
│   ├── ISSUE_TEMPLATE/
│   │   ├── bug_report.yml                    # Formulir pelaporan bug terstruktur
│   │   ├── compliance_docs.yml               # Usulan pembaruan dokumentasi & kepatuhan syariah/regulasi
│   │   ├── config.yml                        # Tautan resmi & pengalihan isu non-kode ke ani.or.id
│   │   └── feature_request.yml               # Formulir usulan fitur & modul baru
│   └── workflows/
│       └── validate-profile.yml              # CI otomatis validasi profil, tata kelola, templat, & SVG
├── assets/
│   ├── logo_ani.png                          # Logo resmi ANI (500x500 PNG transparan)
│   ├── banner-dark.svg / light               # Kartu indikator utama ekosistem ANI
│   ├── divider-dark.svg / light              # Pemisah geometris dark/light responsif
│   └── footer-dark.svg / light               # Banner visi kelembagaan dark/light responsif
├── profile/
│   └── README.md                             # Halaman profil publik utama organisasi di GitHub
├── scripts/
│   └── validate_repo.py                      # Validator terpadu SVG, YAML/JSON, skema form, tautan & higienitas
├── workflow-templates/
│   ├── ani-mark.svg                          # Ikon SVG standar organisasi untuk GitHub Actions UI
│   ├── ani-node-ts-ci.yml / .properties.json # Starter CI TypeScript / Node.js (pnpm & npm)
│   ├── ani-python-odoo-ci.yml / .properties.json # Starter CI Python, manifest & XML modul Odoo
│   └── ani-security-pii-guard.yml / .properties.json # Guard otomatis kredensial & file sensitif
├── CODE_OF_CONDUCT.md                        # Kode etik kolaborasi berbasis Amanah & Nazhir BERDAYA
├── CONTRIBUTING.md                           # Panduan kontribusi kode, commit, UU PDP, & kepatuhan syariah
├── LICENSE                                   # Lisensi MIT untuk aset profil, skrip, & templat tata kelola
├── PULL_REQUEST_TEMPLATE.md                  # Daftar periksa standar Pull Request
├── SECURITY.md                               # Kebijakan keamanan & pelaporan kerentanan privat
└── SUPPORT.md                                # Kanal bantuan & layanan anggota resmi ANI
```

## Pewarisan Tata Kelola Organisasi

Karena repositori `.github` bersifat publik, GitHub otomatis mewariskan berkas tata kelola di bawah ini ke seluruh repositori organisasi `asosiasinazhir` yang belum mendefinisikan berkas lokalnya masing-masing:

- **Berkas akar**: [CODE_OF_CONDUCT.md](./CODE_OF_CONDUCT.md), [CONTRIBUTING.md](./CONTRIBUTING.md), [PULL_REQUEST_TEMPLATE.md](./PULL_REQUEST_TEMPLATE.md), [SECURITY.md](./SECURITY.md), dan [SUPPORT.md](./SUPPORT.md).
- **Templat Issue YAML**: seluruh berkas di [`.github/ISSUE_TEMPLATE/`](./.github/ISSUE_TEMPLATE/) aktif otomatis di tab **Issues** organisasi selama repositori tujuan tidak mendefinisikan `.github/ISSUE_TEMPLATE/` sendiri.

## Starter Workflow Templates (`workflow-templates/`)

Direktori [`workflow-templates/`](./workflow-templates/) menyediakan templat alur kerja GitHub Actions yang langsung muncul di tab **Actions → New workflow** pada repositori anggota organisasi:

| Templat | Cakupan | Pola Berkas Pemicu |
| :--- | :--- | :--- |
| **ANI Security & UU PDP Hygiene Guard** | Pemeriksaan file sensitif (`.env`, kunci privat, `wp-config.php`) & token bocor | `.*` |
| **ANI Node.js / TypeScript CI** | Setup Node.js 22 (`pnpm`/`npm`), `lint`, `typecheck`, `test`, & `build` | `^package\.json$` |
| **ANI Python & Odoo Module CI** | Kompilasi Python, validasi `__manifest__.py` & XML Odoo, serta `pytest` | `^pyproject\.toml$`, `^requirements\.txt$`, `.*__manifest__\.py$` |

## Validasi Lokal

Sebelum mengirim pembaruan, jalankan validator terpadu repositori (membutuhkan Python 3.12+ dan `PyYAML`):

```bash
python3 -m py_compile scripts/validate_repo.py
python3 scripts/validate_repo.py
```

Untuk sekaligus memeriksa ketersediaan tautan eksternal HTTPS:

```bash
python3 scripts/validate_repo.py --check-links
```

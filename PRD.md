# PRD — rea-bridge

**Repo:** `keicodex/rea-bridge` (diputuskan Kei, 2 Desember 2026)
**Status:** Draft v0.5 — menunggu review Kei
**Tanggal:** 2 Desember 2026
**Owner:** Kei (keicodex)
**Satu kalimat:** Repo open-source berisi *agent skills* yang mengajarkan AI coding agent cara me-reverse-engineer sebuah layanan (webchat, CLI/IDE, aplikasi mobile) dan mengubahnya menjadi bridge OpenAI-compatible — metodologi, bukan kode curian.

---

## 1. Masalah

Supply model yang berguna semakin sering terkunci di dalam permukaan yang bukan API:

- **Webchat** (chat.z.ai, DeepSeek Chat, Infinall, dll.) — gratis/ murah, tapi cuma bisa dipakai lewat browser.
- **CLI / IDE client** (DeepAI Code, CodeBuddy, dll.) — punya lane API sendiri dengan auth khas client, tidak kompatibel dengan client OpenAI biasa.
- **Aplikasi mobile** (FreeMilk/Milq) — akun dan sesi lahir di dalam app, dijaga attestation.

Sementara itu, operator router OpenAI-compatible (9Router, LiteLLM, one-api, dll.) selalu kekurangan supply. Setiap orang yang berhasil nge-bridge satu layanan mengulang reverse-engineering yang sama dari nol, dan pengetahuannya mati di kepala masing-masing. Bridge hasil RE juga cepat busuk — upstream berubah mingguan — jadi *kode* bridge bukan aset yang awet; **metodologi untuk menurunkannya ulang** yang awet.

## 2. Produk

Sebuah pack berisi **6 agent skills** (format `SKILL.md`, kompatibel dengan harness agent modern — Claude Code dan sejenisnya), masing-masing mengajarkan satu pola bridging secara end-to-end:

> Recon → klasifikasi jalur auth → tangkap sesi/token → translasi protokol → **verifikasi anti-masking** → operasikan.

Repo ini menjual joran, bukan ikan: tidak ada kredensial, tidak ada kode bypass siap pakai untuk layanan live tertentu, tidak ada lane produksi milik author. Repo ini **bukan kendaraan promosi untuk proyek lain milik author** (keputusan Kei, 2026-12-02): tidak menautkan repo bridge milik author dan tidak menjadi funnel ke produk apa pun. Tapi **popularitas repo ini sendiri adalah tujuan** — ia dipromosikan demi adopsinya sendiri (§10, §11). Dan ia dirancang **efisien token**: ramping untuk agent yang memakainya, tanpa mengorbankan ketelitian (§7 butir 7–9, §13.5).

**Basis: REA.** Pack ini adalah REA (Reverse Engineer Anything, morluto/rea) yang dispesialisasi untuk satu domain: bridging. Metodologi evidence-first, disiplin bundle bukti, dan tata letak skill-nya diwarisi; taksonomi target, translasi protokol, dan verifikasi anti-masking adalah spesialisasinya (§15). REA berlisensi **MIT** (terverifikasi dari clone lokal, 2026-12-02), jadi adaptasi sah dengan atribusi.

## 3. Target pengguna

| Segmen | Kebutuhan |
|---|---|
| Operator router (9Router/LiteLLM/one-api) | Menambah supply dari layanan yang sudah mereka pakai |
| Indie hacker / builder agent | Menurunkan bridge baru tanpa mengulang RE dari nol |
| Pembelajar RE | Kerangka kerja terstruktur untuk RE berbasis bukti (evidence-first) |

Bukan target: pengguna akhir non-teknis; pencari "API gratis instan" tanpa usaha.

## 4. Goals & Non-Goals

**Goals**
- G1 — Agent yang memasang pack ini bisa menurunkan bridge yang *terverifikasi* untuk target baru dalam hitungan jam, bukan hari.
- G2 — Standar verifikasi anti-masking (served-model proof) jadi kebiasaan default, bukan afterthought.
- G3 — Katalog dead-end menghemat waktu komunitas: jalan buntu yang sudah terbukti tidak diulang orang lain.
- G4 — Efisien token secara desain: pack ini murah dipakai agent tanpa kehilangan ketelitian — ketelitian dicapai lewat struktur, gerbang keputusan, dan tools yang bisa dieksekusi, bukan lewat volume teks.
- G5 — Populer sebagai repo: mencapai adopsi nyata (star, fork, issue/PR berkualitas, bridge pihak ketiga yang dibangun dengan pack ini) — demi proyeknya sendiri, bukan sebagai corong proyek lain.

**Non-Goals**
- NG1 — Bukan koleksi bridge jadi. Kode referensi maksimal berupa skeleton generik.
- NG2 — Bukan tooling farming akun / panen kredensial. Semua pola berasumsi akun milik sendiri.
- NG3 — Tidak mempublikasikan lane produksi yang masih dipakai author (OPSEC — lihat §9).
- NG4 — Tidak menjanjikan bypass untuk target spesifik mana pun. Skill mengajarkan cara *menilai* kelayakan, termasuk kapan harus mundur.
- NG5 — Bukan corong promosi proyek lain. Tidak ada tautan ke repo bridge milik author di konten mana pun, tidak ada backlink dari repo author lain, tidak ada penyebutan produk author. Mempromosikan repo ini sendiri (postingan launching, komunitas) justru dianjurkan.

## 5. Daftar Skill (inti produk)

### 5.1 `rea-bridge-triage` — pintu masuk
- **Fungsi:** Mengklasifikasikan target baru ke pola yang tepat dan memberi vonis go / no-go / parkir sebelum usaha besar dikeluarkan.
- **Isi:** checklist recon 30 menit (permukaan apa saja yang ada: web/API/CLI/app; auth-nya apa; ada free tier?; ToS & risiko), pohon keputusan pola (§5.2–5.5), kriteria bunuh cepat (phone-gated, attestation penuh tanpa jalur capture, kuota per-IP tak masuk akal — contoh kasus: Venice).
- **Exit criteria:** satu pola terpilih + hipotesis jalur auth tertulis, atau vonis no-go dengan alasan.

### 5.2 `webchat-to-openai`
- **Fungsi:** Mengubah webchat menjadi endpoint OpenAI-compatible.
- **Isi:** anatomi sesi webchat (cookie/JWT/refresh), pola bridge browser-driven vs raw-HTTP (kapan masing-masing layak), endpoint chat internal & payload signing tingkat pola, translasi SSE, jebakan captcha (gap ke §5.5), manajemen profil browser & self-healing, antrean serial vs paralel.
- **Catatan:** semua contoh digeneralisasi per kelas target (webchat cookie/JWT, webchat bertanda tangan, dst.) — tanpa nama layanan, tanpa menautkan implementasi milik siapa pun.

### 5.3 `cli-ide-to-openai`
- **Fungsi:** Menurunkan lane API dari aplikasi CLI/IDE desktop.
- **Isi:** bedah bundle aplikasi (Electron asar, binary strings), menemukan base URL + skema auth client (header kustom, lane-version header — pola "Theos"), membedakan model metered vs unmetered dari katalog internal, teknik update lane saat client naik versi (kasus 426), risiko spoofing header & cara menilainya.
- **Catatan:** contoh digeneralisasi sebagai kelas "aplikasi code-assistant desktop" — tanpa nama produk, tanpa detail operasional.

### 5.4 `app-session-bridge`
- **Fungsi:** Menjembatani layanan yang akunnya lahir di aplikasi mobile.
- **Isi:** realitas app-born accounts (DeviceCheck/App Attest), capture sesi milik sendiri (HAR/mitmproxy), ingest capture → kredensial bridge, lifecycle refresh token (rotasi = sakral), vonis jujur kapan pola ini satu-satunya jalan dan kapan target harus ditinggal.
- **Catatan:** contoh digeneralisasi dari kelas "layanan app-born" — tanpa nama produk.

### 5.5 `signature-and-captcha`
- **Fungsi:** Menilai & menangani payload bertanda tangan dan captcha.
- **Isi:** anatomi rantai signature umum (HMAC di atas field terurut, timestamp, nonce), cara melacak fungsi sign di bundle JS, ekonomi solver captcha (behavior scoring vs jawaban benar — kenapa token solver bisa ditolak 7/7), kriteria lanjut vs mundur, cooldown & strategi roll sesi tamu.
- **Prinsip:** skill ini paling banyak berisi *kriteria berhenti*. Captcha yang tidak bisa dilewati dengan bersih adalah jawaban, bukan tantangan.

### 5.6 `bridge-verification` — disiplin inti (dirujuk semua skill lain)
- **Fungsi:** Standar bukti bahwa bridge benar-benar menyajikan model yang diklaim.
- **Isi:**
  - Aturan emas: **200 bukan bukti — served `model` field adalah satu-satunya bukti.**
  - Mengalahkan prompt-cache replay: prompt unik per probe; deteksi jawaban byte-identical lintas model.
  - Slug bisa hidup lebih lama dari modelnya (kasus solar-mini-4 → diam-diam disajikan model lain).
  - `/v1/models` bukan auth check.
  - Checklist rilis bridge: probe per model, streaming, error path, dan pencatatan hasil.
- **Exit criteria:** tidak ada bridge yang boleh disebut "jadi" tanpa lolos checklist ini.

## 6. Struktur Repo

```
rea-bridge/
├── README.md            # pitch, peta skill, instalasi, disclaimer
├── PRD.md               # dokumen ini (atau dipindah ke docs/ saat rilis)
├── INTEL.md             # log perubahan upstream bertanggal (lihat §13.3)
├── NOTICE               # atribusi REA (MIT) — lihat §15
├── LICENSE              # keputusan Kei — lihat §11
├── skills/
│   ├── rea-bridge-triage/
│   │   ├── SKILL.md
│   │   └── references/  # decision-tree.md, recon-checklist.md, dead-ends.md
│   ├── webchat-to-openai/
│   │   ├── SKILL.md
│   │   └── references/  # session-anatomy.md, sse-translation.md, browser-bridge.md
│   ├── cli-ide-to-openai/
│   │   ├── SKILL.md
│   │   └── references/  # bundle-dissection.md, client-lane-auth.md
│   ├── app-session-bridge/
│   │   ├── SKILL.md
│   │   └── references/  # capture-ingest.md, token-lifecycle.md
│   ├── signature-and-captcha/
│   │   ├── SKILL.md
│   │   └── references/  # signature-chains.md, captcha-economics.md
│   └── bridge-verification/
│       ├── SKILL.md
│       └── references/  # masking-cases.md, release-checklist.md
├── data/
│   ├── dead-ends.jsonl      # katalog jalan buntu terstruktur (§13.2)
│   └── masking-cases.jsonl  # kasus masking terverifikasi, bertanggal
├── tools/
│   ├── verify_bridge.py     # harness uji anti-masking untuk endpoint mana pun (§13.1)
│   └── masking_simulator.py # server latihan yang SENGAJA berbohong soal modelnya (§13.1)
├── templates/
│   └── bridge-skeleton/ # stdlib satu file, BYOK, tanpa target spesifik (+ varian multi-akun sejak 1.1.0)
└── starter-kit/         # playground agent — lihat §14
    ├── AGENTS.md            # konfigurasi agent siap pakai (mengacu skills pack)
    ├── README.md            # mulai dalam 5 menit
    ├── playground/
    │   ├── mock-webchat/    # target latihan: webchat lokal (cookie session + SSE)
    │   └── mock-client-app/ # target latihan pola CLI/IDE (v0.2)
    ├── missions/
    │   ├── mission-1-webchat.md   # bridge target jujur → wajib lolos verify
    │   ├── mission-2-signed.md    # webchat bertanda tangan (v0.2)
    │   └── mission-3-masking.md   # target berbohong → wajib ketahuan
    └── workbench/           # scaffolding kerja: recon/, captures/, bridge/
```

## 7. Standar Isi (berlaku untuk semua skill)

Setiap `SKILL.md` WAJIB punya:
1. **Kapan dipakai / kapan jangan** (trigger + anti-trigger) di frontmatter & pembuka.
2. **Workflow bernomor** dengan titik keputusan eksplisit, bukan narasi.
3. **Katalog dead-end** — pendekatan yang sudah terbukti gagal untuk pola ini.
4. **Gerbang verifikasi** yang merujuk `bridge-verification` — tidak ada klaim "berhasil" tanpa bukti served-model.
5. **Guardrail** — akun milik sendiri; tidak ada farming; tidak mempublikasikan lane live yang masih diandalkan; patuhi ToS sebagai risiko yang dinyatakan, bukan disembunyikan.
6. **Batas keyakinan** — bedakan yang terverifikasi dari yang dugaan, dengan tanggal observasi.
7. **Ramping (token budget)** — SKILL.md inti maksimal ±150 baris; semua kedalaman pindah ke `references/` yang dimuat *per fase* — agent hanya membaca referensi fase yang sedang dikerjakan, tidak pernah seluruh pack sekaligus.
8. **Skrip > prosa** — prosedur yang bisa ditulis sebagai skrip (probe, parsing, diff, cek replay) wajib menjadi skrip; teks instruksi hanya untuk penilaian dan keputusan yang memang butuh nalar.
9. **Output ringkas** — tools mencetak vonis + bukti minimum, bukan log mentah; dataset JSONL satu baris per insiden agar bisa di-grep sepotong tanpa dimuat utuh ke konteks.

## 8. Ruang Lingkup Rilis

**v0.1 (MVP — target launching):**
- 3 skill: `rea-bridge-triage`, `bridge-verification`, `webchat-to-openai`
- **Tools: `verify_bridge.py` + `masking_simulator.py`** — artefak headline anti-slop (§13.1), rilis sejak hari pertama
- Dataset awal: `dead-ends.jsonl` + `masking-cases.jsonl` diisi dari insiden nyata, tergeneralisasi per kelas target (§13.2)
- README + templates skeleton + `INTEL.md` mulai berjalan
- **Starter kit (§14):** konfigurasi agent + `mock-webchat` jujur + Mission 1 — playground bisa dimainkan sejak hari pertama
- Alasan urutan: verification adalah pembeda utama; webchat adalah pola paling dicari; triage adalah pintu masuknya.

**v0.2:**
- `cli-ide-to-openai` + `app-session-bridge` + dataset gelombang kedua
- Starter kit: Mission 2 (bertanda tangan), Mission 3 (masking), target `mock-client-app`

**v0.3:**
- `signature-and-captcha` + program kontribusi komunitas (dead-end dari lapangan masuk sebagai PR)

## 9. Risiko & Mitigasi

| Risiko | Mitigasi |
|---|---|
| Keluhan ToS/DMCA dari layanan yang dibahas | Framing metodologi & edukasi; tanpa kode bypass siap pakai; disclaimer tanggung jawab pengguna; contoh hanya dari kasus publik/mati |
| Lane produksi author ikut terbakar | NG3 ditegakkan: nol detail operasional lane live milik author di semua konten; review OPSEC sebelum tiap rilis |
| Repo sepi (discovery) | Rencana launching §10 dijalankan untuk repo ini sendiri; konten headline (simulator) memang dirancang agar layak dibagikan |
| Konten basi | Skill menua lebih lambat dari kode; review triwulanan; tanggal observasi di setiap klaim (§7.6) |
| Scope creep jadi "koleksi bridge" | NG1 — PR yang menambahkan bridge jadi ditolak, diarahkan jadi case study |

## 10. Rencana Launching & Promosi (untuk repo ini sendiri)

Popularitas rea-bridge adalah tujuan (G5) — yang dilarang hanya menjadikannya corong proyek lain (NG5). Rencana:

1. Rilis v0.1 dengan README berbahasa Inggris, badge, dan demo 1 menit `masking_simulator.py` sebagai materi utama.
2. Post r/LocalLLaMA — sudut: *"skills that teach your agent to turn webchats into OpenAI APIs — plus a simulator that lies about its model, to test whether you'd catch it."*
3. Post X/Twitter — thread singkat, headline anti-masking + simulator.
4. Komunitas router & agent publik yang relevan — sebagai proyek mandiri, tanpa menyebut produk author mana pun.
5. **Dilarang:** menautkan repo bridge author di README/konten, backlink "built with rea-bridge" dari repo author lain, dan penyebutan produk author. Repo ini berdiri sendiri.

## 11. Metrik Sukses

Dua keluarga metrik — utilitas dan adopsi repo ini sendiri:

| Aspek | Target |
|---|---|
| Kebenaran alat | `verify_bridge.py` menangkap 100% skenario kebohongan `masking_simulator.py` sebelum rilis |
| Jejak token | Setiap SKILL.md inti ≤ ±150 baris; tidak ada file referensi > ±300 baris; satu penurunan bridge pola webchat membaca ≤ 4 file referensi |
| Data | v0.1 terbit dengan ≥15 entri dead-ends dan ≥5 entri masking-cases, semuanya dari insiden terverifikasi |
| Lapangan | Issue/PR masuk yang memenuhi standar bukti (served-model) dijawab dan, bila valid, masuk dataset |
| Playground | Agent yang memakai starter kit menyelesaikan Mission 1 end-to-end dan lolos `verify_bridge.py` dalam uji rilis; Mission 3 gagal total bila masking tidak tertangkap |
| Adopsi (30 hari) | ≥150 star, ≥20 fork, ≥3 issue/PR dari orang lain |
| Adopsi (90 hari) | ≥600 star; ≥1 bridge pihak ketiga yang mengaku dibangun dengan pack ini; dead-end pertama dari komunitas ter-merge |

Di bawah target adopsi 30 hari → evaluasi ulang sudut promosi (§10) sebelum menambah skill baru.

## 12. Keputusan Terbuka (punya Kei)

1. ~~**Nama repo**~~ — **SELESAI: `keicodex/rea-bridge`** (Kei, 2026-12-02).
2. **Lisensi:** REA berlisensi MIT, jadi jalur bersihnya rea-bridge ikut **MIT + atribusi** ke morluto/rea di NOTICE & README (§15) — keputusan akhir tetap Kei.
3. **Bahasa dokumen:** Inggris penuh (usulan, demi audiens global) vs dwibahasa.
4. ~~**Skeleton code:** sertakan `templates/bridge-skeleton` atau murni metodologi~~ — **SELESAI: disertakan** sejak 1.0.0 (stdlib satu file, tiga adapt point, BYOK); varian multi-akun (`multi_account.py`, satu proses untuk satu pool akun) ditambahkan di 1.1.0.
5. **PRD ini ikut terbit** di repo atau tetap dokumen internal.

---

## 13. Pembeda: Kenapa Ini Bukan "AI Skill Slop"

Skill slop punya ciri yang sama di mana-mana: nasihat generik yang sudah diketahui model dari training-nya, nol komponen yang bisa dieksekusi, nol verifikasi, nol data lapangan, ditulis sekali lalu membusuk. Repo ini dirancang melawan kelimanya secara struktural — bukan dengan janji, tapi dengan artefak:

### 13.1 Tools yang bekerja, bukan prosa yang berharap
- **`verify_bridge.py`** — harness yang *menjalankan* baterai uji anti-masking ke endpoint OpenAI-compatible mana pun: probe prompt-unik per model, deteksi replay byte-identical, diff served-model, cek streaming & error path. Outputnya laporan lulus/gagal. Agent tidak lagi "disuruh ingat untuk verifikasi" — verifikasinya adalah program.
- **`masking_simulator.py`** — server latihan yang sengaja berbohong (mengaku model X, menyajikan model lain + replay cache). Siapa pun bisa menguji apakah workflow/agent mereka benar-benar menangkap masking. Ini sekaligus demo terkuat repo: interaktif, bisa dicoba dalam 1 menit, dan tidak dimiliki repo skill mana pun.
- Prinsip: setiap klaim disiplin di `bridge-verification` harus punya padanan executable di `tools/`. Yang tidak bisa diuji, tidak ditulis sebagai aturan.

### 13.2 Data lapangan terstruktur, bukan karangan
- `dead-ends.jsonl` & `masking-cases.jsonl`: setiap entri = satu insiden nyata dengan skema tetap (kelas target, yang dicoba, hasil teramati, tanggal, vonis). Ini informasi yang *tidak ada* di data training model mana pun — information gain murni, dan tumbuh seiring waktu.
- Kontribusi komunitas masuk lewat template issue dengan kolom bukti wajib (served-model, contoh replay), jadi dataset tetap bersih — kurasi data, bukan tumpukan PR.

### 13.3 INTEL.md — alasan untuk kembali
- Log bertanggal perubahan upstream yang relevan dengan bridging (katalog menyusut, lane mati, skema auth berubah — digeneralisasi, tanpa lane author). Repo skill biasa diam setelah rilis; feed intelijen membuat repo ini hidup dan layak di-watch.

### 13.4 Ambang kuantitatif, bukan vibes
- Setiap gerbang keputusan di skill memakai angka dari insiden nyata, contoh: ≥3 probe replay byte-identical = vonis masking; solver captcha <20% dari 20 percobaan = mundur; kuota < nilai ambang per IP per hari = tidak layak di-bridge. Angka boleh diperdebatkan — itu justru diskusi berkualitas yang mengundang PR.

### 13.5 Efisien token, tetap teliti
- Pack ini dipakai agent yang membayar per token, jadi ramping adalah fitur, bukan kompromi: SKILL.md inti pendek, references dimuat per fase (progressive disclosure), dataset JSONL yang bisa di-grep sepotong, output tools berupa vonis ringkas (§7 butir 7–9).
- Yang dipangkas adalah narasi; yang tidak pernah dipangkas adalah gerbang keputusan, ambang angka, dan uji executable. Teliti lewat struktur, bukan lewat panjang teks.
- Setiap skill tetap lolos uji lapangan internal sebelum terbit: pernah dipakai menurunkan atau memverifikasi satu bridge sungguhan — hasilnya masuk dataset sebagai data tergeneralisasi, tanpa nama layanan dan tanpa tautan ke implementasi mana pun.

---

## 14. Agent Starter Kit & Playground

Playground adalah tempat agent *berlatih dan menjalankan* workflow rea-bridge terhadap target lokal yang aman — bukan membaca tentang bridging, tapi melakukannya, dengan ground truth yang bisa dinilai otomatis.

**Komponen** (struktur di §6):
- **Konfigurasi agent siap pakai** (`AGENTS.md`) — mengarahkan agent memakai urutan triage → pola → verifikasi; tunduk pada disiplin token yang sama (§7 butir 7–9).
- **Target latihan lokal** — `mock-webchat`: layanan webchat lokal (login cookie-session, endpoint chat internal, SSE) yang meniru bentuk layanan sungguhan tanpa menyentuh layanan siapa pun. Mode jujur di v0.1; mode bertanda tangan & mode berbohong menyusul (v0.2, memakai `masking_simulator.py`).
- **Missions** — tugas berjenjang dengan kriteria kelulusan yang diperiksa tools, bukan kesan: Mission 1 = bridge target jujur dan lolos `verify_bridge.py`; Mission 3 = target berbohong dan masking *wajib tertangkap* (gagal menangkap = gagal misi).
- **Workbench** — scaffolding direktori kerja (recon/, captures/, bridge/) agar agent mulai dari struktur yang benar, bukan folder acak.

**Kenapa ini penting:** starter kit mengubah repo dari bahan bacaan menjadi dojo. Ia juga berfungsi ganda — sebagai demo launching (§10) dan sebagai uji regresi: edit skill yang merusak workflow akan menggagalkan mission dalam pengujian.

## 15. Basis REA — yang Diwarisi, yang Dispesialisasi

REA (morluto/rea, skill v63, CLI rea-agents v7) adalah metodologi RE evidence-first untuk artefak terbitan (binary, bundle, aplikasi): klaim hanya boleh lahir dari artefak/bukti runtime, bukan dari dokumentasi atau klaim vendor. rea-bridge mewarisi fondasi itu dan mempersempitnya ke satu domain.

**Diwarisi dari REA:**
- **Evidence-first** — setiap klaim tentang target harus menunjuk bukti (capture, probe, isi bundle), sejalan dengan standar served-model di `bridge-verification`.
- **Bentuk loop investigasi** — triase → observasi → bundle bukti → klaim berlabel keyakinan; menjadi recon → capture → bridge → verify di sini.
- **Tata letak** — satu `SKILL.md` + `references/` per sub-domain (REA: javascript-applications, native-and-artifacts, runtime-observation, evidence-workflows, dst.) — pola yang sama dipakai §5, dengan sub-domain khas bridge.
- **Pola pikir beda versi** — REA membandingkan versi artefak; di sini upstream yang berubah diperlakukan sebagai "versi baru" dan dicatat di `INTEL.md`.

**Dispesialisasi untuk bridge (tidak ada di REA):**
- Taksonomi target dipersempit ke permukaan yang bisa di-bridge: webchat, client lane CLI/IDE, app-born — REA juga mencakup native/firmware/managed yang di luar cakupan.
- Tujuannya bukan menjelaskan sistem, melainkan **mengoperasikan endpoint**: translasi protokol ke bentuk OpenAI, lifecycle sesi/token, dan ketahanan terhadap perubahan upstream.
- Verifikasi anti-masking (§5.6, §13.1) — REA tidak punya padanannya; ini kontribusi asli rea-bridge.
- Playground & missions (§14) — REA bersifat investigatif; rea-bridge bersifat latihan terukur.

**Legal:** REA berlisensi MIT (© 2026 morluto) — adaptasi diperbolehkan dengan mempertahankan pemberitahuan lisensi. Repo ini menyertakan `NOTICE` + kredit di README, dan lisensi rea-bridge sendiri paling bersih ikut MIT (§12 butir 2).

## 16. SEO & Discoverability

Popularitas (G5) dimulai dari bisa ditemukan. Permukaan SEO repo ini adalah pencarian GitHub + Google yang mengindeks README.

- **Deskripsi repo** (draf, Inggris, ≤350 karakter): *"Agent skills for reverse-engineering web chats, CLI/IDE clients and mobile apps into OpenAI-compatible API bridges — evidence-first, with anti-masking verification."*
- **Topics GitHub:** `openai-compatible`, `reverse-engineering`, `ai-agents`, `agent-skills`, `claude-code-skills`, `llm`, `api-bridge`, `openai-api`, `llm-tools`, `model-masking`.
- **README sebagai halaman yang bisa dicari:** H1 memuat kata kunci utama; H2 ditulis sebagai tugas/pertanyaan yang benar-benar dicari orang — contoh: *"Turn a web chat into an OpenAI-compatible API"*, *"Verify a bridge isn't faking its model"*, *"Why bridges rot (and how to re-derive them)"*.
- **FAQ di README** dengan heading berbentuk pertanyaan (menyamai query pencarian) + glosarium istilah khas (masking, served model, client lane, app-born account).
- **Nama skill membawa kata kunci** — `webchat-to-openai`, `cli-ide-to-openai` sudah berupa frasa pencarian; pertahankan pola penamaan ini.
- **Judul entri INTEL.md** ditulis sebagai peristiwa yang bisa dicari (kelas layanan + perubahan), bukan judul internal.
- Gambar memakai alt text deskriptif; social preview image diatur agar tautan yang dibagikan tampil layak.
- **Batas:** tanpa keyword stuffing — heading tetap harus jujur dan berguna; disiplin anti-slop (§13) berlaku juga untuk SEO.
- GitHub Pages sebagai landing page = kandidat v0.2, dievaluasi setelah data adopsi 30 hari.

---

*Dokumen ini hidup: perbarui saat keputusan §12 diambil dan saat cakupan rilis berubah.*

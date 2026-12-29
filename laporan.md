# Automated Code Review (GGAI Multi-Tier) — Technical Notes

* **Workflow n8n:** `oRtBCd5JcZsUqCgb` (`Automated Code Review (GGAI Multi-Tier)`)
* **Endpoint:** `POST /webhook/github-code-review`
* **Repo:** `Mubarok982/ai-review-dummy` 

---

## 1. Alur Pipeline 

![Diagram Pipeline n8n](image/workflown8n.png)

1. **`GitHub Webhook`** → terima payload dari GitHub atau `curl` (`local_pre_push`).

2. **`Filter Event & Anti-Loop` → `Cek Validasi` → `Cek Tipe PR`**

   * Skip otomatis jika `sender` bot (`type === 'bot'` / berakhiran `[bot]`).
   * Skip jika pesan commit/judul PR berisi `[skip ci]`, `[no-ai-review]`, atau `[ai-fix-done]`.
   * Split 4 rute: `pr`, `push`, `issue_ai_fix`, `local_diff`.

3. **`Hitung Diff Bersih & Tentukan Tier` / `Set Tier Deep (Issue ai-fix)`**

   * Ignore file sampah (lockfile, `*.min.js`, `*.map`, `dist/`, `build/`, `node_modules/`).

   * Scan & redact secret jadi `[REDACTED_SECRET]` sebelum masuk LLM.

   * Cap diff maksimal `52.000` karakter.

   * Routing tier:

     | Tier | Kondisi | Model | Max Tokens | Timeout |
     | :--- | :--- | :--- | :--- | :--- |
     | `fast` | `< 300` baris | `ggai-chat` | `1280` | `45s` |
     | `standard` | `300–2000` baris | `ggai-coder` | `2048` | `90s` |
     | `deep` | `> 2000` baris / label `ai-fix`, `bug-kompleks`, `deep-review` | `ggai-coder` | `2560` | `120s` |

4. **`Routing GPU` → Worker → `Cek Worker OK?`**

   * Endpoint LLM: `POST https://ggai-orch.geekdevops.my.id/v1/chat/completions` (`response_format: json_object`, `enable_thinking: false`).
   * Jika worker utama gagal/kosong → **`Siapkan Fallback ggai-v1.0` → `Worker Fallback`** (cross-fallback `ggai-chat` $\leftrightarrow$ `ggai-coder`).

5. **`Routing Notif per Tim`**

   * Parse JSON (`verdict`, `score`, `summary`, `findings`, `tests_to_check`).
   * Jika `secret_hits.length > 0` → paksa `verdict = REQUEST_CHANGES`, tambah temuan `P1`, route ke `SECURITY`.
   * Klasifikasi divisi per path file, bisa di custom sesuai kebutuhan (`QA`,  `FE`, `BE`,  `GENERAL`).
   * Isolasi grup general (`Crawler`):
     * `DEFAULT_CHATTIME_URL` dihapus.
     * `BLOCKED_WEBHOOK_IDS` memblokir ID `50deafeb-3b2b-4643-b32e-f18aec60c013`.
     * URL dibersihkan lewat `sanitizeWebhookUrl(DIVISION_WEBHOOKS[div])`.
     * Divisi tanpa webhook diset `''` (`notify_team: false`), item tetap dipertahankan agar `can_comment_github` di `idx === 0` tidak hilang.

6. **Output (`Perlu Komentar GitHub?` & `Perlu Kirim ke Grup Tim?`)**

   * GitHub PR comment dikirim 1x (`idx === 0`).
   * ChatTime dikirim hanya jika `notify_team === true` dan `notif_webhook_url` tidak kosong (`URL: ={{ $json.notif_webhook_url }}`).

---

## 2. Token API & Regex Redaksi Secret

### Credential yang Dipakai di n8n & OpenHands

* **OpenHands / GGAI Orch:**
  * `GGAI Orch (Bearer)` (`Authorization: Bearer <API_KEY>`) → `Worker OpenHands 24GB VRAM`, `Worker pr-agent Standard GPU 12GB`, `Worker pr-agent Fast GPU 6GB VRAM`.
  * `GG AI Internal` (`Header Auth`) → `Worker Fallback (ggai-v1.0)`.
* **GitHub API:**
  * `GitHub API (Bearer).` (`Authorization: Bearer <GITHUB_PAT>`) → `Ambil Daftar File PR (GitHub API)`, `Kirim Komentar ke GitHub`.

### Pola `SECRET_RULES` (Redaksi ke `[REDACTED_SECRET]`)

| Rule | Regex | Target |
| :--- | :--- | :--- |
| `github_pat_classic` | `/ghp_[A-Za-z0-9]{36}/g` | GitHub PAT (Classic) |
| `github_pat_fine` | `/github_pat_[A-Za-z0-9_]{20,}/g` | GitHub PAT (Fine-grained) |
| `google_api_key` | `/AIza[0-9A-Za-z\-_]{35}/g` | Google API Key |
| `sk_api_key` | `/\bsk-[A-Za-z0-9_-]{20,}\b/g` | OpenHands / LLM Secret Key (`sk-...`) |
| `private_key` | `/-----BEGIN (?:RSA\|EC\|OPENSSH) PRIVATE KEY-----[\s\S]*?-----END (?:RSA\|EC\|OPENSSH) PRIVATE KEY-----/g` | Private Key Block |

---

## 3. Format Output

### Komentar PR GitHub

````markdown
### AI Code Review — **REQUEST_CHANGES**
- **Tier:** `standard` | **Model:** `ggai-coder` | **Divisi:** `BE`, `QA`
- **Cakupan:** 342 baris bersih (4 file) | **Skor:** 55/100

**Ringkasan:** Ditemukan potensi SQL injection dan token API hardcoded.

**Temuan & Saran Perubahan:**
- **[P1]** `diff` — Deteksi otomatis potensi secret/API key (github_pat_classicx1). *(Saran: Pindahkan ke env/secret manager.)*
  ```python
  API_KEY = os.environ["API_KEY"]
````

* **\[P2\]** `app/api_check.py:42` — Query string concatenation. *(Saran: Pakai parameterized query.)*

  ```python
  cur.execute("SELECT * FROM users WHERE id = %s", (user_id,))
  ```

**Test yang Disarankan:**

* test_api_check_sql_injection_blocked

````

### Notifikasi ChatTime (per Divisi)
```text
[FE] [APPROVE] Mubarok982/ai-review-dummy (local_diff)
Divisi: Frontend (FE) | Tier: fast | Model: ggai-chat | Skor: 100/100 | Author: Mubarok982
File (1): frontend/Button.tsx
Ringkas: Perubahan ringan dan konsisten: label tombol, respons API, dan catatan uji diperbarui sesuai ekspektasi. Tidak ada typo atau bug nyata.
• Tidak ada temuan spesifik pada file divisi ini (info lintas divisi).
````

---

## 4. Fix Penting & Hasil Tes

### Fix Utama

* Hapus typo `==` dan newline `\n` di `Perlu Kirim ke Grup Tim?` dan kolom URL `Kirim Notif ke Grup Tim Terkait`.
* Pastikan `sanitizeWebhookUrl(DIVISION_WEBHOOKS[div])` dipanggil (URL harus string polos `https://...`, bukan format Markdown `[url](url)`).

![Screenshot Node Routing & Notif](image/routing%20notif.png) 

### Hasil Tes (`local_pre_push` + PR Dummy)

| Divisi | File Uji | Output n8n | Hasil ChatTime |
| :--- | :--- | :--- | :--- |
| `FE` | `frontend/Button.tsx` | `True` | Masuk room **FE** (`ok: true`) |
| `BE` | `app/api_check.py` | `True` | Masuk room **BE** (`ok: true`) |
| `QA` | `tests/test_api_check.py` | `True` | Masuk room **QA** (`ok: true`) |
| `DOCS` | `docs/notes.md` | `False` | Dilewati |
| `Crawler` | — | Blocked | **0 pesan** (bersih) |

![Output Node ChatTime](image/output_node_CHATTIME.png) 

![Bukti Notif ChatTime](image/BE.png)

![Bukti Notif ChatTime](image/FE.png)

![Bukti Notif ChatTime](image/QA.png)
---


## 5. Peran OpenHands di Pipeline (`Worker OpenHands 24GB VRAM`)

![Konfigurasi OpenHands Node](images/05-openhands-config.png) *Placeholder: screenshot node `Worker OpenHands 24GB VRAM` di n8n (parameter URL, JSON body, timeout, retry).*

![Dashboard OpenHands](images/05b-openhands-dashboard.png) *Placeholder: screenshot tampilan utama / dashboard OpenHands.*

* **Posisi di workflow:** dipakai pada tier **`deep`** (dipicu jika diff `> 2000` baris, ada label `ai-fix` / `bug-kompleks` / `deep-review`, atau rute `issue_ai_fix`).
* **Mode kerja:** READ-ONLY untuk analisis akar masalah lintas file, deteksi regresi/keamanan, saran patch singkat (`suggested_code`), dan rencana test case.
* **Endpoint & Parameter:**
  * `POST https://ggai-orch.geekdevops.my.id/v1/chat/completions`
  * Model utama: `ggai-coder` (`max_tokens: 2560`, `temperature: 0.1`, `timeout: 120s`, `maxTries: 2`).
  * `response_format: { type: "json_object" }`, `chat_template_kwargs: { enable_thinking: false }`.
* **Fallback:** jika worker OpenHands timeout/kosong/JSON tidak valid, `Cek Worker OK?` otomatis melempar ke `Siapkan Fallback ggai-v1.0` → `Worker Fallback` (cross-fallback ke `ggai-chat`).

---

## 6. Setup Token & Koneksi OpenHands ↔ GGAI Orch ↔ GitHub
![Konfigurasi LLM OpenHands](image/konfigurasi%20github%20pat.png)
* **Credential di n8n:**
  * Node `Worker OpenHands 24GB VRAM` menggunakan `GGAI Orch (Bearer)` (`Authorization: Bearer <GGAI_ORCH_API_KEY>`).
  * Node `Worker Fallback (ggai-v1.0)` menggunakan `GG AI Internal` (`Header Auth`).
  * Jika dipakai langsung di container/UI OpenHands, gunakan nilai `<GGAI_ORCH_API_KEY>` yang sama dengan base URL `https://ggai-orch.geekdevops.my.id/v1`.
* **Catatan Keamanan Credential:**
  * Field secret di UI n8n otomatis disensor setelah disimpan (tidak bisa di-copy balik).
  * Jangan pernah commit nilai token asli ke repo atau dokumentasi; selalu gunakan placeholder (`<GGAI_ORCH_API_KEY>`, `<GITHUB_PAT>`).

---

## 7. Konfigurasi Model & Parameter LLM (GGAI Orch)

![Konfigurasi LLM OpenHands](image/openhand.png)

* **Endpoint:** `https://ggai-orch.geekdevops.my.id/v1/chat/completions` (OpenAI-compatible).
* **Pemilihan Model:**
  * `ggai-coder` → utama untuk `standard` dan `deep` (termasuk OpenHands & `issue_ai_fix`).
  * `ggai-chat` → utama untuk `fast` dan sebagai fallback silang dari `ggai-coder`.
* **Parameter Penting:**
  * `temperature: 0.1` — menjaga output stabil dan deterministik.
  * `response_format: { type: "json_object" }` — memaksa balasan JSON valid tanpa wrapper teks.
  * `chat_template_kwargs: { enable_thinking: false }` — mematikan token thinking berlebih agar respons cepat dan tidak memotong JSON.
  * `retryOnFail: true`, `maxTries: 2`, `waitBetweenTries: 2000` (ms), `onError: "continueRegularOutput"`.
* **Batas Konteks Aman:** diff dan deskripsi issue dipotong di **`52.000` karakter** untuk menghindari timeout pada konteks besar.

---

## 8. Konfigurasi Condenser (OpenHands)

![OpenHands Settings Condenser](image/condenser.png) 

| Parameter | Nilai | Fungsi |
| :--- | :--- | :--- |
| `Enable Memory Condensation` | `ON` | Mengaktifkan LLM summarizing condenser. |
| `Condenser Kind` | `llm_summarizing` | Discriminator default untuk condenser berbasis ringkasan LLM. |
| `Max Size` | `60` | Maksimum jumlah event yang disimpan sebelum condenser jalan. |
| `Max tokens` | `32000` | Maksimum token sebelum condenser jalan (kalau dikosongkan, hanya mengacu ke `Max Size`). |
| `Keep first` | `4` | Minimum event awal yang tetap dipertahankan sebelum kondensasi. |
| `Minimum progress` | `0.1` *(UI: `0,1`)* | Fraksi minimum event yang harus ter-condense agar dianggap berhasil. |
| `Hard reset retries` | `2` | Jumlah percobaan hard context reset sebelum melempar error. |
| `Hard reset scaling` | `0.8` *(UI: `0,8`)* | Faktor pengurang ukuran string event setelah gagal meringkas saat hard context reset. |

*Catatan:* `Max Size` (`60`) dan `Max tokens` (`32000`) dipakai untuk menjaga ukuran konteks sesi tetap stabil saat memanggil `ggai-coder`.


## 9. Pengelolaan Token & Checklist Debugging OpenHands / n8n

* **Cara ambil ulang credential bila terkunci di UI n8n:**
  * Di UI browser semua secret disensor setelah disimpan — gunakan dropdown credential yang sudah ada untuk node baru di n8n.
  * Untuk deployment baru, ambil key `ggai-orch` dari `.env`/Infisical/admin GGAI, atau regenerate **GitHub PAT** (`Contents: Read`, `Pull requests: Read & write`, `Issues: Read & write`).

* **Checklist Debugging Cepat:**
  1. **Hijau di canvas tapi tidak ada notif:** cek tab **Output** node HTTP (karena `onError: "continueRegularOutput"` menyembunyikan error).
  2. **Berhenti di `Cek Validasi`:** cek `should_process`, `event`, `action`, dan pastikan judul PR tidak membawa `[no-ai-review]`.
  3. **JSON terpotong (`finish_reason=length`):** naikkan `max_tokens` atau pastikan diff tetap di bawah `52.000` karakter.
  4. **Delay notifikasi ChatTime:** jika output n8n sudah `ok: true` + `messageId`, jeda beberapa detik berasal dari antrean/broadcast di sisi server ChatTime.

  ## 10. Pengelolaan Token dan Workspace OpenHands 

![Workspace OpenHands Mode Code](image/dashboard%20openhands.png)

* **Workspace & Mode `Code` (`Conversation 8099e`):**
  * Model aktif: `ggai-coder` dengan profile/preset **`geek-coder`** dan kontrol Git langsung (`Pull`, `Push`, `Pull Request`).
  * Panel **`Changes`** di sisi kanan menampilkan file yang dipantau/berubah lintas divisi dalam satu repo uji:
    * Root/Config: `.gitignore`, `AGENTS.md`, `README.md`, `docker-compose.yml`
    * Backend (`BE`): `app/auth.py`
    * Frontend (`FE`): `frontend/src/components/LoginForm.tsx`
    * QA (`QA`): `tests/test_auth.py`
    * Docs (`DOCS`): `docs/config-smoke.md`
  * Tersedia quick macro bawaan untuk aksi cepat: `Increase test coverage`, `Auto-merge PRs`, `Fix README`, dan `Clean dependencies`.

![Eksekusi Task OpenHands Mode Plan](image/output%20dashboard.png) 

* **Verifikasi Test & Mode `Plan` (`Conversation 4b561`):**
  * Model aktif: `ggai-v1.0` pada branch `test/real-push-multidiv` dengan status `Agent has finished the task`.
  * **Hasil verifikasi otomatis (macro `Increase test coverage`):** berhasil menambahkan test untuk `app.auth.login` memakai SQLite in-memory (`sqlite3`) tanpa mock, dan semua test lulus (`3 passed in 0.02s`):
    * `test_login_returns_token_for_correct_password`
    * `test_login_returns_none_for_wrong_password`
    * `test_login_returns_none_for_unknown_user`
  * **Catatan perilaku tool calling:** pada percobaan macro **`Auto-merge PRs`** di mode `Plan`, model `ggai-v1.0` sempat mengeluarkan raw `<tool_call>` XML (`bash`) sebagai teks biasa di chat alih-alih dieksekusi langsung oleh runtime. Menu **`Tools`** menyediakan pintasan `Git Tools`, `Macros`, `Show Available Skills`, `Show Available Hooks`, dan `Show Agent Tools & Metadata`.
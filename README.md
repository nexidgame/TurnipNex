# TurnipNex — Mesa Turnip (Adreno 710)

Build otomatis driver Vulkan **Turnip** dari Mesa terbaru untuk **Adreno 710** memakai GitHub Actions.
Mesa di-clone langsung dari upstream, patch di folder `patches/` diterapkan, lalu dikompilasi untuk
Android ARM64 dengan Android NDK dan dirilis otomatis ke tab **Releases**.

## Hasil build

| Item | Detail |
|---|---|
| File rilis | `Turnip_v<versi-mesa>_<akhiran>.zip` |
| Format | ZIP Adreno Tools (`libvulkan_freedreno.so` + `meta.json`) |
| Vulkan | 1.4 (patch versi dibaca dari header Mesa) |
| Android | API 35, minimal API 30 |
| Toolchain | Android NDK r29 (clang + lld), meson `release`, `-Dstrip=true` |
| Optimasi | `-O3 -march=armv8.2-a+crypto+fp16+dotprod -mtune=cortex-a78 -ffast-math` |

Contoh: `Turnip_v26.0.0_NX5.zip`. Release notes berisi info build, patch yang diterapkan, dan patch
yang dilewati.

## Cara build

1. Upload seluruh isi repo ini ke GitHub.
2. Buka **Settings → Actions → General → Workflow permissions**, pilih **Read and write**.
3. Buka **Actions → Build Latest Mesa Turnip Driver → Run workflow**, lalu isi:
   - `mesa_ref`: branch, tag, atau commit Mesa (contoh: `main`, `26.0`, `mesa-26.0.0`). Default `main`.
   - `release_suffix`: akhiran versi rilis. Kosongkan untuk otomatis `NX<nomor run>` (`NX1`, `NX2`, dst.).
4. Ambil file ZIP dari tab **Releases** (atau **Artifacts** pada run tersebut).

## Cara pasang

Jangan diekstrak. Pasang file ZIP langsung lewat menu **GPU Driver** di emulator atau aplikasi
yang mendukung driver format Adreno Tools (Eden, Yuzu, Winlator Mod, dll).

## Patch

Semua patch ada di `patches/` dan diterapkan berurutan berdasarkan nama file:

| Patch | Fungsi |
|---|---|
| `01-tu-z-mutable.py` | Image `MUTABLE_FORMAT` tetap tiled dan UBWC aktif (env `TU_Z_MUTABLE`, default 2) |
| `02-tu-z-lrz-rescue.py` | Menjaga LRZ tetap valid saat clear depth di dalam render pass (mode sysmem) |
| `03-tu-z-texfast.py` | Sampling tekstur lebih ringan: aniso off, LOD bias naik (env `TU_Z_TEXFAST`, `TU_Z_LODBIAS`) |
| `04-tu-z-bgra-swap.py` | Color swap WXYZ yang benar untuk B8G8R8A8 pada surface tiled (env `TU_Z_BGRA_SWAP`) |
| `05-tu-z-sysmem-only.py` | Paksa rendering sysmem secara default dan perbaiki bin-restore preamble |
| `06-tu-z-bgra-companion.py` | Pasangan patch 04: swap R/B di jalur tulis BGRA8 (shader, write mask, clear, copy, blit) |
| `12-tu-z-bgra-winlator-off.py` | Mematikan swap BGRA8 (04 + 06) secara default saat driver berjalan di dalam Winlator |

Urutan penting: patch 12 harus berjalan setelah 04 dan 06 karena ia hanya mengubah nilai default
opsi `TU_Z_BGRA_SWAP` yang ditambahkan oleh keduanya.

### Penjelasan patch 12 (`12-tu-z-bgra-winlator-off`)

**Masalah yang diselesaikan.** Patch 04 dan 06 membuat format B8G8R8A8 memakai color swap WXYZ yang
benar dan menukar R/B di semua jalur tulis. Ini memperbaiki warna di Eden dan emulator lain, tetapi
di Winlator hasilnya justru terbalik: gambar tampil kebiruan karena Winlator (lewat DXVK/VKD3D)
sudah menangani urutan kanal BGRA sendiri, sehingga swap dari driver menjadi dobel.

**Solusi.** Patch 12 tidak membuang swap. Ia hanya mengubah **nilai default** opsi `TU_Z_BGRA_SWAP`:

| Lingkungan | Default `TU_Z_BGRA_SWAP` |
|---|---|
| Eden, Yuzu, dan emulator lain | `true` (swap aktif) |
| Di dalam Winlator / Winlator Mod | `false` (swap mati) |

Satu build yang sama bisa dipakai di semua aplikasi tanpa mengatur apa pun.

**Cara mendeteksi Winlator.** Fungsi `tu_z_is_winlator()` dijalankan sekali (hasilnya di-cache oleh
`DEBUG_GET_ONCE_BOOL_OPTION`). Ia membaca `/proc/self/cmdline` dan `/proc/self/maps`, lalu mencari
salah satu kata berikut di setiap baris:

- `winlator`
- `/files/imagefs`
- `/files/rootfs`

Bila ada yang cocok, driver dianggap berjalan di Winlator. Deteksi hanya aktif di Android
(`#ifdef __ANDROID__`); di platform lain hasilnya selalu `false`.

**Override manual.** Variabel lingkungan `TU_Z_BGRA_SWAP` tetap menang atas deteksi otomatis:

- `TU_Z_BGRA_SWAP=1` memaksa swap aktif, bahkan di Winlator.
- `TU_Z_BGRA_SWAP=0` memaksa swap mati, bahkan di Eden.

Di Winlator, set lewat **Container Settings → Environment Variables**.

**File yang diubah.** Hanya baris default opsi di tiga file Mesa, ditambah fungsi helper di atasnya:

- `src/freedreno/fdl/fd6_format_table.c`
- `src/freedreno/vulkan/tu_pipeline.cc`
- `src/freedreno/vulkan/tu_clear_blit.cc`

Tidak ada logika render lain yang disentuh.

**Perilaku saat build.**

- Setiap file diubah penuh atau tidak sama sekali.
- Jika patch sudah pernah diterapkan (ada penanda `tu_z_is_winlator`), keluarannya `already applied`.
- Jika opsi `TU_Z_BGRA_SWAP` tidak ditemukan (patch 04/06 tidak ada atau berubah di upstream), atau
  baris cocok lebih dari sekali, patch dilewati dan muncul di **Skipped Patches** pada release notes.
  Build tetap lanjut.

### Format patch

- `.patch`: diterapkan dengan `git apply`.
- `.py`: dijalankan dari root source Mesa. Skrip dianggap berhasil bila outputnya memuat kata `applied`.

Patch yang tidak cocok dengan Mesa yang dipilih **dilewati** dan dicatat di bagian
**Skipped Patches** pada release notes, jadi build tidak berhenti.

Untuk menonaktifkan patch, ubah ekstensinya (misalnya `12-tu-z-bgra-winlator-off.py.off`) atau
hapus file-nya. Hanya file `.patch` dan `.py` yang dibaca workflow.

## Catatan

- Mesa harus sudah mendukung Adreno 7xx.
- Build ini eksperimental dan tidak didukung oleh Mesa upstream.
- Patch `01` sampai `06` adalah port dari Turnip-Z. Nomor di dalam komentar header beberapa patch
  (misalnya `33-...` atau `37-...`) mengikuti penomoran asli Turnip-Z, sedangkan nomor di repo ini
  adalah `04` dan `06`.

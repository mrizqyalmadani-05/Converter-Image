# Image Converter

Aplikasi sederhana untuk mengonversi gambar antar format, mengubah ukuran, dan memproses banyak file sekaligus (batch).

## Fitur

- Konversi antar format: JPG, PNG, WebP, BMP, GIF, TIFF, ICO
- Dukungan input HEIC/HEIF (foto iPhone) di versi web
- Pengaturan kualitas kompresi untuk format JPG dan WebP
- Resize gambar dengan mempertahankan rasio aspek
- Konversi batch (banyak file sekaligus) dalam satu folder
- Drag & drop file ke dalam aplikasi
- Pilih folder output sendiri
- Menampilkan progres dan ringkasan hasil konversi
- Tersedia versi Windows `.exe` siap pakai (GUI dan CLI)
- Versi web yang berjalan sepenuhnya di browser (tanpa unggah ke server)

## Unduhan

Rilis terbaru tersedia di halaman Releases:

**https://github.com/mrizqyalmadani-05/Converter-Image/releases/latest**

| Berkas | Keterangan |
|---|---|
| `ImageConverter.exe` | Aplikasi GUI Windows — unduh lalu jalankan |
| `ImageConverterCLI.exe` | Versi command line |
| `converter-web.zip` | Versi web statis (HTML/CSS/JS) |
| `SHA256SUMS.txt` | Checksum SHA-256 untuk verifikasi |

## Versi Web

Coba langsung tanpa instalasi:

**https://mrizqyalmadani-05.github.io/Converter-Image/**

Semua konversi di versi web diproses secara lokal memakai Canvas API dan
encoder JavaScript. Gambar tidak pernah dikirim ke server. Format input yang
didukung: JPG, PNG, WebP, HEIC/HEIF, GIF, BMP, TIFF, dan ICO. Format output yang
tersedia: WebP, JPG, PNG, GIF, BMP, TIFF, dan ICO. Fitur lainnya: batch, resize,
pengaturan kualitas, serta unduh semua sebagai ZIP.

HEIC/HEIF didekode di browser memakai pustaka `heic2any` yang dimuat dari CDN
hanya saat diperlukan, sehingga pemrosesan tetap 100% lokal dan tidak ada berkas
yang diunggah.

Kode sumber versi web ada di folder `web/` (HTML, CSS, dan JavaScript murni).

## Kebutuhan Sistem

- Python 3.9 atau lebih baru
- Pustaka Pillow
- Tkinter (biasanya sudah termasuk dalam instalasi Python) untuk mode GUI
- `tkinterdnd2` (opsional) untuk mengaktifkan drag & drop

## Instalasi

1. Clone repositori:

   ```bash
   git clone https://github.com/mrizqyalmadani-05/Converter-Image.git
   cd Converter-Image
   ```

2. Buat virtual environment (opsional tetapi disarankan):

   ```bash
   python -m venv venv
   source venv/bin/activate      # Linux/macOS
   venv\Scripts\activate         # Windows
   ```

3. Instal dependensi:

   ```bash
   pip install -r requirements.txt
   ```

## Cara Penggunaan

### Mode GUI

Jalankan aplikasi:

```bash
python main.py
```

Lalu:

1. Seret (drag & drop) gambar ke area aplikasi, atau klik **Tambah File** / **Tambah Folder**.
2. Pilih format tujuan pada menu **Format Output**.
3. (Opsional) Atur kualitas, lebar, dan tinggi gambar.
4. Pilih folder output.
5. Klik **Konversi Sekarang**.

> Drag & drop aktif jika paket opsional `tkinterdnd2` terpasang (sudah ada di
> `requirements.txt`). Tanpa paket tersebut, aplikasi tetap bisa dipakai melalui
> tombol **Tambah File** dan **Tambah Folder**.

### Versi Windows (.exe)

Jika tidak ingin memakai Python, gunakan executable hasil build di folder `dist/`:

- `dist/ImageConverter.exe` — aplikasi GUI, cukup klik dua kali.
- `dist/ImageConverterCLI.exe` — versi command line.

Contoh memakai versi CLI:

```bash
dist\ImageConverterCLI.exe convert foto.png --format webp --quality 85
```

Folder `dist/` berisi artefak build dan tidak disertakan dalam repositori.

### Mode Command Line

Konversi satu file:

```bash
python main.py convert foto.png --format webp
```

Konversi satu file dengan kualitas dan ukuran tertentu:

```bash
python main.py convert foto.jpg --format jpg --quality 85 --width 1024
```

Konversi seluruh folder:

```bash
python main.py convert ./gambar --format png --output ./hasil
```

Jika `--output` tidak diisi, hasil untuk satu berkas disimpan di folder yang sama
dengan berkas sumber, sedangkan hasil untuk sebuah folder disimpan di subfolder
`converted/` di dalam folder tersebut. Nama berkas yang sudah ada tidak akan
ditimpa kecuali opsi `--overwrite` dipakai.

### Opsi CLI

| Opsi | Keterangan | Contoh |
|------|------------|--------|
| `--format` | Format tujuan (wajib) | `--format webp` |
| `--output` | Folder output | `--output ./hasil` |
| `--quality` | Kualitas 1–100 (JPG/WebP) | `--quality 85` |
| `--width` | Lebar gambar dalam piksel | `--width 800` |
| `--height` | Tinggi gambar dalam piksel | `--height 600` |
| `--overwrite` | Timpa file yang sudah ada | `--overwrite` |

## Struktur Proyek

```
image-converter/
├── main.py              # Titik masuk aplikasi (GUI dan CLI)
├── converter/
│   ├── __init__.py
│   ├── core.py          # Logika konversi dan resize
│   └── formats.py       # Daftar format yang didukung
├── gui/
│   ├── __init__.py
│   └── window.py        # Antarmuka pengguna
├── tests/
│   └── test_core.py
├── web/                 # Versi web statis (GitHub Pages)
│   ├── index.html
│   ├── styles.css
│   ├── app.js
│   └── encoders.js      # Encoder BMP/TIFF/GIF/ICO/ZIP
├── .github/workflows/   # Deploy otomatis ke GitHub Pages
├── build_exe.py         # Membangun executable Windows
├── requirements.txt
├── pyproject.toml
├── LICENSE
├── README.md
└── dist/                # Hasil build .exe (tidak di-commit)
```

## Format yang Didukung

| Format | Baca | Tulis | Catatan |
|--------|:----:|:-----:|---------|
| JPG / JPEG | ✅ | ✅ | Mendukung pengaturan kualitas |
| PNG | ✅ | ✅ | Format lossless, mendukung transparansi |
| WebP | ✅ | ✅ | Mendukung pengaturan kualitas |
| BMP | ✅ | ✅ | Tidak terkompresi |
| GIF | ✅ | ✅ | Hanya frame pertama untuk file animasi |
| TIFF | ✅ | ✅ | Umum dipakai untuk cetak |
| ICO | ✅ | ✅ | Ukuran disarankan 16, 32, 48, 256 piksel |

## Menjalankan Tes

```bash
python -m pytest tests/
```

## Membangun Ulang .exe

```bash
pip install pyinstaller
python build_exe.py
```

Perintah tersebut membuat ikon aplikasi, metadata versi, dan dua executable di
folder `dist/`:

- `ImageConverter.exe` — GUI tanpa jendela konsol
- `ImageConverterCLI.exe` — CLI dengan jendela konsol

## Catatan Penting

- Gambar dengan transparansi (PNG, WebP) akan kehilangan kanal alpha jika dikonversi ke JPG. Latar belakang akan diisi warna putih.
- Konversi ke format dengan kompresi lossy (JPG, WebP) akan menurunkan kualitas. Gunakan kualitas tinggi (85–95) untuk hasil terbaik.

## Roadmap

- [ ] Konversi ke PDF
- [ ] Kompresi otomatis hingga ukuran file tertentu
- [ ] Rotasi dan pemotongan (crop) gambar
- [ ] Penghapusan metadata EXIF
- [x] Executable Windows (.exe)
- [ ] Paket instalasi untuk Windows dan macOS

## Kontribusi

Kontribusi sangat diterima. Silakan buat issue terlebih dahulu untuk fitur besar, lalu kirim pull request.

1. Fork repositori
2. Buat branch fitur: `git checkout -b fitur-baru`
3. Commit perubahan: `git commit -m "Menambahkan fitur baru"`
4. Push ke branch: `git push origin fitur-baru`
5. Buat pull request

## Lisensi

Proyek ini dilisensikan di bawah MIT License. Lihat file `LICENSE` untuk detail.

# Image Converter

Aplikasi sederhana untuk mengonversi gambar antar format, mengubah ukuran, dan memproses banyak file sekaligus (batch).

## Fitur

- Konversi antar format: JPG, PNG, WebP, BMP, GIF, TIFF, ICO
- Pengaturan kualitas kompresi untuk format JPG dan WebP
- Resize gambar dengan mempertahankan rasio aspek
- Konversi batch (banyak file sekaligus) dalam satu folder
- Drag & drop file ke dalam aplikasi
- Pilih folder output sendiri
- Menampilkan progres dan ringkasan hasil konversi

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
├── requirements.txt
├── pyproject.toml
├── LICENSE
└── README.md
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

## Catatan Penting

- Gambar dengan transparansi (PNG, WebP) akan kehilangan kanal alpha jika dikonversi ke JPG. Latar belakang akan diisi warna putih.
- Konversi ke format dengan kompresi lossy (JPG, WebP) akan menurunkan kualitas. Gunakan kualitas tinggi (85–95) untuk hasil terbaik.

## Roadmap

- [ ] Konversi ke PDF
- [ ] Kompresi otomatis hingga ukuran file tertentu
- [ ] Rotasi dan pemotongan (crop) gambar
- [ ] Penghapusan metadata EXIF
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

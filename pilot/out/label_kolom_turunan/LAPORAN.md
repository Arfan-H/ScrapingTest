# Label kolom harga yang tak terbaca parser (lapisan turunan)

Dataset v2 dan parser tidak diubah. Berkas ini memberi arti pada baris berlabel "kolom k/n (judul/kelas tak
terbaca)".

- Baris berlabel posisi: 28,384 (8,841 baris PDF) di 292 dokumen.
- Terbaca dari judul kolom tabel di PDF: 644 baris PDF.
- Harga kembar didahului 0/- (komponen + total, tarifnya satu): 611 baris PDF.
- Tetap tak terbaca: 7,586 baris PDF. Rinciannya:
  - 707 ditolak pemeriksaan (label ganda, urutan kelas terbalik, atau komponen > total);
  - 7 halamannya tanpa teks;
  - 1,665 barisnya tidak ditemukan di teks halaman (teks OCR berbeda dari teks parser);
  - 1,248 judul kolomnya tidak ditemukan (paling jauh 3 halaman ke belakang, berhenti di
    judul bagian baru);
  - 4,582 angkanya tidak bisa dipasangkan ke kolom judul dengan yakin.
- Hasil per jenis (baris dataset): {'kelas': 1785, 'komponen': 878, 'total': 780, 'varian': 12}.

Label terbanyak:

| jenis    | label            |   baris |
|:---------|:-----------------|--------:|
| total    | total            |     768 |
| komponen | komponen         |     611 |
| kelas    | II               |     360 |
| kelas    | I                |     336 |
| kelas    | III              |     291 |
| kelas    | VIP              |     275 |
| komponen | jasa pelayanan   |     139 |
| kelas    | Utama            |     120 |
| kelas    | Teladan          |     100 |
| komponen | jasa sarana      |      84 |
| kelas    | I-II             |      84 |
| kelas    | IGD              |      41 |
| kelas    | VVIP             |      40 |
| kelas    | ICU              |      35 |
| kelas    | Intensif dan igd |      35 |

Aturan: lihat docstring `pilot/src/turunkan_label_kolom.py`. Penjelajah memakai label ini untuk kolom Kelas dan
Komponen, dengan catatan asalnya.

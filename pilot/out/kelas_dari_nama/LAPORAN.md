# Kelas kamar yang nyasar ke nama layanan (lapisan turunan)

Dataset v2 dan parser tidak diubah. Baris Non-kelas yang namanya memuat tepat satu kelas (kata utuh) diberi kelas dari
namanya.

- Baris: 4,738 di 341 dokumen. Dilewati karena nama memuat lebih dari satu kelas: 525.
- Kelas yang dipindah: {'II': 712, 'III': 617, 'I': 616, 'VIP': 550, 'Utama': 255, 'Isolasi': 240, 'Teladan': 238, 'ICU': 235, 'HCU': 173, 'I-II': 172, 'Paviliun': 152, 'Non-VIP': 115}.
- Asal nama layanan: {'judul tabel (nama hanya berisi kelas)': 2384, 'nama tanpa kelas': 2047, 'nama berisi kamar + kelas': 197, 'nama hanya berisi kelas; judul tabel tidak ada': 110}.
- Pindah ke konsep layanan yang sesuai: 1,062 baris. Ini konsep nama baku v1.2 untuk nama layanan turunan;
  nama berisi kamar + kelas masuk ke konsep Akomodasi.
  - Judul tabel yang umum ("Tarif Tindakan Radiologi") tidak dipakai sebagai konsep.
  - Sisanya tetap di konsep lama, tetapi kelasnya diperbaiki.

Contoh terbanyak (nama asli -> nama layanan, kelas):

| nama_asli               | nama_layanan_turunan                 | kelas_turunan   |   baris |
|:------------------------|:-------------------------------------|:----------------|--------:|
| Utama Plus              | ANASTESI OPERATOR                    | Utama Plus      |      34 |
| Teladan                 | nan                                  | Teladan         |      30 |
| Ruang Isolasi           | Akomodasi (kamar rawat inap)         | Isolasi         |      26 |
| Paviliun                | Tarif Tindakan Radiologi             | Paviliun        |      18 |
| Kelas 1 Pertindakan     | E INSTALASI BEDAH SENTRAL            | I               |      17 |
| Teladan                 | UMUM DI RAWAT INAP                   | Teladan         |      17 |
| Kelas Utama Pertindakan | E INSTALASI BEDAH SENTRAL            | Utama           |      17 |
| Kelas 3 Pertindakan     | E INSTALASI BEDAH SENTRAL            | III             |      17 |
| Kelas Non VIP           | Tindakan Medik dengan Anestesi Lokal | Non-VIP         |      17 |
| Kelas 2 Pertindakan     | E INSTALASI BEDAH SENTRAL            | II              |      17 |
| Kelas 11                | PELAYANAN REHABILITASI MEDIK         | II              |      16 |
| Kelas 111               | PELAYANAN REHABILITASI MEDIK         | III             |      16 |
| b.utama                 | Pelayanan Poli Penyakit Dalam        | Utama           |      16 |
| KelasII/Poli/IGD        | SGPT                                 | II              |      14 |
| Kelas 3 Pertindakan     | Tindakan Medik Non Operatif          | III             |      13 |

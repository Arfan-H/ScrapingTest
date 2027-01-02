# Nama pemeriksaan pendek dari PDF teks

Dibuat `pilot/src/ambil_nama_pendek.py`. Parser beku membuang nama yang hurufnya kurang dari tiga; di sini yang memang nama pemeriksaan
diambil kembali. Dataset v2 tidak diubah.

- Baris bernama < 3 huruf di 514 berkas: 4,263. Cocok dengan daftar putih dan tabelnya: 1,329; ditolak karena tabelnya tidak cocok: 256.
- Siap pakai (masuk graf): 1,204 baris, 201 peraturan, 167 RS. Perlu dicek (harga atau kolom kelas tidak pasti, tidak masuk graf): 125.
- 10 baris siap pakai sudah ada di dataset v2 dengan nama judul di atasnya; di graf diganti nama yang benar.
- Dibuang: kode item, penomoran, label kelas, jenjang pendidikan (S1-S3, D3), satuan, dan singkatan yang artinya tidak pasti.

| nama    |   RS |   dokumen |   baris |
|:--------|-----:|----------:|--------:|
| T3      |   89 |       103 |     171 |
| T4      |   85 |       100 |     161 |
| FT4     |   61 |        72 |      89 |
| CD4     |   55 |        63 |     100 |
| CA 125  |   50 |        63 |      92 |
| CA 15-3 |   49 |        57 |      93 |
| CA 19-9 |   47 |        57 |      91 |
| FT3     |   42 |        48 |      51 |
| RF      |   28 |        30 |      37 |
| CK      |   26 |        30 |      36 |
| PT      |   24 |        24 |      25 |
| LH      |   22 |        27 |      31 |
| pH      |   18 |        20 |      31 |
| NS1     |   18 |        19 |      23 |
| BT      |   17 |        17 |      25 |
| CT      |   15 |        15 |      20 |
| Hb      |   12 |        14 |      17 |
| VT      |   11 |        11 |      16 |
| CA 72-4 |    8 |         9 |      10 |
| SI      |    8 |        11 |      17 |
| 16 PF   |    6 |         7 |       8 |
| CD8     |    5 |         6 |       6 |
| BJ      |    4 |         4 |       4 |
| C3      |    3 |         3 |       3 |
| C4      |    3 |         3 |       3 |
| IT3     |    3 |         3 |       5 |
| SC      |    3 |         3 |       3 |
| GV      |    3 |         3 |       3 |
| IL-6    |    3 |         3 |       4 |
| HE4     |    3 |         3 |       3 |
| P300    |    3 |         4 |       4 |
| US      |    3 |         3 |       3 |
| ES      |    2 |         2 |       2 |
| Ca      |    2 |         2 |       6 |
| Cl      |    2 |         2 |       2 |
| IR      |    2 |         3 |       4 |
| K       |    2 |         2 |       2 |
| T3/T4   |    2 |         2 |       2 |
| Na      |    1 |         1 |       1 |

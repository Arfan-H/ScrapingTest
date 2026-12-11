# Kamus data: dataset tarif v2 (turunan)

Dibuat oleh `pilot/src/perkaya_dataset.py` dari `pilot/out/dataset/tarif.csv.gz` (SHA-256 `febb4601665beee661aefe0070b5b7b4ea861a7a72e86aa4a71aafb543e6ddfa`, commit cd71555).
Parser tidak diubah (beku di cb968f4); file sumber tidak diubah. 479,733 baris, sama dengan sumber.

Kolom baru di bawah adalah **turunan heuristik**. Nilainya bisa salah dan belum diukur dengan gold set; kolom
`*_sumber` menyebut dari mana nilai diambil. Gunakan untuk eksplorasi dan pengelompokan, bukan sebagai fakta final.

## Kolom baru
| kolom | arti | terisi | catatan |
|---|---|---|---|
| `peraturan`, `peraturan_jenis`, `peraturan_nomor`, `peraturan_judul`, `status_bpk`, `diganti_oleh`, `urutan_versi_rs`, `n_versi_rs` | identitas peraturan | 100.0% | dari dokumen.csv (metadata BPK) |
| `detail_url`, `pdf_url`, `file`, `halaman`, `baris_mentah` | jejak sumber ke PDF | 100.0% (url) | `halaman` + `baris_mentah` sudah ada sejak v1 |
| `nama_rs`, `kab_kota`, `provinsi` | identitas RS | 100.0% | dari rumah_sakit.csv |
| `judul_bersih` | `kategori_asli` bila bermakna (bukan judul kolom/sampah OCR) | 63.2% | aturan kosakata |
| `judul_bagian` | judul bermakna terakhir di dokumen yang sama (diteruskan) | 98.5% | sumber: judul_baris 63.2%, judul_sebelumnya 35.3%, (kosong) 1.5% |
| `bagian_kanonik` | label bagian baku (radiologi, ct scan, operasi, kebidanan, …) | 57.7% | (kosong) 42.3%, operasi 13.7%, laboratorium 6.3%, gigi 4.1%, rawat inap 3.4%, radiologi 3.1%, kebidanan 3.0%, intensif 2.5% |
| `nama_induk` | judul butir induk yang ditempel parser dengan " - " | 3.0% | |
| `kategori_bertingkat` | `kategori_std > bagian_kanonik > judul_bagian > nama_induk` | 100.0% | hierarki judul lengkap dari PDF belum tersedia (parser beku hanya menyimpan judul terdekat) |
| `jenis_rawat` | rawat_inap / rawat_jalan / igd | 27.9% | (kosong) 72.1%, rawat_inap 24.0%, rawat_jalan 2.4%, igd 1.5%; sumber: (kosong) 72.1%, kelas 18.0%, judul 8.9%, nama 1.1%. "rawat_inap" dari kelas = asumsi tarif per kelas berlaku untuk pasien rawat inap |
| `satuan` | per tindakan / per hari / per jam / … | 11.0% | (kosong) 89.0%, per tindakan 5.0%, per pemeriksaan 2.2%, per hari 1.3%, per kali 0.5%, per orang 0.4%, per gigi 0.4%, per rahang 0.3%; kosong = tidak tertulis di nama/baris/judul |
| `layanan_kunci` | kunci pengelompokan layanan: `nama_norm`, atau `nama_norm | bagian` untuk nama <= 2 kata | 100.0% | 199,942 kunci unik (vs 180,354 nama_norm) |

## Tampilan template (`tarif_template.csv.gz`)
`kategori_harga` (= kategori_bertingkat), `nama_layanan` (= nama_asli), `kelas_kamar` (= kelas), `tarif` (= harga),
`rumah_sakit`, `tahun`, ditambah kolom yang disarankan: `varian`, `jenis_rawat`, `komponen`, `satuan`, `termasuk_bhp`,
`provinsi`, `peraturan`, `status_bpk`, `dokumen_id`, `halaman`, `tarif_id`, `qc_masalah`.

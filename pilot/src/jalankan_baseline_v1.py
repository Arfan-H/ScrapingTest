"""Simpan baseline pemetaan kode SEBELUM kamus/metode diubah.

Baseline = metode v1 (petakan_kode_bpk.py + kamus medterm_id_en v2, satu usulan per nama_norm, tanpa konteks judul)
dijalankan TANPA perubahan pada dataset final (tarif.csv.gz @ cd71555). File historis
pilot/out/dataset/pemetaan_kode.csv.gz (dibuat 2026-11-20 dari dataset putaran 8) tidak disentuh.

Skrip v1 menulis ke folder dataset; di sini ia diarahkan ke folder sementara yang berisi tautan ke tarif.csv.gz,
lalu hasilnya disalin ke pilot/out/pemetaan/baseline_v1/.

Pemakaian: E5_DIR=<folder model e5-small> python -I pilot/src/jalankan_baseline_v1.py <folder cache embedding>
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
DS = os.path.join(ROOT, "pilot", "out", "dataset")
OUT = os.path.join(ROOT, "pilot", "out", "pemetaan", "baseline_v1")
sys.path.insert(0, HERE)


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def git(*a):
    return subprocess.run(["git", "-C", ROOT, *a], capture_output=True, text=True).stdout.strip()


def main(cache):
    import petakan_kode_bpk as v1
    os.makedirs(OUT, exist_ok=True)
    tmp = tempfile.mkdtemp()
    os.symlink(os.path.abspath(os.path.join(DS, "tarif.csv.gz")), os.path.join(tmp, "tarif.csv.gz"))
    v1.DS = tmp
    v1.main(cache)
    dst = os.path.join(OUT, "pemetaan_kode_v1_cd71555.csv.gz")
    shutil.copy(os.path.join(tmp, "pemetaan_kode.csv.gz"), dst)
    shutil.copy(os.path.join(tmp, "sampel_validasi_pmik.xlsx"), os.path.join(OUT, "sampel_validasi_pmik_v1_cd71555.xlsx"))
    hist = os.path.join(DS, "pemetaan_kode.csv.gz")
    with open(os.path.join(OUT, "README.md"), "w", encoding="utf-8") as f:
        f.write(f"""# Baseline pemetaan kode (v1)

Disimpan sebelum kamus alias dan metode pemetaan diubah, supaya perbandingan sebelum/sesudah bisa dilakukan.

| file | isi | SHA-256 |
|---|---|---|
| `pemetaan_kode_v1_cd71555.csv.gz` | metode v1 tanpa perubahan, dijalankan pada dataset final | `{sha(dst)}` |
| `../../dataset/pemetaan_kode.csv.gz` | file historis, dibuat 2026-11-20 dari dataset putaran 8 (nama sebagian berbeda) | `{sha(hist)}` |

- Metode v1: `pilot/src/petakan_kode_bpk.py` + kamus `pilot/src/medterm_id_en.py` (v2), commit
  `{git('log', '-1', '--format=%h', '--', 'pilot/src/petakan_kode_bpk.py', 'pilot/src/medterm_id_en.py')}`.
  Satu usulan per `nama_norm`, tanpa konteks judul tabel; skor = 0,7 x kosinus e5-small + 0,3 x kosinus TF-IDF.
- Dataset: `pilot/out/dataset/tarif.csv.gz` @ `cd71555`, SHA-256 `{sha(os.path.join(DS, 'tarif.csv.gz'))}`.
- Kesalahan yang sudah diketahui pada baseline (dibiarkan, sebagai titik awal): kata tunggal "sectio"/"seksio" dan
  singkatan "sc" dipetakan ke seksio sesarea, sehingga "vena sectio" dan "sectio alta" mendapat 74.0.
- Status semua usulan: belum divalidasi PMIK. Evaluasi baseline vs versi baru menunggu gold set kode.
""")
    print("->", dst)


if __name__ == "__main__":
    main(sys.argv[1])

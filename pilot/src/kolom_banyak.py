"""Deteksi baris dari tabel berkolom banyak (kelas/jenis tarif) yang hanya satu kolomnya tercatat sebagai Non-kelas.

Parser beku mencatat satu angka (biasanya yang terakhir) sebagai Non-kelas bila judul kolom tidak dikenali. Untuk tabel
komponen (jasa sarana + jasa pelayanan = jumlah) itu benar: angka terakhir adalah total. Untuk tabel berkolom kelas
(mis. "Ekstraksi gigi Rp.1.540.000 Rp.1.850.000 Rp.2.210.000 Rp.2.660.000"), angka tercatat adalah harga SATU kelas yang
tidak diketahui, bukan harga umum layanan itu.

Fungsi lama berkolom_kelas (memakai baris mentah saja) tidak dipakai lagi: di data OCR, komponen yang salah baca membuat
baris tabel komponen tampak seperti tabel kelas. Yang dipakai berkolom_kelas_baris:
- angka-angka baris pita yang disepakati dua mesin (>= 3 angka), atau angka baris mentah yang terbaca bersih (>= 4 angka);
- tanpa hubungan jumlah apa pun yang melibatkan harga tersimpan, berurutan naik/turun, dan terbesar <= 3x terkecil.
Keterangan lama (aturan baris mentah):
- tidak ada hubungan jumlah: harga bukan jumlah angka-angka sebelumnya (berapa pun banyaknya, toleransi pembulatan
  <= 2 rupiah atau 0,1%), bukan total di depan, dan tidak ditemukan rincian komponen (turunkan_komponen.rinci); dan
- angka-angkanya berurutan naik atau turun (atau sama) dan sebesar: terbesar <= 3x terkecil.
"""
import re

from turunkan_komponen import angka, rinci


def _dekat(a, b):
    return abs(a - b) <= max(2, 0.001 * max(a, b))


def berkolom_kelas(baris_mentah, harga, kelas="Non-kelas", komponen="total", verifikasi=""):
    if kelas != "Non-kelas" or komponen != "total" or harga is None or harga != harga:
        return False
    if verifikasi in ("jumlah_cocok", "diperbaiki_jumlah_cocok", "komponen_ganda"):
        return False
    t = str(baris_mentah)
    h = int(harga)
    for longgar in (False, True):
        n = angka(t, longgar)
        if len(n) >= 2 and h in n:
            break
    else:
        return False
    j = n.index(h) if h in n else len(n) - 1
    if j >= 1 and _dekat(sum(n[:j]), h):
        return False
    if j >= 2 and any(_dekat(sum(n[k:j]), h) for k in range(0, j - 1)):
        return False
    if n[0] == h and len(n) >= 3 and _dekat(sum(n[1:]), h):
        return False
    try:
        if rinci(t, h):
            return False
    except Exception:
        pass
    naik = all(a <= b for a, b in zip(n, n[1:]))
    turun = all(a >= b for a, b in zip(n, n[1:]))
    return (naik or turun) and max(n) <= 3 * min(n)


def angka_baris_sepakat(pg, ws):
    """Angka-angka di baris Tesseract pita (kata-kata ws) yang dibaca sama oleh RapidOCR di posisi yang sama (kotak
    bertumpang). None bila ada angka yang tidak disepakati atau satu kata memuat beberapa angka."""
    import baca_ulang_ocr as BU
    rb = pg.get("rapid") or []
    seq = []
    for w in sorted(ws, key=lambda w: w[0]):
        vt = BU.nums_ketat(w[4])
        if not vt:
            continue
        if len(vt) != 1:
            return None
        cocok = [b for b in rb if min(b[3], w[1]) - max(b[2], w[0]) > 0.5 * min(b[3] - b[2], w[1] - w[0])
                 and min(b[5], w[3]) - max(b[4], w[2]) > 0.3 * min(b[5] - b[4], w[3] - w[2])]
        if vt[0] not in [v for b in cocok for v in BU.nums_ketat(b[0])]:
            return None
        seq.append(vt[0])
    return seq


def pola_kelas(seq, h):
    """Urutan angka (disepakati dua mesin) berpola kolom kelas untuk harga h: tanpa hubungan jumlah, berurutan, sebesar."""
    n = list(seq)
    # >= 3 angka: baris dua angka terlalu sering berasal dari tabel komponen yang satu komponennya tak terbaca
    # ("Albumin 8.000 + 7.000 = 15.000" terbaca [8.000, 15.000])
    if len(n) < 3 or h not in n:
        return False
    j = n.index(h) if n.count(h) == 1 else max(i for i, v in enumerate(n) if v == h)
    for a in range(len(n)):
        for b in range(a + 2, len(n) + 1):
            for t in range(len(n)):
                if (t < a or t >= b) and _dekat(sum(n[a:b]), n[t]) and (h == n[t] or a <= j < b):
                    return False          # ada hubungan jumlah yang melibatkan harga ini
    naik = all(a <= b for a, b in zip(n, n[1:]))
    turun = all(a >= b for a, b in zip(n, n[1:]))
    # tabel kelas dengan banyak kolom (kelas III sampai VVIP) bisa berentang lebar: 5+ kolom boleh sampai 6x
    batas = 6 if len(n) >= 5 else 3
    return (naik or turun) and max(n) <= batas * min(n)


def angka_mentah_bersih(baris_mentah):
    """Angka baris mentah bila semuanya terbaca bersih: pengurai ketat dan longgar memberi daftar yang sama (tidak ada
    angka terpotong seperti "7 500" atau "600,00"); selain itu None."""
    t = str(baris_mentah)
    a, b = angka(t), angka(t, True)
    return a if a == b else None


def berkolom_kelas_baris(pg, ws, baris_mentah, harga):
    """Pola kolom kelas dari angka yang disepakati dua mesin di baris pita, atau dari baris mentah yang bersih."""
    if pg is not None and ws is not None:
        seq = angka_baris_sepakat(pg, ws)
        if seq is not None and pola_kelas(seq, int(harga)):
            return True
    seq = angka_mentah_bersih(baris_mentah)
    # jalur teks mentah hanya untuk >= 4 angka: baris tiga angka bisa tabel komponen yang satu angkanya salah baca
    # ("Konservasi jenazah 150.000 + 200.000 = 350.000" terbaca 180.000)
    return bool(seq) and len(seq) >= 4 and pola_kelas(seq, int(harga))

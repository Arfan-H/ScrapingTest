/* Penjelajah graf tarif v3: daftar konsep, kartu konsep, sidik harga, penilaian.
   Data: data/*.json dari pilot/src/buat_data_penjelajah.py (dokumen pengembangan, ditambah buku tarif scan yang sudah yakin). */
{
  'use strict';

  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const NB = '\u00a0';
  const fmtN = new Intl.NumberFormat('id-ID');
  const nf = (n) => fmtN.format(n);
  const rp = (n) => 'Rp' + NB + fmtN.format(Math.round(n));
  const pendek = (n, d) => n.toLocaleString('id-ID', { maximumFractionDigits: d });
  const rpPendek = (n) => (n >= 1e6 ? 'Rp' + NB + pendek(n / 1e6, 1) + NB + 'jt' : n >= 1e3 ? 'Rp' + NB + pendek(n / 1e3, 1) + NB + 'rb' : rp(n));
  const dec = (x, d) => Number(x).toLocaleString('id-ID', { minimumFractionDigits: d, maximumFractionDigits: d });
  const median = (a) => { const s = a.slice().sort((x, y) => x - y); const m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
  /* nama dipotong di ujung, kecuali batas ukurannya: "Ekstirpasi tumor... > 5 cm" */
  const RX_BATAS = /(?:[<>\u2264\u2265]|(?:kurang|lebih) dari)\s*\d[\d.,]*\s*(?:cm\b|jahitan|lesi|%|jam)?/i;
  const potong = (s, n) => {
    if (s.length <= n) return s;
    const m = s.match(RX_BATAS);
    if (!m || m.index + m[0].trim().length < n) return s.slice(0, n - 1) + '\u2026';
    const penuh = m[0].trim(), ekor = penuh.length > n - 8 ? penuh.match(/^\D*\d[\d.,]*/)[0] : penuh;      /* sempit: tanpa satuannya */
    return s.slice(0, n - ekor.length - 2).trimEnd() + '\u2026 ' + ekor;
  };
  const httpsOnly = (u) => (typeof u === 'string' && u.startsWith('https://') ? u : '');
  const narrow = matchMedia('(max-width: 60rem)');

  /* urutan bit sama dengan pilot/src/buat_data_penjelajah.py */
  const TANDA = [
    { bit: 1, nama: 'harga pencilan', bobot: 3, arti: 'Ada harga lebih dari 10 kali, atau kurang dari sepersepuluh, median RS lain di kelas yang sama.', cek: 'Kemungkinan salah baca angka atau beda satuan. Buka tab Baris tarif, centang Hanya baris bertanda, lalu cocokkan dengan halaman PDF.' },
    { bit: 2, nama: 'harga tak cocok teks', bobot: 3, arti: 'Angka hasil ekstraksi tidak ditemukan di teks baris PDF-nya.', cek: 'Cocokkan baris bertanda di tab Baris tarif dengan halaman PDF.' },
    { bit: 4, nama: 'kata pembeda', bobot: 3, arti: 'Ada anggota dengan kata komponen (bahan, sewa, baca, jasa, alat, pemakaian) yang tidak ada di nama pusat, atau sebaliknya.', cek: 'Bisa jadi layanan lain ikut tergabung. Lihat kolom Kata pembeda di tab Anggota.' },
    { bit: 8, nama: 'ejaan jauh', bobot: 2, arti: 'Ada anggota yang ejaannya jauh dari nama pusat (kemiripan huruf di bawah 0,5).', cek: 'Cek apakah nama itu memang layanan yang sama.' },
    { bit: 16, nama: 'harga sangat lebar', bobot: 2, arti: 'Rasio p90/p10 harga antar-RS di kelas dominan lebih dari 10.', cek: 'Lihat sidik harga: nama yang titiknya mengelompok jauh dari nama lain mungkin layanan berbeda.' },
    { bit: 32, nama: 'kode ganda', bobot: 2, arti: 'Lebih dari satu kode berstatus exact.', cek: 'Tautan kode tidak konsisten. Lihat tab Kode.' },
    { bit: 64, nama: 'kode bukan edisi 2010', bobot: 1, arti: 'Tautan ICD-9-CM (exact atau broader) ke kode yang belum ada di edisi 2010.', cek: 'Cari padanan kode edisi 2010 di tab Kode.' },
    { bit: 128, nama: 'gabung ejaan', bobot: 1, arti: 'Konsep ini hasil penggabungan nama: ejaan lain, awalan kategori atau kepanjangan singkatan dibuang, atau daftar ganda di satu dokumen.', cek: 'Pastikan anggota bertanda gabung ejaan memang layanan yang sama.' },
    { bit: 256, nama: 'dilepas penjaga', bobot: 0, arti: 'Konsep ini dilepas dari konsep v1 oleh penjaga terbaru (lat menjadi lateral, atau tindakan tambahan seperti MOW).', cek: 'Informasi saja.' },
    { bit: 512, nama: 'batas ukuran dipisah', bobot: 0, arti: 'Dulu satu konsep dengan layanan yang batas ukurannya lain, misalnya < 10 dengan > 10, atau > 1 jari dengan 1 jari.', cek: 'Pasangannya tertulis di bawah nama konsep dan di graf (Batas lain).' },
  ];
  const WARN = 1 | 2 | 4 | 8 | 16 | 32 | 64 | 128;
  const ASAL = { 'pusat': 'pusat', 'ditempel': 'ditempel', 'gabung ejaan': 'gabung ejaan', 'dilepas penjaga': 'dilepas penjaga', 'pusat konsep v1': 'pusat konsep v1 yang digabung', 'kelas dari nama': 'dipindah: kelas di nama layanan', 'nama pendek': 'nama pendek di PDF teks', 'ejaan di buku scan': 'ejaan dari buku scan' };
  /* bukti harga baris scan: urutan sama dengan BUKTI di pilot/src/buat_data_penjelajah.py (kode 1 dan seterusnya) */
  const BUKTI = ['', 'dibaca sama oleh mesin lain', 'komponennya berjumlah sama dengan total', 'dibaca langsung dari gambar', 'nisbah antar-kelasnya tetap (INA-CBG)',
    'di PDF komponen dan totalnya tidak berjumlah; angkanya dicocokkan dengan gambar', 'dibetulkan dari jumlah komponennya'];
  const NILAI = ['benar', 'salah gabung', 'ragu'];
  const LS_KEY = 'penjelajah-graf-v3/tinjauan';

  const S = {
    meta: null, multi: [], tunggal: null, rs: [], dok: [], byId: new Map(), extra: new Map(), anggotaPersis: new Map(), shards: new Map(),
    view: { mode: 'antrean', q: '', kat: '', tanda: 0, belum: false, satu: false, scan: false, shown: 100 }, sumber: '',
    order: [], cur: null, D: null, tab: 'anggota', kelas: -1, sidik: null,
    b: { rs: '', mem: '', tanda: false, page: 0 },
    marks: new Map(), store: 'menunggu', db: null, pending: new Map(), memuatTunggal: null,
  };

  /* ---------- muat data ---------- */
  async function ambil(url, onProgress) {
    const res = await fetch(url);
    if (!res.ok) throw new Error(url + ' menjawab ' + res.status);
    if (!onProgress || !res.body) return res.json();
    const reader = res.body.getReader();
    const parts = [];
    let got = 0;
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      parts.push(value);
      got += value.length;
      onProgress(got);
    }
    const buf = new Uint8Array(got);
    let o = 0;
    for (const p of parts) { buf.set(p, o); o += p.length; }
    return JSON.parse(new TextDecoder().decode(buf));
  }

  const skorOf = (r) => TANDA.reduce((s, t) => s + (r.tanda & t.bit ? t.bobot : 0), 0) + Math.log2(Math.max(1, r.nrs));

  function rekam(r, satu) {
    const o = satu
      ? { id: r[0], tampil: r[1], baku: null, kat: r[2], nrs: 1, nk: r[3], nb: r[4], tanda: r[5], rasio: null, shard: r[6], scan: r[7] || 0, satu: true }
      : { id: r[0], tampil: r[1], baku: r[2], kat: r[3], nrs: r[4], nk: r[5], nb: r[6], tanda: r[7], rasio: r[8], shard: r[9], scan: r[10] || 0, satu: false };
    o.skor = skorOf(o);
    o.cari = (o.tampil + ' ' + (o.baku || '') + ' ' + (S.extra.get(o.id) || '')).toLowerCase();
    S.byId.set(o.id, o);
    return o;
  }

  async function init() {
    $('view-galat').hidden = true;
    try {
      const [meta, multi, kunci, rs, dok] = await Promise.all(['meta', 'konsep', 'kunci', 'rs', 'dok'].map((n) => ambil('data/' + n + '.json')));
      S.meta = meta; S.rs = rs; S.dok = dok;
      try { S.paket = await ambil('data/paket.json'); } catch (e) { S.paket = { p: {}, k: {}, a: {} }; }
      S.tahunList = [...new Set(S.dok.map((d) => d[2] || ''))].sort((a, b) => (b || '0').localeCompare(a || '0'));
      tulisTombolTahun();
      for (const [k, id] of kunci) {
        S.extra.set(id, (S.extra.get(id) || '') + ' ' + k);
        if (!S.anggotaPersis.has(id)) S.anggotaPersis.set(id, new Set());
        S.anggotaPersis.get(id).add(k.split(' | ')[0]);
      }
      S.multi = multi.map((r) => rekam(r, false));
    } catch (e) {
      tampilGalat('Berkas data penjelajah tidak terbaca (' + e.message + '). Bila halaman dibuka dari berkas lokal, jalankan server: python -m http.server di folder pilot/penjelajah.');
      return;
    }
    isiFilter();
    renderRingkasan();
    renderList();
    route();
    siapkanPenyimpanan();
  }

  function muatTunggal() {
    if (S.tunggal) return Promise.resolve();
    if (S.memuatTunggal) return S.memuatTunggal;
    const st = $('list-status');
    S.memuatTunggal = ambil('data/konsep_1rs.json', (got) => { st.textContent = 'Memuat konsep 1 RS: ' + pendek(got / 1e6, 1) + ' MB diterima.'; })
      .then((rows) => { S.tunggal = rows.map((r) => rekam(r, true)); })
      .catch((e) => { st.textContent = 'Konsep 1 RS tidak bisa dimuat (' + e.message + '). Coba centang lagi.'; $('f-satu').checked = false; S.view.satu = false; S.memuatTunggal = null; throw e; });
    return S.memuatTunggal;
  }

  async function shard(n) {
    if (S.shards.has(n)) return S.shards.get(n);
    const p = ambil('data/detail/' + String(n).padStart(3, '0') + '.json');
    S.shards.set(n, p);
    try { return await p; } catch (e) { S.shards.delete(n); throw e; }
  }

  function urai(s, d) {
    const t = (i) => (i >= 0 ? s[i] : '');
    return {
      anggota: d[0].map((a) => ({ kunci: t(a[0]), contoh: t(a[1]), nrs: a[2], nb: a[3], asal: t(a[4]), skor: a[5], mirip: a[6], pembeda: t(a[7]), penanda: t(a[8]) })),
      baris: d[1].map((b) => ({ rs: b[0], dok: b[1], mem: b[2], kel: b[3], komp: b[4], harga: b[5], hal: b[6], mentah: t(b[7]), judul: t(b[8]), fb: b[9] || 0, vari: t(b[10]), rinci: t(b[11]), bukti: b[12] || 0, sat: t(b[13]) })),
      kode: d[2].map((k) => ({ sistem: k[0], kode: k[1], nama: t(k[2]), tipe: k[3], skor: k[4], mod: t(k[5]), non2010: k[6] })),
      mirip: d[3].map((m) => ({ id: m[0], sini: t(m[1]), sana: t(m[2]), skor: m[3], alasan: t(m[4]), batas: m.length > 5 ? t(m[5]) : '' })),
    };
  }

  /* ---------- daftar ---------- */
  function isiFilter() {
    const kat = $('f-kat');
    kat.insertAdjacentHTML('beforeend', S.meta.kategori.map((k, i) => '<option value="' + i + '">' + esc(k) + '</option>').join(''));
    $('f-tanda').insertAdjacentHTML('beforeend', TANDA.map((t) => '<option value="' + t.bit + '">' + esc(t.nama) + '</option>').join(''));
  }

  function hitungDaftar() {
    const v = S.view;
    const toks = v.q.trim().toLowerCase().split(/\s+/).filter(Boolean);
    const src = v.satu && S.tunggal ? S.multi.concat(S.tunggal) : S.multi;
    const kat = v.kat === '' ? -2 : +v.kat;
    let out = src.filter((r) => (kat === -2 || r.kat === kat) && (!v.tanda || (r.tanda & v.tanda)) && (!v.belum || !S.marks.has('k-' + r.id)) && (!v.scan || r.scan) && toks.every((t) => r.cari.includes(t)));
    if (toks.length) {
      const q = toks.join(' ');
      const rank = (r) => (r.tampil.toLowerCase() === q || (r.baku || '').toLowerCase() === q || S.anggotaPersis.get(r.id)?.has(q) ? 0 : 1);
      out.sort((a, b) => rank(a) - rank(b) || b.nrs - a.nrs || b.nb - a.nb);
    } else if (v.mode === 'antrean') {
      out = out.filter((r) => r.tanda & WARN).sort((a, b) => b.skor - a.skor || b.nrs - a.nrs);
    } else if (v.mode === 'ditinjau') {
      out = out.filter((r) => S.marks.has('k-' + r.id));
      const w = (r) => S.marks.get('k-' + r.id).waktu || '';
      out.sort((a, b) => w(b).localeCompare(w(a)));
    }
    return out;
  }

  function chipsTanda(t, max) {
    const on = TANDA.filter((x) => t & x.bit & WARN);
    const shown = on.slice(0, max).map((x) => '<span class="chip chip--cool">' + esc(x.nama) + '</span>');
    if (on.length > max) shown.push('<span class="chip">' + (on.length - max) + ' tanda lain</span>');
    return shown.join('');
  }

  function chipNilai(id) {
    const m = S.marks.get('k-' + id);
    return m ? '<span class="chip chip--amber">' + esc(m.nilai) + '</span>' : '';
  }

  function renderList() {
    S.order = hitungDaftar();
    const list = $('list');
    const v = S.view;
    const items = S.order.slice(0, v.shown);
    const st = $('list-status');
    if (!S.order.length) {
      const q = v.q.trim();
      const alasan = q ? 'Tidak ada konsep yang cocok dengan "' + q + '".' : v.mode === 'ditinjau' ? 'Belum ada konsep yang Anda nilai.' : 'Tidak ada konsep dengan saringan ini.';
      const saran = q && !v.satu ? 'Konsep yang hanya ada di 1 RS belum ikut dicari.' : 'Longgarkan saringan kategori atau tanda.';
      const aksi = q && !v.satu ? '<button class="btn" type="button" data-aksi="satu">Sertakan konsep 1 RS</button>' : '<button class="btn" type="button" data-aksi="reset">Hapus saringan</button>';
      list.innerHTML = '<li class="list-empty"><p>' + esc(alasan) + '</p><p>' + esc(saran) + '</p><div>' + aksi + '</div></li>';
      st.textContent = '0 konsep.';
      $('list-more').hidden = true;
      return;
    }
    const cur = S.cur && S.cur.id;
    list.innerHTML = items.map((r) => '<li><a class="item" href="#' + esc(r.id) + '" aria-current="' + (r.id === cur) + '"><span class="item__name">' + esc(r.tampil) + '</span>' + (r.baku && r.baku.toLowerCase() !== r.tampil.toLowerCase() ? '<span class="item__baku">' + esc(r.baku) + '</span>' : '') + '<span class="item__meta"><span>' + esc(S.meta.kategori[r.kat] || 'tanpa kategori') + '</span><span class="mono">' + nf(r.nrs) + NB + 'RS' + (r.scan ? ', ' + nf(r.scan) + NB + 'scan' : '') + '</span>' + chipsTanda(r.tanda, 2) + chipNilai(r.id) + '</span></a></li>').join('');
    const asal = v.q.trim() ? 'cocok dengan pencarian' : v.mode === 'antrean' ? 'bertanda, paling mencurigakan di atas' : v.mode === 'ditinjau' ? 'sudah Anda nilai, terbaru di atas' : 'urut jumlah RS';
    st.textContent = nf(S.order.length) + ' konsep ' + asal + (v.satu ? '' : ' (konsep di 2 RS atau lebih)') + '.';
    const more = $('list-more');
    more.hidden = S.order.length <= v.shown;
    more.textContent = 'Tampilkan ' + nf(Math.min(100, S.order.length - v.shown)) + ' lagi';
  }

  function tandaiAktif() {
    for (const a of $('list').querySelectorAll('.item')) a.setAttribute('aria-current', String(a.getAttribute('href') === '#' + (S.cur && S.cur.id)));
  }

  /* ---------- ringkasan ---------- */
  function stat(label, value, note) {
    return '<div><dt>' + esc(label) + '</dt><dd>' + value + (note ? '<small>' + esc(note) + '</small>' : '') + '</dd></div>';
  }

  function renderRingkasan() {
    const m = S.meta;
    const g = m.graf;
    const c = m.cakupan;
    const sc = c.scan;
    const dua = sc.rs - sc.rs_baru;
    $('stats-graf').innerHTML = stat('Node di graf penuh', nf(g.node), nf(c.dokumen_semua) + ' peraturan PDF teks dan ' + nf(sc.dokumen) + ' PDF scan')
      + stat('Relasi di graf penuh', nf(g.relasi))
      + stat('RS dalam penjelajah', nf(c.rs), nf(c.rs - sc.rs_baru) + ' dari PDF teks, ' + nf(sc.rs) + ' dari PDF scan')
      + stat('Konsep dalam penjelajah', nf(c.konsep), nf(c.konsep_2rs) + ' di antaranya ada di 2 RS atau lebih')
      + stat('Konsep di PDF scan', nf(sc.konsep), nf(sc.konsep_juga_teks) + ' di antaranya juga ada di PDF teks');
    $('cakupan').insertAdjacentHTML('beforeend', '<p>Dari PDF scan, yang tampil hanya baris yang angkanya yakin: ' + nf(sc.baris) + ' baris dari ' + nf(sc.rs) + ' RS' + (dua ? ' (' + nf(dua) + ' di antaranya juga punya PDF teks)' : '') + ', masing-masing dengan bukti kedua yang tertulis di tab Baris tarif. ' + nf(sc.perlu_dicek) + ' baris yang masih perlu dicek tidak dimuat.</p>'
      + '<p>Pemeriksaan bernama pendek (T3, T4, FT4, CD4, CA 125, LH, dan sejenisnya) yang dulu terlewat di PDF teks sekarang ikut: ' + nf(sc.nama_pendek.baris) + ' baris dari ' + nf(sc.nama_pendek.rs) + ' RS. Kode item buku tarif ("PPMPK90", "LAB 12") dilepas dari nama, dan baris yang isinya kode saja tidak dimuat.</p>'
      + '<p>Isi penjelajah: ' + nf(c.baris) + ' baris tarif dari ' + nf(c.dokumen) + ' dokumen. ' + nf(c.kunci_gold_dikeluarkan) + ' nama yang muncul di lembar gold pasangan disembunyikan' + (sc.nama_gold ? ', termasuk ' + nf(sc.nama_gold) + ' baris scan' : '') + '. Data dibuat ' + esc(m.dibuat) + ' dari ' + esc(m.versi_konsep) + '.</p>');
    renderDaftarScan();
    renderPecah(false);
    $('tbl-tanda').tBodies[0].innerHTML = TANDA.map((t, i) => '<tr><td data-l="Tanda"><span class="chip chip--cool">' + esc(t.nama) + '</span></td><td data-l="Artinya">' + esc(t.arti) + '</td><td data-l="Konsep di 2+ RS" class="num mono">' + nf(m.jumlah_tanda_2rs[i]) + '</td><td data-l="Aksi"><button class="btn btn--mini" type="button" data-tanda="' + t.bit + '">Saring daftar</button></td></tr>').join('');
    renderSkema();
    renderReviewSum();
  }

  /* pasangan "< N" dan "> N" yang dulu satu konsep: nama, RS, dan median di kelas yang sama */
  function renderPecah(semua) {
    const P = S.meta.batas.pasangan, AWAL = 12;
    const sisi = ([id, nama, n, med], k, judul) => td(judul, '<a href="#' + esc(id) + '">' + esc(nama) + '</a> <span class="mono muted">' + nf(n) + NB + 'RS</span>', 'wrap')
      + td('Median', med == null ? '<span class="muted">kelasnya beda</span>' : '<span class="mono">' + esc(rp(med)) + '</span>' + (S.meta.kelas[k] === 'Non-kelas' ? '' : '<br><span class="muted">kelas' + NB + esc(S.meta.kelas[k]) + '</span>'), 'num');
    $('tbl-pecah').tBodies[0].innerHTML = (semua ? P : P.slice(0, AWAL)).map(([a, b, k]) => '<tr>' + sisi(a, k, 'Di bawah batas') + sisi(b, k, 'Di atas batas') + '</tr>').join('');
    const [naik, setara, turun] = S.meta.batas.serumah;
    $('pecah-ket').textContent = 'Dulu tanda < dan > diabaikan saat nama dibandingkan, jadi dua ukuran bisa masuk satu konsep. Sekarang batas yang berbeda selalu menjadi konsep sendiri: ' + nf(P.length) + ' pasangan di penjelajah. Di RS dan kelas yang sama, ukuran di atas batas lebih mahal pada '
      + nf(naik) + ' dari ' + nf(naik + setara + turun) + ' perbandingan, sama pada ' + nf(setara) + ', dan lebih murah pada ' + nf(turun) + '. Median di tabel adalah median antar-RS, dan RS di kedua sisi bisa berbeda. Klik nama untuk membuka grafnya.';
    $('btn-pecah').hidden = P.length <= AWAL;
    $('btn-pecah').textContent = semua ? 'Tampilkan ' + AWAL + ' teratas saja' : 'Tampilkan semua ' + nf(P.length) + ' pasangan';
    $('btn-pecah').onclick = () => renderPecah(!semua);
  }

  function renderDaftarScan() {
    const baris = S.meta.cakupan.scan.daftar.map(([d, n]) => ({ dk: S.dok[d], rs: S.rs[S.dok[d][5]] || ['', '', '', ''], n })).sort((a, b) => a.rs[1].localeCompare(b.rs[1]) || a.dk[2].localeCompare(b.dk[2]));
    $('daftar-scan-judul').textContent = nf(baris.length) + ' buku tarif scan yang dimuat';
    $('daftar-scan').tBodies[0].innerHTML = baris.map(({ dk, rs, n }) => {
      const url = httpsOnly(dk[3]) || httpsOnly(dk[4]);
      const k = dk[0].split('-'), nama = k[0][0] + k[0].slice(1).toLowerCase() + NB + k.slice(-2).join('/');      /* PERBUP-MAROS-70-2021 -> Perbup 70/2021 */
      return '<tr>' + td('RS', esc(rs[1]), 'wrap') + td('Wilayah', esc([rs[2], rs[3]].filter(Boolean).join(', ')), 'muted wrap') + td('Tahun', esc(dk[2]), 'mono') + td('Baris tampil', nf(n), 'num mono')
        + td('PDF', url ? '<a href="' + esc(url) + '" target="_blank" rel="noopener" title="' + esc(dk[1]) + '">' + esc(nama) + '</a>' : esc(nama)) + '</tr>';
    }).join('');
  }

  function renderSkema() {
    const n = S.meta.graf.node_per_label;
    const r = S.meta.graf.relasi_per_jenis;
    const B = { Provinsi: [10, 30], KabKota: [190, 30], RS: [370, 30], Dokumen: [370, 190], Layanan: [550, 190], Konsep: [730, 190], Kode: [730, 356], KategoriStd: [550, 356], Bagian: [370, 356] };
    const W = 150, H = 58;
    const cx = (k) => B[k][0] + W / 2, cy = (k) => B[k][1] + H / 2;
    const edge = (a, b, rel, baru, lx, ly) => {
      const x1 = cx(a), y1 = cy(a), x2 = cx(b), y2 = cy(b);
      const dx = x2 - x1, dy = y2 - y1;
      const tA = Math.min(Math.abs(W / 2 / (dx || 1e-9)), Math.abs(H / 2 / (dy || 1e-9)));
      const sx = x1 + dx * tA, sy = y1 + dy * tA, ex = x2 - dx * tA, ey = y2 - dy * tA;
      const garis = '<line class="d-edge' + (baru ? ' d-edge--baru' : '') + '" x1="' + sx.toFixed(1) + '" y1="' + sy.toFixed(1) + '" x2="' + ex.toFixed(1) + '" y2="' + ey.toFixed(1) + '" marker-end="url(#' + (baru ? 'pa' : 'p') + ')"/>';
      if (lx === false) return garis;
      const lab = rel + ' ' + nf(r[rel] || 0);
      const tx = lx ?? (sx + ex) / 2, ty = ly ?? (sy + ey) / 2;
      const w = lab.length * 7.3 + 12;
      return garis
        + '<rect class="d-elabel-bg" x="' + (tx - w / 2).toFixed(1) + '" y="' + (ty - 9).toFixed(1) + '" width="' + w.toFixed(1) + '" height="17" rx="3"/>'
        + '<text class="d-elabel" x="' + tx.toFixed(1) + '" y="' + (ty + 4).toFixed(1) + '" text-anchor="middle">' + esc(lab) + '</text>';
    };
    const box = (k, label, baru) => '<rect class="d-box' + (baru ? ' d-box--baru' : '') + '" x="' + B[k][0] + '" y="' + B[k][1] + '" width="' + W + '" height="' + H + '" rx="8"/>'
      + '<text class="d-name" x="' + (B[k][0] + 14) + '" y="' + (B[k][1] + 24) + '">' + esc(label) + '</text>'
      + '<text class="d-count" x="' + (B[k][0] + 14) + '" y="' + (B[k][1] + 44) + '">' + nf(n[k] || 0) + ' node</text>';
    const ket = (y, t) => '<text class="d-elabel" x="10" y="' + y + '">' + esc(t) + '</text>';
    const svg = '<svg viewBox="0 0 890 430" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
      + '<defs><marker id="p" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path class="d-arrow" d="M0 0L10 5L0 10z"/></marker>'
      + '<marker id="pa" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path class="d-arrow d-arrow--baru" d="M0 0L10 5L0 10z"/></marker></defs>'
      + edge('KabKota', 'Provinsi', 'BAGIAN_DARI', false, 175, 14)
      + edge('RS', 'KabKota', 'DI_WILAYAH', false, 355, 14)
      + edge('Dokumen', 'RS', 'BERLAKU_UNTUK', false, 445, 136)
      + edge('Dokumen', 'Layanan', 'MENETAPKAN_TARIF', false, 535, 174)
      + edge('Layanan', 'Konsep', 'ANGGOTA_KONSEP', true, 715, 268)
      + edge('RS', 'Konsep', 'MENARIFKAN', true, 655, 126)
      + edge('Konsep', 'Kode', 'TAUTAN_KODE', true, 805, 302)
      + edge('Layanan', 'Kode', 'USULAN_KODE', false, false)
      + edge('Layanan', 'KategoriStd', 'KATEGORI', false, 618, 302)
      + edge('Layanan', 'Bagian', 'DI_BAGIAN', false, 480, 322)
      + box('Provinsi', 'Provinsi') + box('KabKota', 'Kab/kota') + box('RS', 'RS') + box('Dokumen', 'Dokumen') + box('Layanan', 'Layanan')
      + box('Konsep', 'Konsep', true) + box('Kode', 'Kode ICD/LOINC') + box('KategoriStd', 'Kategori') + box('Bagian', 'Bagian')
      + '<text class="d-count" x="10" y="150">Relasi lain</text>'
      + ket(174, 'USULAN_KODE ' + nf(r.USULAN_KODE || 0) + ', Layanan ke Kode')
      + ket(196, 'KANDIDAT_PADANAN ' + nf(r.KANDIDAT_PADANAN || 0) + ', Layanan ke Layanan')
      + ket(218, 'DIUBAH_OLEH ' + nf(r.DIUBAH_OLEH || 0) + ', DICABUT_OLEH ' + nf(r.DICABUT_OLEH || 0))
      + ket(240, 'KATEGORI juga dari Konsep')
      + '</svg>';
    $('skema').innerHTML = svg;
  }

  function renderReviewSum() {
    const k = [...S.marks.values()].filter((x) => x.jenis === 'konsep');
    const a = [...S.marks.values()].filter((x) => x.jenis === 'anggota');
    const c = (arr, v) => arr.filter((x) => x.nilai === v).length;
    $('review-stats').innerHTML = stat('Konsep dinilai', nf(k.length)) + stat('Benar', nf(c(k, 'benar'))) + stat('Salah gabung', nf(c(k, 'salah gabung'))) + stat('Ragu', nf(c(k, 'ragu'))) + stat('Anggota dinilai', nf(a.length), nf(c(a, 'salah')) + ' ditandai salah');
    const bar = $('bar-review');
    const total = S.marks.size;
    bar.textContent = total ? nf(k.length) + ' konsep dinilai' : 'Belum ada penilaian';
    bar.classList.toggle('has-review', total > 0);
  }

  /* ---------- kartu konsep ---------- */
  function setView(id) {
    for (const v of ['view-ringkasan', 'view-konsep', 'view-galat']) $(v).hidden = v !== id;
  }

  function route() {
    const h = decodeURIComponent(location.hash.slice(1));
    if (!S.meta) return;
    if (!h || h === 'ringkasan') {
      S.cur = null; S.D = null; S.D0 = null;
      tandaiAktif();
      setView('view-ringkasan');
      $('shell').dataset.view = h === 'ringkasan' ? 'detail' : 'list';
      document.title = 'Penjelajah graf tarif RSUD';
      return;
    }
    if (/^[A-Za-z0-9-]+$/.test(h)) bukaKonsep(h);
  }

  async function bukaKonsep(id) {
    let rec = S.byId.get(id);
    if (!rec && !S.tunggal) { try { await muatTunggal(); } catch (e) { /* status sudah ditulis */ } rec = S.byId.get(id); }
    setView('view-konsep');
    $('shell').dataset.view = 'detail';
    if (!rec) { renderTidakAda(id); return; }
    const baru = !S.cur || S.cur.id !== id;
    S.cur = rec; S.D = null; S.D0 = null; S.sidik = null;
    if (baru) S.paketPilih = null;
    aturTabPaket();
    tandaiAktif();
    if (baru && !narrow.matches) scrollTo({ top: 0 });
    document.title = rec.tampil + ', penjelajah graf tarif';
    $('h-konsep').textContent = rec.tampil;
    $('konsep-lead').textContent = 'Memuat rincian konsep.';
    $('stats-konsep').innerHTML = '';
    $('flags-konsep').innerHTML = '';
    $('sidik-svg').innerHTML = '';
    $('graf-svg').innerHTML = '';
    $('graf-cap').textContent = '';
    $('kelas-pick').innerHTML = '';
    $('sidik-cap').textContent = '';
    for (const p of document.querySelectorAll('.tabpanel')) if (p.id !== 'p-baris') p.innerHTML = '<div class="skel-block" aria-hidden="true"></div>';
    $('baris-isi').innerHTML = '<div class="skel-block" aria-hidden="true"></div>';
    isiVerdict();
    try {
      const sh = await shard(rec.shard);
      if (!S.cur || S.cur.id !== id) return;
      const d = sh.k[id];
      if (!d) throw new Error('konsep ' + id + ' tidak ada di berkas rincian');
      S.D0 = urai(sh.s, d);
      S.D = saringD(S.D0);
    } catch (e) {
      if (!S.cur || S.cur.id !== id) return;
      $('konsep-lead').textContent = 'Rincian konsep tidak bisa dimuat (' + e.message + ').';
      $('p-anggota').innerHTML = '<div class="empty"><p>Berkas rincian tidak terbaca. Periksa koneksi, lalu coba lagi.</p><div><button class="btn" type="button" data-aksi="ulang-konsep">Coba lagi</button></div></div>';
      pilihTab('anggota', false);
      return;
    }
    S.b = { rs: '', mem: '', tanda: false, page: 0 };
    renderKonsep();
    if (narrow.matches) { const h1 = $('h-konsep'); h1.tabIndex = -1; h1.focus({ preventScroll: false }); }
  }

  function renderTidakAda(id) {
    S.cur = null; S.D = null; S.D0 = null;
    aturTabPaket();
    $('h-konsep').textContent = 'Konsep tidak ditemukan';
    $('konsep-lead').textContent = 'Konsep ' + id + ' tidak ada di cakupan penjelajah (dokumen pengembangan). Kembali ke daftar dan cari dengan nama layanan.';
    $('stats-konsep').innerHTML = '';
    $('flags-konsep').innerHTML = '';
    for (const p of document.querySelectorAll('.tabpanel')) if (p.id !== 'p-baris') p.innerHTML = '';
    $('baris-isi').innerHTML = '';
    $('sidik-svg').innerHTML = '';
    $('sidik-cap').textContent = '';
    $('kelas-pick').innerHTML = '';
    $('graf-svg').innerHTML = '';
    $('graf-cap').textContent = 'Tidak ada graf: konsep ini tidak ada di cakupan penjelajah atau sudah digabung ke konsep lain. Cari namanya di daftar.';
  }

  const nrsOf = (id) => (S.byId.has(id) ? S.byId.get(id).nrs : 1);      /* konsep 1 RS baru dimuat bila diminta */

  function renderKonsep() {
    const r = S.cur, D = S.D;
    const kat = S.meta.kategori[r.kat] || 'tanpa kategori';
    $('konsep-lead').textContent = (r.baku && r.baku.toLowerCase() !== r.tampil.toLowerCase() ? 'Nama baku: ' + r.baku + '. ' : '') + 'Kategori ' + kat + '. Id konsep ' + r.id + '.';
    const lain = D.mirip.filter((m) => m.batas);
    $('batas-lain').hidden = !lain.length;
    $('batas-lain').innerHTML = lain.length ? 'Batas ukuran lain layanan ini: ' + lain.map((m) => '<a href="#' + esc(m.id) + '">' + esc(m.batas.replace(/ /g, NB)) + '</a>' + NB + '(' + nf(nrsOf(m.id)) + NB + 'RS)').join(', ') + '.' : '';
    const kelasDom = pilihKelasAwal();
    const saring = S.tahun || S.sumber;
    const rasio = saring ? rasioKelas(kelasDom) : r.rasio;
    const rsScan = new Set(D.baris.filter((b) => b.bukti).map((b) => b.rs)).size;
    $('stats-konsep').innerHTML = stat('RS', nf(saring ? new Set(D.baris.map((b) => b.rs)).size : r.nrs), [saring ? 'sesuai saringan' : '', rsScan && S.sumber !== 'scan' ? nf(rsScan) + ' dari PDF scan' : ''].filter(Boolean).join(', '))
      + stat('Nama anggota', nf(saring ? D.anggota.filter((a) => a.nb > 0).length : D.anggota.length)) + stat('Baris tarif', nf(D.baris.length))
      + stat('Rasio harga p90/p10', rasio == null ? 'kurang data' : dec(rasio, 2), rasio == null ? 'butuh 3 RS di satu kelas' : 'kelas ' + (S.meta.kelas[kelasDom] || ''));
    const on = TANDA.filter((t) => r.tanda & t.bit);
    $('flags-konsep').innerHTML = '<h2>Tanda otomatis</h2>' + (on.length
      ? '<ul class="flag-list">' + on.map((t) => '<li><span><span class="chip chip--cool">' + esc(t.nama) + '</span></span><p>' + esc(t.arti) + ' ' + esc(t.cek) + '</p></li>').join('') + '</ul>'
      : '<p class="flags__none">Tidak ada tanda otomatis. Tetap periksa nama anggota dan sidik harga.</p>');
    S.kelas = kelasDom;
    isiSumber();
    gambarGraf();
    renderKelasPick();
    renderSidik();
    const cnt = { anggota: D.anggota.length, rs: new Set(D.baris.map((b) => b.rs)).size, baris: D.baris.length, kode: D.kode.length, mirip: D.mirip.length };
    for (const [k, n] of Object.entries(cnt)) { const t = $('tab-' + k); t.innerHTML = esc(t.textContent.replace(/\s*\d[\d.]*$/, '')) + '<span class="tab-n">' + nf(n) + '</span>'; }
    isiBarisFilter();
    renderTab();
  }

  /* ---------- penilaian ---------- */
  function isiVerdict() {
    const m = S.cur ? S.marks.get('k-' + S.cur.id) : null;
    for (const v of NILAI) { const el = document.querySelector('#verdict input[value="' + v + '"]'); el.checked = !!m && m.nilai === v; }
    $('catatan').value = m ? m.catatan || '' : '';
    $('verdict-status').textContent = m ? 'Dinilai ' + waktuLokal(m.waktu) + '.' : 'Belum dinilai.';
    $('btn-hapus').disabled = !m;
  }

  const waktuLokal = (iso) => { try { const d = new Date(iso); return d.toLocaleDateString('id-ID', { day: 'numeric', month: 'short' }) + ' pukul ' + d.toLocaleTimeString('id-ID', { hour: '2-digit', minute: '2-digit' }); } catch (e) { return ''; } };

  function fnv(s) { let h = 0x811c9dc5; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 0x01000193); } return (h >>> 0).toString(16).padStart(8, '0'); }

  function bacaLokal() {
    try { const raw = localStorage.getItem(LS_KEY); const arr = raw ? JSON.parse(raw) : []; return new Map(arr.map((x) => [x.kunci_tinjau, x])); } catch (e) { return new Map(); }
  }
  function tulisLokal() {
    try { localStorage.setItem(LS_KEY, JSON.stringify([...S.marks.values()])); return true; } catch (e) { return false; }
  }

  function simpan(key, rec) {
    if (rec) S.marks.set(key, rec); else S.marks.delete(key);
    const kini = S.cur && key === 'k-' + S.cur.id;
    if (S.store === 'db' && S.db) {
      const prev = S.pending.get(key) || Promise.resolve();
      const next = prev.then(() => (rec ? S.db.doc('tinjauan/' + key).set(rec) : S.db.doc('tinjauan/' + key).delete()))
        .then(() => { if (kini) $('verdict-status').textContent = rec ? 'Tersimpan di database artefak, ' + waktuLokal(rec.waktu) + '.' : 'Penilaian dihapus.'; })
        .catch((e) => { const st = kini ? $('verdict-status') : $('salin-status'); st.textContent = 'Gagal menyimpan ke database (' + (e && e.message ? e.message : 'tanpa keterangan') + '). Coba lagi sebentar lagi.'; });
      S.pending.set(key, next);
    } else {
      const ok = tulisLokal();
      if (kini) $('verdict-status').textContent = ok ? (rec ? 'Tersimpan di peramban ini, ' + waktuLokal(rec.waktu) + '.' : 'Penilaian dihapus.') : 'Peramban ini tidak mengizinkan penyimpanan. Salin penilaian sebagai CSV sebelum menutup halaman.';
    }
    renderReviewSum();
    if (S.view.mode === 'ditinjau' || S.view.belum) renderList(); else tandaiChipList(key);
  }

  function tandaiChipList(key) {
    if (!key.startsWith('k-')) return;
    const id = key.slice(2);
    const a = $('list').querySelector('.item[href="#' + CSS.escape(id) + '"] .item__meta');
    if (!a) return;
    a.querySelector('.chip--amber')?.remove();
    a.insertAdjacentHTML('beforeend', chipNilai(id));
  }

  function simpanKonsep() {
    if (!S.cur) return;
    const sel = document.querySelector('#verdict input[name="nilai"]:checked');
    const catatan = $('catatan').value.trim();
    const key = 'k-' + S.cur.id;
    if (!sel && !catatan) { if (S.marks.has(key)) simpan(key, null); return; }
    simpan(key, { kunci_tinjau: key, jenis: 'konsep', konsep_id: S.cur.id, nama_konsep: S.cur.tampil, kunci: '', nilai: sel ? sel.value : 'ragu', catatan, waktu: new Date().toISOString() });
    $('btn-hapus').disabled = false;
  }

  function simpanAnggota(i, nilai) {
    const a = S.D.anggota[i];
    const key = 'a-' + S.cur.id + '-' + fnv(a.kunci);
    const lama = S.marks.get(key);
    if (lama && lama.nilai === nilai) simpan(key, null);
    else simpan(key, { kunci_tinjau: key, jenis: 'anggota', konsep_id: S.cur.id, nama_konsep: S.cur.tampil, kunci: a.kunci, nilai, catatan: '', waktu: new Date().toISOString() });
    renderTab();
  }

  async function siapkanPenyimpanan() {
    const lokal = bacaLokal();
    const pakaiLokal = (pesan) => {
      if (S.store === 'db') return;
      S.store = 'lokal';
      for (const [k, v] of lokal) if (!S.marks.has(k)) S.marks.set(k, v);
      $('review-store').textContent = pesan;
      segarkanPenilaian();
    };
    if (!window.claude || typeof window.claude.use !== 'function') { pakaiLokal('Penilaian disimpan di peramban ini saja. Gunakan Salin penilaian (CSV) untuk mengirimnya ke Claude.'); return; }
    $('review-store').textContent = 'Menghubungkan ke database artefak.';
    const timer = setTimeout(() => pakaiLokal('Database artefak belum menjawab, jadi penilaian disimpan di peramban ini. Salin sebagai CSV bila perlu.'), 10000);
    let db = null;
    try { db = await window.claude.use('db'); } catch (e) { db = null; }
    if (!db) { clearTimeout(timer); pakaiLokal('Database artefak tidak tersedia di tampilan ini, jadi penilaian disimpan di peramban ini. Salin sebagai CSV bila perlu.'); return; }
    S.db = db;
    try {
      db.collection('tinjauan').onSnapshot((snap) => {
        clearTimeout(timer);
        const m = new Map();
        for (const d of snap.docs) { const x = d.data(); if (x && x.kunci_tinjau) m.set(x.kunci_tinjau, x); }
        if (S.store === 'lokal') for (const [k, v] of S.marks) if (!m.has(k)) m.set(k, v);
        S.store = 'db';
        S.marks = m;
        $('review-store').textContent = 'Penilaian tersimpan di database artefak ini, jadi Claude bisa membacanya untuk memperbaiki graf.';
        segarkanPenilaian();
      }, (err) => { clearTimeout(timer); S.db = null; pakaiLokal('Database artefak menolak akses (' + (err && err.message ? err.message : 'tanpa keterangan') + '), jadi penilaian disimpan di peramban ini.'); });
    } catch (e) { clearTimeout(timer); S.db = null; pakaiLokal('Database artefak tidak bisa dipakai, jadi penilaian disimpan di peramban ini.'); }
  }

  function segarkanPenilaian() {
    renderReviewSum();
    renderList();
    if (S.cur) { const fokus = document.activeElement && document.activeElement.id === 'catatan'; if (!fokus) isiVerdict(); if (S.D && S.tab === 'anggota') renderTab(); }
  }

  function csv() {
    const q = (x) => { const s = String(x ?? ''); return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; };
    const head = ['jenis', 'konsep_id', 'nama_konsep', 'kunci', 'nilai', 'catatan', 'waktu'];
    const rows = [...S.marks.values()].sort((a, b) => (a.konsep_id + a.jenis).localeCompare(b.konsep_id + b.jenis));
    return [head.join(',')].concat(rows.map((r) => head.map((h) => q(r[h])).join(','))).join('\n');
  }

  async function salinCsv() {
    const text = csv();
    const st = $('salin-status');
    if (!S.marks.size) { st.textContent = 'Belum ada penilaian untuk disalin.'; return; }
    try { await navigator.clipboard.writeText(text); st.textContent = nf(S.marks.size) + ' penilaian disalin sebagai CSV. Tempel ke percakapan dengan Claude.'; $('csv-out').hidden = true; }
    catch (e) { const t = $('csv-out'); t.hidden = false; t.value = text; t.focus(); t.select(); st.textContent = 'Peramban menolak menyalin otomatis. Teks CSV sudah dipilih di bawah: salin dengan Ctrl+C.'; }
  }

  /* ---------- sidik harga ---------- */
  function rowsDasar() {
    const totalI = S.meta.komponen.indexOf('total');
    return S.D.baris.filter((b) => b.komp === totalI && !b.vari);
  }

  function pilihKelasAwal() {
    const per = new Map();
    for (const b of rowsDasar()) { if (!per.has(b.kel)) per.set(b.kel, new Set()); per.get(b.kel).add(b.rs); }
    let best = -1, n = -1;
    for (const [k, s] of per) if (s.size > n) { best = k; n = s.size; }
    return best;
  }

  function renderKelasPick() {
    const per = new Map();
    for (const b of rowsDasar()) { if (!per.has(b.kel)) per.set(b.kel, new Set()); per.get(b.kel).add(b.rs); }
    const opts = [...per.entries()].sort((a, b) => b[1].size - a[1].size);
    if (opts.length < 2) { $('kelas-pick').innerHTML = ''; return; }
    const lbl = (k, n) => esc(S.meta.kelas[k] || 'tanpa kelas') + ' <span class="mono">' + nf(n) + NB + 'RS</span>';
    const utama = opts.slice(0, 6);
    const lain = opts.slice(6);
    if (!utama.some(([k]) => k === S.kelas)) { const i = lain.findIndex(([k]) => k === S.kelas); if (i >= 0) utama.push(lain.splice(i, 1)[0]); }
    $('kelas-pick').innerHTML = utama.map(([k, s]) => '<button class="btn btn--mini" type="button" data-kelas="' + k + '" aria-pressed="' + (k === S.kelas) + '">' + lbl(k, s.size) + '</button>').join('')
      + (lain.length ? '<label class="visually-hidden" for="kelas-lain">Kelas lain</label><select class="input" id="kelas-lain" data-langsung><option value="">' + nf(lain.length) + ' kelas lain</option>' + lain.map(([k, s]) => '<option value="' + k + '">' + esc(S.meta.kelas[k] || 'tanpa kelas') + ', ' + nf(s.size) + ' RS</option>').join('') + '</select>' : '');
  }

  function hitungSidik() {
    const per = new Map();
    for (const b of rowsDasar()) {
      if (b.kel !== S.kelas) continue;
      const k = b.mem + '|' + b.rs;
      if (!per.has(k)) per.set(k, { mem: b.mem, rs: b.rs, h: [], bad: false, scan: 0 });
      const p = per.get(k);
      p.h.push(b.harga);
      if (b.fb & 1) p.bad = true;
      if (b.bukti) p.scan++;
    }
    const pts = [...per.values()].map((p) => ({ ...p, v: median(p.h) }));
    const byMem = new Map();
    for (const p of pts) { if (!byMem.has(p.mem)) byMem.set(p.mem, []); byMem.get(p.mem).push(p); }
    const rows = [...byMem.entries()].map(([mem, ps]) => ({ mem, ps, med: median(ps.map((p) => p.v)) })).sort((a, b) => b.ps.length - a.ps.length);
    const perRs = new Map();
    for (const p of pts) { if (!perRs.has(p.rs)) perRs.set(p.rs, []); perRs.get(p.rs).push(p.v); }
    const all = [...perRs.values()].map((a) => median(a));
    return { pts, rows, allMed: all.length ? median(all) : null, nRs: perRs.size };
  }

  function ticks(lo, hi) {
    const out = [];
    for (let k = Math.floor(Math.log10(lo)); k <= Math.ceil(Math.log10(hi)); k++) for (const m of [1, 2, 5]) { const v = m * 10 ** k; if (v >= lo && v <= hi) out.push({ v, m }); }
    let t = out;
    if (t.length > 6) t = out.filter((x) => x.m !== 2);
    if (t.length > 6) t = out.filter((x) => x.m === 1);
    return t.map((x) => x.v);
  }

  function renderSidik() {
    S.sidik = hitungSidik();
    gambarSidik();
  }

  function gambarSidik() {
    const svg = $('sidik-svg');
    const sd = S.sidik;
    if (!sd || !S.D) return;
    const W = Math.max(300, Math.round(svg.getBoundingClientRect().width || svg.parentNode.clientWidth || 600));
    const r = S.cur;
    if (!sd.pts.length) {
      svg.setAttribute('viewBox', '0 0 ' + W + ' 60');
      svg.innerHTML = '<text class="c-empty" x="0" y="34">Tidak ada harga total tanpa varian untuk konsep ini. Lihat tab Baris tarif.</text>';
      $('sidik-cap').textContent = '';
      svg.setAttribute('aria-label', 'Sidik harga kosong: tidak ada harga total tanpa varian.');
      return;
    }
    const MAXR = 12;
    const rows = sd.rows.slice(0, MAXR);
    const tumpuk = W < 560;   /* layar sempit: nama di atas barisan titiknya */
    const labelW = tumpuk ? 0 : Math.min(260, Math.round(W * 0.36));
    const rowH = tumpuk ? 54 : 36, top = 26, bottom = 26;
    const H = top + rows.length * rowH + bottom;
    const vals = sd.pts.map((p) => p.v).filter((v) => v > 0);
    let lo = Math.min(...vals) / 1.5, hi = Math.max(...vals) * 1.5;
    if (hi / lo < 8) { const m = Math.sqrt(lo * hi); lo = m / 2.9; hi = m * 2.9; }
    const x0 = tumpuk ? 12 : labelW + 16, x1 = W - 12;
    const X = (v) => x0 + (Math.log10(Math.max(v, lo)) - Math.log10(lo)) / (Math.log10(hi) - Math.log10(lo)) * (x1 - x0);
    const nama = (mem) => (mem >= 0 && S.D.anggota[mem] ? S.D.anggota[mem].kunci : 'tanpa nama');
    const maxC = tumpuk ? Math.max(12, Math.floor((W - 48) / 7)) : Math.max(8, Math.floor((labelW - 52) / 7));
    let g = '';
    rows.forEach((row, i) => { if (i % 2 === 0) g += '<rect class="c-band" x="0" y="' + (top + i * rowH) + '" width="' + W + '" height="' + rowH + '"/>'; });
    let lastX = -1e9;
    for (const t of ticks(lo, hi)) {
      if (X(t) - lastX < 64) continue;
      lastX = X(t);
      const x = X(t).toFixed(1);
      g += '<line class="c-grid" x1="' + x + '" y1="' + (top - 4) + '" x2="' + x + '" y2="' + (H - bottom + 4) + '"/><text class="c-tick" x="' + x + '" y="' + (H - 6) + '" text-anchor="middle">' + esc(rpPendek(t)) + '</text>';
    }
    if (sd.allMed) {
      const x = X(sd.allMed).toFixed(1);
      g += '<line class="c-all" x1="' + x + '" y1="' + (top - 8) + '" x2="' + x + '" y2="' + (H - bottom + 4) + '"/><text class="c-all-label" x="' + x + '" y="' + (top - 12) + '" text-anchor="middle">median semua RS ' + esc(rpPendek(sd.allMed)) + '</text>';
    }
    rows.forEach((row, i) => {
      const cy = tumpuk ? top + i * rowH + 36 : top + i * rowH + rowH / 2;
      const ly = tumpuk ? top + i * rowH + 15 : cy + 4;
      const nm = nama(row.mem);
      g += '<text class="c-row" x="' + (tumpuk ? 4 : 0) + '" y="' + ly + '"><title>' + esc(nm) + '</title>' + esc(potong(nm, maxC)) + '</text>';
      g += '<text class="c-row-n" x="' + (tumpuk ? W - 8 : labelW) + '" y="' + ly + '" text-anchor="end">' + nf(row.ps.length) + '</text>';
      for (const p of row.ps) {
        const j = ((p.rs * 2654435761) % 13) - 6;
        const rsn = S.rs[p.rs] ? S.rs[p.rs][1] : 'RS';
        g += '<circle class="c-dot' + (p.bad ? ' c-dot--bad' : '') + (p.scan === p.h.length ? ' c-dot--scan' : '') + '" cx="' + X(p.v).toFixed(1) + '" cy="' + (cy + j * 0.9).toFixed(1) + '" r="4.5" data-rs="' + p.rs + '" data-mem="' + row.mem + '"><title>' + esc(rsn + ': ' + rp(p.v) + (p.bad ? ', pencilan' : '') + labelScan(p.scan, p.h.length)) + '</title></circle>';
      }
      const mx = X(row.med).toFixed(1);
      g += '<line class="c-med" x1="' + mx + '" y1="' + (cy - 11) + '" x2="' + mx + '" y2="' + (cy + 11) + '"/>';
    });
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
    svg.innerHTML = g;
    const kel = S.meta.kelas[S.kelas] || 'tanpa kelas';
    const sisa = sd.rows.length - rows.length;
    const nBad = sd.pts.filter((p) => p.bad).length;
    svg.setAttribute('aria-label', 'Sidik harga ' + r.tampil + ', kelas ' + kel + ': ' + sd.nRs + ' RS, median ' + (sd.allMed ? rp(sd.allMed) : 'tidak ada') + '.');
    $('sidik-cap').textContent = 'Kelas ' + kel + ': ' + nf(sd.nRs) + ' RS punya harga. Garis tegak di tiap baris adalah median nama itu; angka di samping nama adalah jumlah RS.' + (sd.pts.some((p) => p.scan === p.h.length) ? ' Titik berongga: harga dari PDF scan.' : '') + (nBad ? ' Titik merah: ' + nf(nBad) + ' harga pencilan.' : '') + (sisa > 0 ? ' ' + nf(sisa) + ' nama lain ada di tab Anggota.' : '') + ' Klik titik untuk melihat barisnya.';
  }

  /* ---------- graf lingkungan ---------- */
  function gambarGraf() {
    const svg = $('graf-svg');
    const D = S.D, r = S.cur;
    if (!D || !r) return;
    const W = Math.max(300, Math.round(svg.getBoundingClientRect().width || svg.parentNode.clientWidth || 700));
    const lebar = W >= 760;
    const H = lebar ? Math.min(640, Math.max(460, Math.round(W * 0.6))) : Math.round(W * 1.02);
    const sisi = lebar ? Math.min(230, Math.round(W * 0.22)) : 0;
    const cx = W / 2, cy = H / 2;
    const R = Math.min((W - 2 * sisi) / 2 - 30, H / 2 - 34);
    const R1 = R * 0.44, R2 = R * 0.96;
    if (!D.baris.length) {
      svg.innerHTML = '';
      $('graf-cap').textContent = 'Tidak ada baris tarif konsep ini dengan saringan yang dipilih. Ubah pilihan ' + [S.sumber ? 'sumber' : '', S.tahun ? 'tahun' : ''].filter(Boolean).join(' atau ') + ' di atas.';
      return;
    }
    const urut = D.anggota.map((a, i) => ({ i, a })).filter((x) => x.a.nb > 0).sort((x, y) => y.a.nrs - x.a.nrs || y.a.nb - x.a.nb);
    const MAXA = lebar ? 11 : 7;
    const tampak = urut.slice(0, MAXA), lain = urut.slice(MAXA);
    const kOf = new Map(tampak.map((x, k) => [x.i, k]));
    const kLain = lain.length ? tampak.length : -1;
    const nM = tampak.length + (lain.length ? 1 : 0);
    const rsMem = new Map(), rsBad = new Set(), rsN = new Map();
    for (const b of D.baris) {
      const k = kOf.has(b.mem) ? kOf.get(b.mem) : kLain;
      if (k < 0) continue;
      if (!rsMem.has(b.rs)) rsMem.set(b.rs, new Map());
      const m = rsMem.get(b.rs);
      m.set(k, (m.get(k) || 0) + 1);
      if (b.fb & 3) rsBad.add(b.rs);
      const n = rsN.get(b.rs) || [0, 0];
      n[0] += b.bukti ? 1 : 0; n[1]++;
      rsN.set(b.rs, n);
    }
    const hanyaScan = (rs) => rsN.get(rs)[0] === rsN.get(rs)[1];
    const rsList = [...rsMem.entries()].map(([rs, m]) => {
      let prim = 0, n = -1;
      for (const [k, c] of m) if (c > n) { n = c; prim = k; }
      return { rs, prim, mems: [...m.keys()] };
    });
    const per = Array.from({ length: nM }, () => []);
    for (const x of rsList) per[x.prim].push(x);
    for (const p of per) p.sort((a, b) => (S.rs[a.rs]?.[1] || '').localeCompare(S.rs[b.rs]?.[1] || ''));
    const N = Math.max(1, rsList.length);
    const minU = Math.max(1, (N * 0.9) / Math.max(1, nM));
    const unit = per.map((p) => Math.max(p.length, minU));
    const tot = unit.reduce((a, b) => a + b, 0);
    let a0 = -Math.PI / 2 - (unit[0] / tot) * Math.PI;
    const sektor = unit.map((u) => { const s = { mulai: a0, lebar: (u / tot) * 2 * Math.PI }; a0 += s.lebar; return s; });
    const pos = (ang, rad) => [cx + rad * Math.cos(ang), cy + rad * Math.sin(ang)];
    const mPos = sektor.map((s) => pos(s.mulai + s.lebar / 2, R1));
    const rsPos = new Map();
    per.forEach((p, k) => p.forEach((x, j) => rsPos.set(x.rs, pos(sektor[k].mulai + (sektor[k].lebar * (j + 0.5)) / p.length, R2 - (p.length > 40 ? (j % 2) * 9 : 0)))));
    const f = (v) => v.toFixed(1);
    let e = '', nd = '', tx = '';
    /* kotak label yang sudah ditulis, supaya nama RS (graf kecil) tidak menimpanya */
    const kotak = [];
    const catat = (x, y, lebarTeks, ujung) => { const x1 = ujung === 'end' ? x - lebarTeks : ujung === 'middle' ? x - lebarTeks / 2 : x; kotak.push([x1, y - 11, x1 + lebarTeks, y + 5]); };
    const bebas = (x1, y, lebarTeks) => !kotak.some((k) => x1 < k[2] + 4 && x1 + lebarTeks > k[0] - 4 && y - 10 < k[3] && y + 4 > k[1]);
    for (const x of rsList) {
      const [rx, ry] = rsPos.get(x.rs);
      for (const k of x.mems) e += '<line class="g-e" data-m="' + k + '" data-r="' + x.rs + '" x1="' + f(rx) + '" y1="' + f(ry) + '" x2="' + f(mPos[k][0]) + '" y2="' + f(mPos[k][1]) + '"/>';
    }
    mPos.forEach(([mx, my], k) => { e += '<line class="g-e g-e--inti" data-m="' + k + '" x1="' + f(cx) + '" y1="' + f(cy) + '" x2="' + f(mx) + '" y2="' + f(my) + '"/>'; });
    // kode (kiri) dan konsep mirip (kanan)
    const kode = lebar ? D.kode.slice(0, 6) : [];
    const batas = lebar ? D.mirip.filter((m) => m.batas) : [];
    const mirip = lebar ? D.mirip.filter((m) => !m.batas).slice(0, 6 - batas.length) : [];
    const pinfo = lebar ? paketOf(r.id) : null;
    const pk = !pinfo ? [] : pinfo.sbg.length
      ? S.paket.p[pinfo.sbg[0]].isi.map(([k, n]) => ({ ke: S.byId.has(k) ? k : '', n, p: pinfo.sbg[0] }))
      : pinfo.isi.slice(0, 5).map((p) => ({ ke: '', n: S.paket.p[p].n, p }));
    const pkJudul = pinfo && pinfo.sbg.length ? 'Isi paket' : 'Dalam paket';
    const kolom = (n, x) => Array.from({ length: n }, (_, j) => [x, cy + (j - (n - 1) / 2) * Math.min(56, (H - 80) / Math.max(1, n))]);
    const celah = kode.length && pk.length ? 1 : 0;
    const kiri = kolom(kode.length + celah + pk.length, 18);
    const kPos = kiri.slice(0, kode.length), pPos = kiri.slice(kode.length + celah), kanan0 = kolom(batas.length + (batas.length && mirip.length ? 1 : 0) + mirip.length, W - 18);
    const bPos = kanan0.slice(0, batas.length), qPos = kanan0.slice(kanan0.length - mirip.length);
    const lengkung = (x1, y1, x2, y2) => 'M' + f(x1) + ' ' + f(y1) + ' Q' + f((x1 + x2) / 2) + ' ' + f(y1) + ' ' + f(x2) + ' ' + f(y2);
    kPos.forEach(([x, y]) => { e += '<path class="g-e g-e--kode" d="' + lengkung(x, y, cx, cy) + '"/>'; });
    pPos.forEach(([x, y]) => { e += '<path class="g-e g-e--paket" d="' + lengkung(x, y, cx, cy) + '"/>'; });
    bPos.forEach(([x, y]) => { e += '<path class="g-e g-e--batas" d="' + lengkung(x, y, cx, cy) + '"/>'; });
    qPos.forEach(([x, y]) => { e += '<path class="g-e g-e--mirip" d="' + lengkung(x, y, cx, cy) + '"/>'; });
    // node RS
    for (const x of rsList) {
      const [rx, ry] = rsPos.get(x.rs);
      const nama = S.rs[x.rs] ? S.rs[x.rs][1] : 'RS';
      nd += '<circle class="g-node g-rs' + (rsBad.has(x.rs) ? ' g-rs--bad' : '') + (hanyaScan(x.rs) ? ' g-rs--scan' : '') + '" data-r="' + x.rs + '" cx="' + f(rx) + '" cy="' + f(ry) + '" r="4.5"><title>' + esc(nama + (rsBad.has(x.rs) ? ', ada baris bertanda' : '') + labelScan(...rsN.get(x.rs))) + '</title></circle>';
    }
    // node anggota
    mPos.forEach(([mx, my], k) => {
      const isLain = k === kLain;
      const a = isLain ? null : tampak[k].a;
      const nm = isLain ? nf(lain.length) + ' nama lain' : a.kunci.split(' | ')[0];
      const nrs = isLain ? lain.reduce((s, x) => s + x.a.nrs, 0) : a.nrs;
      const rad = 7 + Math.min(9, Math.sqrt(nrs) * 1.2);
      nd += '<circle class="g-node g-anggota" data-m="' + k + '" data-i="' + (isLain ? -1 : tampak[k].i) + '" cx="' + f(mx) + '" cy="' + f(my) + '" r="' + f(rad) + '" tabindex="0" role="button" aria-label="' + esc(nm + ', ' + nrs + ' RS. Lihat barisnya') + '"><title>' + esc(nm + ': ' + nrs + ' RS') + '</title></circle>';
      const ang = Math.atan2(my - cy, mx - cx), kanan = Math.cos(ang) >= 0;
      if (nM > 5) {          /* label diputar searah jari-jari supaya nama yang berdekatan tidak bertumpuk */
        const lx = mx + (rad + 5) * Math.cos(ang), ly = my + (rad + 5) * Math.sin(ang);
        const deg = (ang * 180) / Math.PI + (kanan ? 0 : 180);
        for (let d = 0; d <= Math.min(nm.length, lebar ? 28 : 18) * 6.6; d += 8) kotak.push([lx + d * Math.cos(ang) - 6, ly + d * Math.sin(ang) - 6, lx + d * Math.cos(ang) + 6, ly + d * Math.sin(ang) + 6]);
        tx += '<text class="g-t" x="' + f(lx) + '" y="' + f(ly) + '" dy="4" text-anchor="' + (kanan ? 'start' : 'end') + '" transform="rotate(' + f(deg) + ' ' + f(lx) + ' ' + f(ly) + ')">' + esc(potong(nm, lebar ? 28 : 18)) + '</text>';
      } else {
        const lx = mx + (kanan ? rad + 5 : -rad - 5), ly = my + (Math.sin(ang) > 0.5 ? rad + 12 : Math.sin(ang) < -0.5 ? -rad - 4 : 4);
        catat(lx, ly, Math.min(nm.length, lebar ? 28 : 18) * 6.6, kanan ? 'start' : 'end');
        tx += '<text class="g-t" x="' + f(lx) + '" y="' + f(ly) + '" text-anchor="' + (kanan ? 'start' : 'end') + '">' + esc(potong(nm, lebar ? 28 : 18)) + '</text>';
      }
    });
    // pusat
    nd += '<circle class="g-pusat" cx="' + f(cx) + '" cy="' + f(cy) + '" r="20"><title>' + esc(r.tampil + ': konsep ' + r.id) + '</title></circle>';
    catat(cx, cy + 38, Math.min(r.tampil.length, 30) * 7.4, 'middle');
    tx += '<text class="g-t g-t--pusat" x="' + f(cx) + '" y="' + f(cy + 38) + '" text-anchor="middle">' + esc(potong(r.tampil, 30)) + '</text>';
    // kode dan konsep mirip
    if (kode.length) tx += '<text class="g-t g-t--judul" x="10" y="' + f(kPos[0][1] - 26) + '">Kode</text>';
    kode.forEach((k, j) => {
      const [x, y] = kPos[j];
      nd += '<rect class="g-node g-kode" data-kode="1" x="' + f(x - 7) + '" y="' + f(y - 7) + '" width="14" height="14" rx="3" tabindex="0" role="button" aria-label="' + esc(k.sistem + ' ' + k.kode + ', ' + k.tipe + '. Buka tab Kode') + '"><title>' + esc(k.sistem + ' ' + k.kode + ' (' + k.tipe + '): ' + k.nama) + '</title></rect>';
      catat(x + 12, y + 4, (k.kode + ' ' + k.tipe).length * 6.6);
      tx += '<text class="g-t g-t--sisi" x="' + f(x + 12) + '" y="' + f(y + 4) + '">' + esc(k.kode + ' ' + k.tipe) + '</text>';
    });
    if (pk.length) tx += '<text class="g-t g-t--judul" x="10" y="' + f(pPos[0][1] - 22) + '">' + pkJudul + '</text>';
    pk.forEach((q, j) => {
      const [x, y] = pPos[j];
      const aksi = q.ke ? ' data-ke="' + esc(q.ke) + '" aria-label="' + esc('Buka konsep ' + q.n) + '"' : ' data-paket="' + esc(q.p) + '" aria-label="' + esc('Harga gabungan paket ' + q.n + '. Buka tab Paket') + '"';
      nd += '<path class="g-node g-paket"' + aksi + ' d="M' + f(x) + ' ' + f(y - 8) + ' L' + f(x + 8) + ' ' + f(y) + ' L' + f(x) + ' ' + f(y + 8) + ' L' + f(x - 8) + ' ' + f(y) + ' Z" tabindex="0" role="button"><title>' + esc(q.n) + '</title></path>';
      catat(x + 13, y + 4, Math.min(q.n.length, 26) * 6.6);
      tx += '<text class="g-t g-t--sisi" x="' + f(x + 13) + '" y="' + f(y + 4) + '">' + esc(potong(q.n, 26)) + '</text>';
    });
    if (batas.length) tx += '<text class="g-t g-t--judul" x="' + f(W - 10) + '" y="' + f(bPos[0][1] - 22) + '" text-anchor="end">Batas lain</text>';
    batas.forEach((m, j) => {
      const [x, y] = bPos[j];
      const nm = m.sana + ', ' + nf(nrsOf(m.id)) + ' RS';
      nd += '<circle class="g-node g-batas" data-ke="' + esc(m.id) + '" cx="' + f(x) + '" cy="' + f(y) + '" r="8" tabindex="0" role="button" aria-label="' + esc('Buka konsep ' + nm) + '"><title>' + esc(nm + '. ' + m.alasan) + '</title></circle>';
      const lbl = m.batas + ' (' + nf(nrsOf(m.id)) + ' RS)';
      catat(x - 13, y + 4, lbl.length * 6.8, 'end');
      tx += '<text class="g-t g-t--sisi g-t--batas" x="' + f(x - 13) + '" y="' + f(y + 4) + '" text-anchor="end">' + esc(lbl) + '</text>';
    });
    if (mirip.length) tx += '<text class="g-t g-t--judul" x="' + f(W - 10) + '" y="' + f(qPos[0][1] - 26) + '" text-anchor="end">Mirip, terpisah</text>';
    mirip.forEach((m, j) => {
      const [x, y] = qPos[j];
      const o = S.byId.get(m.id);
      const nm = o ? o.tampil : m.sana;
      nd += '<circle class="g-node g-mirip" data-ke="' + esc(m.id) + '" cx="' + f(x) + '" cy="' + f(y) + '" r="7" tabindex="0" role="button" aria-label="' + esc('Buka konsep ' + nm) + '"><title>' + esc(nm + ': ' + m.alasan) + '</title></circle>';
      catat(x - 12, y + 4, Math.min(nm.length, 24) * 6.8, 'end');
      tx += '<text class="g-t g-t--sisi" x="' + f(x - 12) + '" y="' + f(y + 4) + '" text-anchor="end">' + esc(potong(nm, 24)) + '</text>';
    });
    if (rsList.length <= 14) for (const x of rsList) {
      const [rx, ry] = rsPos.get(x.rs);
      const kanan = rx >= cx, nama = S.rs[x.rs] ? S.rs[x.rs][1] : 'RS';
      const n = [26, 19, 13].find((k) => { const w = Math.min(nama.length, k) * 7; return bebas(kanan ? rx + 8 : rx - 8 - w, ry + 4, w) && (kanan ? rx + 8 + w <= W : rx - 8 - w >= 0); });
      if (!n) continue;                    /* tidak muat: namanya tetap muncul saat node ditunjuk */
      catat(rx + (kanan ? 8 : -8), ry + 4, Math.min(nama.length, n) * 7, kanan ? 'start' : 'end');
      tx += '<text class="g-t g-t--n" x="' + f(rx + (kanan ? 8 : -8)) + '" y="' + f(ry + 4) + '" text-anchor="' + (kanan ? 'start' : 'end') + '">' + esc(potong(nama, n)) + '</text>';
    }
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
    svg.innerHTML = '<g>' + e + '</g><g>' + nd + '</g><g>' + tx + '</g>';
    svg.setAttribute('aria-label', 'Graf lingkungan ' + r.tampil + ': ' + D.anggota.length + ' nama anggota, ' + rsList.length + ' RS, ' + D.kode.length + ' kode, ' + D.mirip.length + ' konsep mirip' + (pk.length ? ', ' + pk.length + ' simpul paket' : '') + '.');
    const nBad = rsList.filter((x) => rsBad.has(x.rs)).length;
    $('graf-cap').textContent = nf(urut.length) + ' nama anggota, ' + nf(rsList.length) + ' RS' + (lebar ? ', ' + nf(D.kode.length) + ' kode, ' + (batas.length ? nf(batas.length) + ' batas ukuran lain, ' : '') + nf(D.mirip.length - D.mirip.filter((m) => m.batas).length) + ' konsep mirip' : '') + '.'
      + (lain.length ? ' ' + nf(lain.length) + ' nama dengan RS paling sedikit digabung dalam satu node.' : '')
      + (rsList.some((x) => hanyaScan(x.rs)) ? ' Titik berongga: ' + nf(rsList.filter((x) => hanyaScan(x.rs)).length) + ' RS dari PDF scan.' : '')
      + (nBad ? ' Titik merah: ' + nf(nBad) + ' RS dengan baris bertanda.' : '')
      + (lebar ? '' : ' Kode dan konsep mirip ada di tab di bawah.') + ' Arahkan penunjuk ke node untuk namanya.';
  }

  function aksiGraf(t) {
    if (!t || !S.D) return;
    if (t.dataset.ke) { location.hash = t.dataset.ke; return; }
    if (t.dataset.kode) { pilihTab('kode', false); $('tabs').scrollIntoView({ block: 'start' }); return; }
    if (t.dataset.paket) { S.paketPilih = t.dataset.paket; pilihTab('paket', false); $('tabs').scrollIntoView({ block: 'start' }); return; }
    if (t.dataset.i !== undefined && +t.dataset.i >= 0) S.b = { rs: '', mem: t.dataset.i, tanda: false, page: 0 };
    else if (t.dataset.r !== undefined && t.classList.contains('g-rs')) S.b = { rs: t.dataset.r, mem: '', tanda: false, page: 0 };
    else return;
    isiBarisFilter();
    pilihTab('baris', false);
    $('tabs').scrollIntoView({ block: 'start' });
  }

  /* ---------- tab ---------- */
  function pilihTab(name, focus) {
    S.tab = name;
    for (const t of document.querySelectorAll('#tabs [role="tab"]')) {
      const on = t.id === 'tab-' + name;
      t.setAttribute('aria-selected', String(on));
      t.tabIndex = on ? 0 : -1;
      if (on && focus) t.focus();
      $(t.getAttribute('aria-controls')).hidden = !on;
    }
    if (S.D) renderTab();
  }

  function renderTab() {
    if (!S.D) return;
    ({ anggota: renderAnggota, rs: renderRs, baris: renderBaris, kode: renderKode, mirip: renderMirip, paket: renderPaket })[S.tab]();
  }

  /* ---------- filter tahun dokumen ---------- */
  const tahunDok = (d) => (S.dok[d] && S.dok[d][2]) || '';
  const lolosTahun = (d) => !S.tahun || S.tahun.has(tahunDok(d));
  const sumberDok = (d) => (S.dok[d] && S.dok[d][6] ? 'scan' : 'teks');
  const lolosSumber = (d) => !S.sumber || sumberDok(d) === S.sumber;
  const labelScan = (n, semua) => (!n ? '' : n === semua ? ', dari PDF scan' : ', dari PDF teks dan scan');

  function saringD(D0) {
    if (!S.tahun && !S.sumber) return D0;
    const baris = D0.baris.filter((b) => lolosTahun(b.dok) && lolosSumber(b.dok));
    const rs = new Map(), nb = new Map();
    for (const b of baris) {
      if (!rs.has(b.mem)) rs.set(b.mem, new Set());
      rs.get(b.mem).add(b.rs);
      nb.set(b.mem, (nb.get(b.mem) || 0) + 1);
    }
    return { ...D0, baris, anggota: D0.anggota.map((a, i) => ({ ...a, nrs: rs.has(i) ? rs.get(i).size : 0, nb: nb.get(i) || 0 })) };
  }

  function rasioKelas(kel) {
    const per = new Map();
    for (const b of rowsDasar()) if (b.kel === kel) { if (!per.has(b.rs)) per.set(b.rs, []); per.get(b.rs).push(b.harga); }
    const m = [...per.values()].map((h) => median(h)).sort((a, b) => a - b);
    if (m.length < 3) return null;
    const q = (p) => { const x = (m.length - 1) * p, lo = Math.floor(x), hi = Math.ceil(x); return m[lo] + (m[hi] - m[lo]) * (x - lo); };
    return q(0.1) > 0 ? q(0.9) / q(0.1) : null;
  }

  function tulisTombolTahun() {
    const t = S.tahun;
    $('btn-tahun-teks').textContent = !t ? 'Semua tahun' : !t.size ? 'Tidak ada tahun' : t.size <= 3 ? [...t].sort().map((x) => x || 'tanpa tahun').join(', ') : nf(t.size) + ' dari ' + nf(S.tahunList.length) + ' tahun';
    const apa = [S.sumber === 'scan' ? 'PDF scan' : S.sumber === 'teks' ? 'PDF teks' : '', t ? 'tahun terpilih' : ''].filter(Boolean).join(', ');
    $('saring-cap').textContent = !apa ? '' : 'Graf, sidik harga, RS dan harga, baris tarif, dan paket hanya memakai dokumen ' + apa + '. Daftar konsep di kiri tetap menghitung semuanya.';
  }

  /* jumlah RS per sumber untuk konsep yang dibuka, menurut tahun terpilih */
  function isiSumber() {
    const n = { teks: new Set(), scan: new Set() };
    if (S.D0) for (const b of S.D0.baris) if (lolosTahun(b.dok)) n[sumberDok(b.dok)].add(b.rs);
    for (const k of ['teks', 'scan']) {
      $('n-' + k).textContent = nf(n[k].size);
      $('sumber-' + k).disabled = !n[k].size && S.sumber !== k;
    }
  }

  function isiDaftarTahun() {
    const per = new Map();
    if (S.D0) for (const b of S.D0.baris) { if (!lolosSumber(b.dok)) continue; const t = tahunDok(b.dok); if (!per.has(t)) per.set(t, new Set()); per.get(t).add(b.rs); }
    $('daftar-tahun').innerHTML = (S.tahunList || []).map((t) => '<label class="check dd__opsi"><input type="checkbox" value="' + esc(t) + '"' + (!S.tahun || S.tahun.has(t) ? ' checked' : '') + '><span>' + esc(t || 'tanpa tahun') + '</span>'
      + (S.D0 ? '<span class="dd__n mono">' + nf(per.has(t) ? per.get(t).size : 0) + NB + 'RS</span>' : '') + '</label>').join('');
  }

  function terapkanTahun() {
    tulisTombolTahun();
    if (!S.D0) return;
    S.D = saringD(S.D0); S.sidik = null;
    S.b = { rs: '', mem: '', tanda: false, page: 0 };
    renderKonsep();
  }

  function bukaTahun(buka) {
    const p = $('panel-tahun');
    if (buka === undefined) buka = p.hidden;
    if (buka === !p.hidden) return;
    p.hidden = !buka;
    $('btn-tahun').setAttribute('aria-expanded', String(buka));
    if (buka) { isiDaftarTahun(); p.querySelector('input')?.focus(); }
  }

  /* ---------- paket (lapisan graf): harga gabungan ---------- */
  function paketOf(id) {
    const P = S.paket;
    if (!P || !id) return null;
    const sbg = (P.k[id] || []).filter((p) => P.p[p]);
    const isi = (P.a[id] || []).filter((p) => P.p[p] && !sbg.includes(p));
    return sbg.length || isi.length ? { sbg, isi, semua: [...sbg, ...isi] } : null;
  }

  function aturTabPaket() {
    const ada = !!(S.cur && paketOf(S.cur.id));
    $('tab-paket').hidden = !ada;
    if (!ada && S.tab === 'paket') pilihTab('anggota', false);
  }

  function renderPaket() {
    const el = $('p-paket'), info = paketOf(S.cur && S.cur.id);
    if (!info) { el.innerHTML = ''; return; }
    const pid = info.semua.includes(S.paketPilih) ? S.paketPilih : info.semua[0];
    let h = info.sbg.length
      ? '<p class="sub">Konsep ini adalah paket: satu harga untuk beberapa tes. Supaya RS bisa dibandingkan, harga di RS yang menarifkan tes-tes itu satu per satu dijumlahkan, lengkap dengan rinciannya. Penggabungan ini hanya ada di graf; data tabel tetap satu baris per baris PDF.</p>'
      : '<p class="sub">Di sebagian RS, tes ini ditarifkan di dalam paket bersama tes lain, jadi harganya tidak bisa dipisah. Bandingkan di tingkat paket: harga RS yang menarifkannya terpisah dijumlahkan, lengkap dengan rinciannya.</p>';
    if (info.semua.length > 1) h += '<div class="kelas-pick paket-pilih" role="group" aria-label="Pilih paket">' + info.semua.map((p) => '<button class="btn btn--mini" type="button" data-paket="' + esc(p) + '" aria-pressed="' + (p === pid) + '">' + esc(S.paket.p[p].n) + '</button>').join('') + '</div>';
    el.innerHTML = h + tabelPaket(pid);
  }

  function tabelPaket(pid) {
    const P0 = S.paket.p[pid];
    const P = { ...P0, b: P0.b.filter((b) => lolosTahun(b[1]) && lolosSumber(b[1])) };
    const isi = P.isi.map(([k, n]) => (S.byId.has(k) && (!S.cur || S.cur.id !== k) ? '<a href="#' + esc(k) + '">' + esc(n) + '</a>' : esc(n))).join(' + ');
    const nk = P.b.filter((b) => b[2] === 'Non-kelas');
    const rsPdf = new Set(P.b.filter((b) => b[4] === 0).map((b) => b[0])), rsJml = new Set(P.b.filter((b) => b[4] === 1).map((b) => b[0]));
    const md = (xs) => (xs.length ? median(xs) : null);
    const mPdf = md(nk.filter((b) => b[4] === 0 && !b[6]).map((b) => b[3])), mJml = md(nk.filter((b) => b[4] === 1).map((b) => b[3]));
    const nMirip = new Set(P.b.filter((b) => b[4] === 0 && b[6]).map((b) => b[0])).size;
    const halLink = (dk, hal) => (hal >= 0 ? (dk && httpsOnly(dk[3]) ? '<a href="' + esc(dk[3] + '#page=' + hal) + '" target="_blank" rel="noopener">hlm. ' + hal + '</a>' : 'hlm. ' + hal) : '');
    const rows = P.b.map((b) => {
      const dk = S.dok[b[1]], rs = S.rs[b[0]];
      let rin = b[5].map(([n, hg, hal]) => esc(n) + ' <span class="mono">' + esc(rp(hg)) + '</span>' + (hal >= 0 ? ' (' + halLink(dk, hal) + ')' : '')).join(' + ');
      if (b[4] === 0 && b[6]) rin += '. Bila harga per tes: ' + P.isi.length + ' × ' + esc(rp(b[3])) + ' = <span class="mono">' + esc(rp(b[3] * P.isi.length)) + '</span>';
      const sumber = b[4] === 0
        ? '<span class="chip chip--cool">harga paket di PDF</span>' + (b[6] ? ' <span class="chip chip--bad">mirip harga satu item</span>' : '')
        : '<span class="chip">jumlah item terpisah</span>' + (b[6] ? ' <span class="chip">RS ini juga punya harga paket</span>' : '');
      return '<tr>' + td('RS', esc(rs ? rs[1] : 'RS')) + td('Dokumen', '<span class="mono">' + esc(dk ? dk[0] : '') + '</span>' + (dk && dk[6] ? ' <span class="chip">scan</span>' : ''), 'muted')
        + td('Kelas', esc(b[2])) + td('Harga gabungan', '<span class="mono">' + esc(rp(b[3])) + '</span>', 'num')
        + td('Sumber', sumber) + td('Rincian', rin, 'wrap') + '</tr>';
    }).join('');
    return '<h3 class="paket-judul">' + esc(P.n) + '</h3><p>Isi paket: ' + isi + '.</p>'
      + '<p class="sub">' + nf(rsPdf.size) + ' RS mencantumkan harga paket ini di PDF' + (mPdf != null ? ' (median Non-kelas ' + esc(rp(mPdf)) + (nMirip ? ', tanpa ' + nf(nMirip) + ' RS yang harganya mirip harga satu item' : '') + ')' : '') + '. '
      + nf(rsJml.size) + ' RS menarifkan tesnya terpisah, dan harganya dijumlahkan' + (mJml != null ? ' (median Non-kelas ' + esc(rp(mJml)) + ')' : '') + '. Harga paket di PDF bisa lebih murah dari jumlah itemnya karena potongan paket.</p>'
      + '<div class="scroll"><table class="tbl stack"><thead><tr><th scope="col">RS</th><th scope="col">Dokumen</th><th scope="col">Kelas</th><th scope="col" class="num">Harga gabungan</th><th scope="col">Sumber</th><th scope="col">Rincian</th></tr></thead><tbody>' + rows + '</tbody></table></div>'
      + '<p class="help">Mirip harga satu item: harga paket di PDF hampir sama dengan harga satu tesnya. Angka itu bisa harga per tes (contoh: PMK 94/2024 menulis "SGOT, SGPT, per pemeriksaan, Rp 40.000"), atau satu pemeriksaan yang sudah mencakup semua tes. Cek halaman PDF sebelum membandingkan.</p>';
  }

  function td(label, html, cls) { return '<td data-l="' + esc(label) + '"' + (cls ? ' class="' + cls + '"' : '') + '>' + html + '</td>'; }

  function renderAnggota() {
    const D = S.D;
    const rows = D.anggota.map((a, i) => {
      const key = 'a-' + S.cur.id + '-' + fnv(a.kunci);
      const m = S.marks.get(key);
      const asal = (ASAL[a.asal] || a.asal) + (a.asal === 'ditempel' && a.skor != null ? ', skor ' + dec(a.skor, 3) : '');
      const mirip = a.mirip == null ? '<span class="muted">pusat</span>' : '<span class="mono">' + dec(a.mirip, 2) + '</span>' + (a.mirip < 0.5 ? ' <span class="chip chip--cool">ejaan jauh</span>' : '');
      const [nm, bag] = a.kunci.split(' | ');
      return '<tr>' + td('Nama', esc(nm) + (bag ? ' <span class="muted">| ' + esc(bag) + '</span>' : ''), 'wrap')
        + td('Contoh nama asli', esc(a.contoh), 'wrap muted')
        + td('RS', nf(a.nrs), 'num mono') + td('Baris', nf(a.nb), 'num mono')
        + td('Asal', esc(asal)) + td('Mirip ke pusat', mirip)
        + td('Kata pembeda', a.pembeda ? '<span class="chip chip--cool">' + esc(a.pembeda) + '</span>' : '')
        + td('Penanda varian', esc(a.penanda.replace(/;/g, ', ')), 'muted')
        + td('Penilaian', '<span class="actions"><button class="btn btn--mini" type="button" data-mem="' + i + '" data-nilai="benar" aria-pressed="' + (!!m && m.nilai === 'benar') + '">Benar</button><button class="btn btn--mini" type="button" data-mem="' + i + '" data-nilai="salah" aria-pressed="' + (!!m && m.nilai === 'salah') + '">Salah</button></span>')
        + '</tr>';
    }).join('');
    $('p-anggota').innerHTML = '<p class="sub">Urut jumlah RS. Nama pusat adalah titik awal konsep; anggota lain ditempel karena mirip, atau digabung karena ejaannya sama. Tandai anggota yang bukan layanan yang sama.</p>'
      + '<div class="scroll"><table class="tbl stack"><thead><tr><th scope="col">Nama</th><th scope="col">Contoh nama asli</th><th scope="col" class="num">RS</th><th scope="col" class="num">Baris</th><th scope="col">Asal</th><th scope="col">Mirip ke pusat</th><th scope="col">Kata pembeda</th><th scope="col">Penanda varian</th><th scope="col">Penilaian</th></tr></thead><tbody>' + rows + '</tbody></table></div>';
  }

  function ringkasRs() {
    const dasar = new Set(rowsDasar());
    const per = new Map();
    for (const b of S.D.baris) {
      if (!per.has(b.rs)) per.set(b.rs, { rs: b.rs, n: 0, h: [], bad: false, th: new Set(), scan: 0 });
      const p = per.get(b.rs);
      p.n++;
      p.th.add(tahunDok(b.dok));
      if (dasar.has(b) && b.kel === S.kelas) p.h.push(b.harga);
      if (b.fb & 3) p.bad = true;
      if (b.bukti) p.scan++;
    }
    return [...per.values()].map((p) => ({ ...p, med: p.h.length ? median(p.h) : null, min: p.h.length ? Math.min(...p.h) : null, max: p.h.length ? Math.max(...p.h) : null }))
      .sort((a, b) => (a.med == null) - (b.med == null) || (a.med ?? 0) - (b.med ?? 0));
  }

  function renderRs() {
    const kel = S.meta.kelas[S.kelas] || 'tanpa kelas';
    const rows = ringkasRs().map((p) => {
      const rs = S.rs[p.rs] || ['', 'RS tidak dikenal', '', ''];
      const harga = p.med == null ? '<span class="muted">tidak ada di kelas ini</span>' : '<span class="mono">' + esc(rp(p.med)) + '</span>';
      const rentang = p.med == null || p.min === p.max ? '' : '<span class="mono muted">' + esc(rp(p.min)) + ' sampai ' + esc(rp(p.max)) + '</span>';
      return '<tr' + (p.bad ? ' class="is-flag"' : '') + '>' + td('RS', esc(rs[1]), 'wrap') + td('Kab/kota', esc(rs[2]), 'muted') + td('Provinsi', esc(rs[3]), 'muted')
        + td('Tahun', esc([...p.th].sort().map((x) => x || 'tanpa tahun').join(', ')), 'mono muted')
        + td('Sumber', (p.scan < p.n ? '<span class="muted">PDF teks</span>' : '') + (p.scan && p.scan < p.n ? ' ' : '') + (p.scan ? '<span class="chip">scan</span>' : ''))
        + td('Baris', nf(p.n), 'num mono') + td('Median kelas ' + kel, harga, 'num') + td('Rentang', rentang)
        + td('Aksi', '<button class="btn btn--mini" type="button" data-lihat-rs="' + p.rs + '">Lihat baris</button>') + '</tr>';
    }).join('');
    $('p-rs').innerHTML = '<p class="sub">Harga total tanpa varian di kelas ' + esc(kel) + ', urut termurah. Baris merah bata memuat harga bertanda. Ganti kelas lewat tombol di atas sidik harga.</p>'
      + '<div class="scroll"><table class="tbl stack"><thead><tr><th scope="col">RS</th><th scope="col">Kab/kota</th><th scope="col">Provinsi</th><th scope="col">Tahun</th><th scope="col">Sumber</th><th scope="col" class="num">Baris</th><th scope="col" class="num">Median kelas ' + esc(kel) + '</th><th scope="col">Rentang</th><th scope="col"><span class="visually-hidden">Aksi</span></th></tr></thead><tbody>' + rows + '</tbody></table></div>';
  }

  function isiBarisFilter() {
    const rsSet = [...new Set(S.D.baris.map((b) => b.rs))].sort((a, b) => (S.rs[a]?.[1] || '').localeCompare(S.rs[b]?.[1] || ''));
    $('b-rs').innerHTML = '<option value="">Semua RS</option>' + rsSet.map((i) => '<option value="' + i + '">' + esc(S.rs[i] ? S.rs[i][1] : 'RS ' + i) + '</option>').join('');
    $('b-mem').innerHTML = '<option value="">Semua nama</option>' + S.D.anggota.map((a, i) => '<option value="' + i + '">' + esc(a.kunci) + '</option>').join('');
    $('b-rs').value = S.b.rs; $('b-mem').value = S.b.mem; $('b-tanda').checked = S.b.tanda;
  }

  function renderBaris() {
    const PER = 50;
    const f = S.b;
    const all = S.D.baris.filter((b) => (f.rs === '' || b.rs === +f.rs) && (f.mem === '' || b.mem === +f.mem) && (!f.tanda || b.fb & 3));
    const pages = Math.max(1, Math.ceil(all.length / PER));
    f.page = Math.min(f.page, pages - 1);
    const part = all.slice(f.page * PER, f.page * PER + PER);
    if (!all.length) {
      $('baris-isi').innerHTML = '<div class="empty"><p>Tidak ada baris dengan saringan ini.</p><div><button class="btn" type="button" data-aksi="reset-baris">Hapus saringan baris</button></div></div>';
      return;
    }
    const totalI = S.meta.komponen.indexOf('total');
    const adaKomp = all.some((b) => b.komp !== totalI), adaVar = all.some((b) => b.vari), adaTanda = all.some((b) => b.fb);
    const rows = part.map((b) => {
      const rs = S.rs[b.rs] || ['', 'RS', '', ''];
      const dk = S.dok[b.dok] || ['', '', '', '', '', -1];
      const url = httpsOnly(dk[3]) || httpsOnly(dk[4]);
      const hal = b.hal >= 0 ? (url ? '<a href="' + esc(url + (httpsOnly(dk[3]) ? '#page=' + b.hal : '')) + '" target="_blank" rel="noopener">hlm. ' + b.hal + '</a>' : 'hlm. ' + b.hal) : '';
      const tanda = (b.fb & 1 ? '<span class="chip chip--bad">pencilan</span>' : '') + (b.fb & 8 ? '<span class="chip" title="Angkanya sudah dicocokkan dengan gambar halaman PDF">sesuai gambar</span>' : '') + (b.fb & 2 ? '<span class="chip chip--bad">tak cocok teks</span>' : '') + (b.fb & 4 ? '<span class="chip chip--cool">qc</span>' : '');
      const nm = b.mem >= 0 && S.D.anggota[b.mem] ? S.D.anggota[b.mem].kunci : '';
      return '<tr' + (b.fb & 3 ? ' class="is-flag"' : '') + '>' + td('RS', esc(rs[1]), 'wrap') + td('Dokumen', '<span class="mono">' + esc(dk[0]) + '</span><span class="asal">' + hal + (b.bukti ? '<span class="chip">scan</span>' : '') + '</span>', 'wrap')
        + td('Nama', esc(nm), 'wrap') + td('Kelas', esc(S.meta.kelas[b.kel] || '')) + (adaKomp ? td('Komponen', esc(S.meta.komponen[b.komp] || '')) : '') + (adaVar ? td('Varian', esc(b.vari), 'muted') : '')
        + td('Harga', '<span class="mono">' + esc(rp(b.harga)) + '</span>', 'num') + td('Rincian', [b.rinci, b.sat ? 'satuan: ' + b.sat : ''].filter(Boolean).map(esc).join('<br>'), 'muted wrap') + td('Teks baris PDF', (b.mentah ? '<span class="mono mentah">' + esc(b.mentah) + '</span>' : '<span class="muted">tidak disertakan</span>') + (b.bukti ? '<span class="bukti">' + esc(BUKTI[b.bukti]) + '</span>' : ''))
        + (adaTanda ? td('Tanda', tanda ? '<span class="chips">' + tanda + '</span>' : '') : '') + '</tr>';
    }).join('');
    const pager = pages > 1 ? '<div class="pager"><button class="btn btn--mini" type="button" data-hal="-1"' + (f.page === 0 ? ' disabled' : '') + '>Halaman sebelumnya</button><span class="mono">' + (f.page + 1) + ' / ' + pages + '</span><button class="btn btn--mini" type="button" data-hal="1"' + (f.page >= pages - 1 ? ' disabled' : '') + '>Halaman berikutnya</button></div>' : '';
    $('baris-isi').innerHTML = '<p class="sub">' + nf(all.length) + ' baris. Harga adalah total. Rincian komponen (jasa sarana, jasa pelayanan, dan seterusnya) diturunkan dari teks baris PDF bila jumlahnya persis sama dengan total; namanya dari judul kolom tabel, atau "komponen 1, 2" bila judul tak terbaca. Kelas atau kolom yang tadinya berlabel "kolom k/n (judul tak terbaca)" diganti bila judul kolomnya terbaca di PDF; asal labelnya ditulis di kolom Rincian.' + (all.some((b) => b.bukti) ? ' Baris bertanda scan dibaca dari gambar; teks barisnya adalah hasil baca mesin, dengan bukti angkanya di bawahnya.' : '') + '</p>'
      + '<div class="scroll"><table class="tbl stack"><thead><tr><th scope="col">RS</th><th scope="col">Dokumen dan halaman</th><th scope="col">Nama</th><th scope="col">Kelas</th>' + (adaKomp ? '<th scope="col">Komponen</th>' : '') + (adaVar ? '<th scope="col">Varian</th>' : '') + '<th scope="col" class="num">Harga</th><th scope="col">Rincian</th><th scope="col">Teks baris PDF</th>' + (adaTanda ? '<th scope="col">Tanda</th>' : '') + '</tr></thead><tbody>' + rows + '</tbody></table></div>' + pager;
  }

  function renderKode() {
    const D = S.D;
    if (!D.kode.length) {
      $('p-kode').innerHTML = '<div class="empty"><p>Konsep ini belum punya tautan kode ICD-9-CM atau LOINC.</p><p class="sub">' + (S.cur.id.includes('-L') || S.cur.id.includes('-T') ? 'Konsep hasil pelepasan penjaga belum diberi tautan kode.' : S.cur.id.startsWith('KOCR') ? 'Konsep ini baru muncul dari buku tarif scan dan belum diberi tautan kode.' : 'Tidak ada kode yang cukup mirip saat tautan dibuat.') + '</p></div>';
      return;
    }
    const rows = D.kode.map((k) => '<tr>' + td('Sistem', esc(k.sistem)) + td('Kode', '<span class="mono">' + esc(k.kode) + '</span>') + td('Nama kode', esc(k.nama), 'wrap')
      + td('Tipe', '<span class="chip chip--cool">' + esc(k.tipe) + '</span>') + td('Skor', '<span class="mono">' + dec(k.skor, 3) + '</span>', 'num')
      + td('Modifier', esc(k.mod.replace(/;/g, ', ')), 'muted') + td('Catatan', k.non2010 ? '<span class="chip chip--bad">belum ada di edisi 2010</span>' : '') + '</tr>').join('');
    $('p-kode').innerHTML = '<p class="sub">' + (S.cur.id.includes('-T') ? 'Kode konsep ini diwarisi dari konsep asalnya sebelum batas ukurannya dipisah. ' : '') + 'Tautan bertipe dari eksperimen nama baku, belum divalidasi PMIK atau analis lab. exact: kode yang sama; broader: kode lebih umum; related: terkait saja. Ditampilkan semua exact dan lima teratas lainnya.</p>'
      + '<div class="scroll"><table class="tbl stack"><thead><tr><th scope="col">Sistem</th><th scope="col">Kode</th><th scope="col">Nama kode</th><th scope="col">Tipe</th><th scope="col" class="num">Skor</th><th scope="col">Modifier</th><th scope="col">Catatan</th></tr></thead><tbody>' + rows + '</tbody></table></div>';
  }

  function renderMirip() {
    const D = S.D;
    if (!D.mirip.length) {
      $('p-mirip').innerHTML = '<div class="empty"><p>Tidak ada konsep lain yang hampir digabung dengan konsep ini.</p><p class="sub">Daftar ini memuat pasangan yang skornya di bawah ambang 0,90 atau ditolak penjaga.</p></div>';
      return;
    }
    const rows = D.mirip.map((m) => {
      const o = S.byId.get(m.id);
      const nama = o ? o.tampil : m.sana;
      return '<tr>' + td('Konsep lain', '<a href="#' + esc(m.id) + '">' + esc(nama) + '</a>' + (o ? ' <span class="mono muted">' + nf(o.nrs) + NB + 'RS</span>' : ''), 'wrap')
        + td('Nama di konsep ini', esc(m.sini), 'wrap') + td('Nama di konsep lain', esc(m.sana), 'wrap')
        + td('Skor', m.skor == null ? '' : '<span class="mono">' + dec(m.skor, 3) + '</span>', 'num') + td('Alasan tidak digabung', esc(m.alasan), 'wrap muted') + '</tr>';
    }).join('');
    $('p-mirip').innerHTML = '<p class="sub">Pasangan yang hampir digabung. Bila namanya sebenarnya layanan yang sama, beri catatan di penilaian konsep: graf melewatkan sambungan.' + (D.mirip.some((m) => m.batas) ? ' Yang alasannya batas ukuran lain memang harus terpisah.' : '') + '</p>'
      + '<div class="scroll"><table class="tbl stack"><thead><tr><th scope="col">Konsep lain</th><th scope="col">Nama di konsep ini</th><th scope="col">Nama di konsep lain</th><th scope="col" class="num">Skor</th><th scope="col">Alasan tidak digabung</th></tr></thead><tbody>' + rows + '</tbody></table></div>';
  }

  /* ---------- galat ---------- */
  function tampilGalat(pesan) {
    setView('view-galat');
    $('shell').dataset.view = 'detail';
    $('galat-pesan').textContent = pesan;
    $('list').innerHTML = '<li class="list-empty"><p>Daftar tidak bisa dimuat.</p></li>';
    $('list-status').textContent = 'Data tidak terbaca.';
  }

  /* ---------- peristiwa ---------- */
  let tq = 0;
  $('q').addEventListener('input', (e) => {
    clearTimeout(tq);
    tq = setTimeout(() => { S.view.q = e.target.value; S.view.shown = 100; renderList(); }, 150);
  });
  $('form-cari').addEventListener('submit', (e) => {
    e.preventDefault();
    S.view.q = $('q').value; S.view.shown = 100; renderList();
    const first = S.order[0];
    if (first && narrow.matches) { $('shell').dataset.view = 'list'; }
    else if (first) location.hash = first.id;
  });
  $('mode').addEventListener('change', async (e) => {
    S.view.mode = e.target.value; S.view.shown = 100;
    if (S.view.mode === 'ditinjau' && !S.tunggal && [...S.marks.values()].some((m) => !S.byId.has(m.konsep_id))) { try { await muatTunggal(); } catch (err) { /* status sudah ditulis */ } }
    renderList();
  });
  $('f-kat').addEventListener('change', (e) => { S.view.kat = e.target.value; S.view.shown = 100; renderList(); });
  $('f-tanda').addEventListener('change', (e) => { S.view.tanda = +e.target.value || 0; S.view.shown = 100; renderList(); });
  $('f-belum').addEventListener('change', (e) => { S.view.belum = e.target.checked; S.view.shown = 100; renderList(); });
  $('f-satu').addEventListener('change', async (e) => {
    S.view.satu = e.target.checked; S.view.shown = 100;
    if (S.view.satu) { try { await muatTunggal(); } catch (err) { return; } }
    renderList();
  });
  $('f-scan').addEventListener('change', (e) => { S.view.scan = e.target.checked; S.view.shown = 100; renderList(); });
  $('list-more').addEventListener('click', () => { S.view.shown += 100; renderList(); });
  $('list').addEventListener('click', async (e) => {
    const b = e.target.closest('button[data-aksi]');
    if (!b) return;
    if (b.dataset.aksi === 'satu') { $('f-satu').checked = true; S.view.satu = true; try { await muatTunggal(); } catch (err) { return; } renderList(); }
    if (b.dataset.aksi === 'reset') { S.view.kat = ''; S.view.tanda = 0; S.view.belum = false; S.view.scan = false; $('f-kat').value = ''; $('f-tanda').value = ''; $('f-belum').checked = false; $('f-scan').checked = false; renderList(); }
  });

  $('tbl-tanda').addEventListener('click', (e) => {
    const b = e.target.closest('button[data-tanda]');
    if (!b) return;
    S.view.tanda = +b.dataset.tanda; $('f-tanda').value = b.dataset.tanda;
    S.view.mode = 'semua'; $('mode-semua').checked = true; S.view.shown = 100;
    renderList();
    if (narrow.matches) location.hash = ''; else $('list').querySelector('.item')?.focus();
  });
  $('btn-mulai').addEventListener('click', () => {
    S.view.mode = 'antrean'; $('mode-antrean').checked = true; S.view.q = ''; $('q').value = ''; S.view.shown = 100;
    renderList();
    if (S.order[0]) location.hash = S.order[0].id;
  });
  $('btn-salin').addEventListener('click', salinCsv);
  $('btn-ulang').addEventListener('click', init);
  $('btn-kembali').addEventListener('click', () => { location.hash = ''; $('shell').dataset.view = 'list'; });
  const langkah = (d) => {
    if (!S.order.length) return;
    const i = S.cur ? S.order.findIndex((r) => r.id === S.cur.id) : -1;
    const n = S.order[Math.min(S.order.length - 1, Math.max(0, i + d))];
    if (n) { if (S.order.indexOf(n) >= S.view.shown) { S.view.shown = S.order.indexOf(n) + 1; renderList(); } location.hash = n.id; }
  };
  $('btn-prev').addEventListener('click', () => langkah(-1));
  $('btn-next').addEventListener('click', () => langkah(1));

  $('verdict').addEventListener('change', (e) => { if (e.target.name === 'nilai') simpanKonsep(); });
  $('verdict').addEventListener('submit', (e) => e.preventDefault());
  let tc = 0;
  $('catatan').addEventListener('input', () => { clearTimeout(tc); $('verdict-status').textContent = 'Menunggu Anda selesai mengetik.'; tc = setTimeout(simpanKonsep, 900); });
  $('catatan').addEventListener('blur', () => { clearTimeout(tc); simpanKonsep(); });
  $('btn-hapus').addEventListener('click', () => {
    if (!S.cur) return;
    const key = 'k-' + S.cur.id;
    const lama = S.marks.get(key);
    simpan(key, null);
    isiVerdict();
    if (lama) {
      const st = $('verdict-status');
      st.innerHTML = 'Penilaian dihapus. <button class="btn btn--mini" type="button" id="btn-urung">Urungkan</button>';
      $('btn-urung').addEventListener('click', () => { simpan(key, lama); isiVerdict(); });
    }
  });

  $('kelas-pick').addEventListener('change', (e) => {
    if (e.target.id !== 'kelas-lain' || e.target.value === '') return;
    S.kelas = +e.target.value;
    renderKelasPick(); renderSidik();
    if (S.tab === 'rs') renderRs();
  });
  $('kelas-pick').addEventListener('click', (e) => {
    const b = e.target.closest('button[data-kelas]');
    if (!b) return;
    S.kelas = +b.dataset.kelas;
    renderKelasPick(); renderSidik();
    if (S.tab === 'rs') renderRs();
  });
  $('sidik-svg').addEventListener('click', (e) => {
    const c = e.target.closest('circle[data-rs]');
    if (!c) return;
    S.b = { rs: c.dataset.rs, mem: c.dataset.mem, tanda: false, page: 0 };
    isiBarisFilter();
    pilihTab('baris', false);
    $('tabs').scrollIntoView({ block: 'start' });
  });

  const tabs = [...document.querySelectorAll('#tabs [role="tab"]')];
  for (const t of tabs) t.addEventListener('click', () => pilihTab(t.id.slice(4), false));
  $('tabs').querySelector('[role="tablist"]').addEventListener('keydown', (e) => {
    const vis = tabs.filter((t) => !t.hidden);
    const i = vis.indexOf(document.activeElement);
    if (i < 0) return;
    const j = e.key === 'ArrowRight' ? (i + 1) % vis.length : e.key === 'ArrowLeft' ? (i - 1 + vis.length) % vis.length : e.key === 'Home' ? 0 : e.key === 'End' ? vis.length - 1 : -1;
    if (j < 0) return;
    e.preventDefault();
    pilihTab(vis[j].id.slice(4), true);
  });

  $('p-anggota').addEventListener('click', (e) => {
    const b = e.target.closest('button[data-mem]');
    if (b) simpanAnggota(+b.dataset.mem, b.dataset.nilai);
    if (e.target.closest('button[data-aksi="ulang-konsep"]') && S.cur) bukaKonsep(S.cur.id);
  });
  $('sumber').addEventListener('change', (e) => {
    S.sumber = e.target.value;
    if (!$('panel-tahun').hidden) isiDaftarTahun();
    terapkanTahun();
  });
  $('btn-tahun').addEventListener('click', () => bukaTahun());
  document.addEventListener('click', (e) => { if (!$('dd-tahun').contains(e.target)) bukaTahun(false); });
  $('dd-tahun').addEventListener('keydown', (e) => { if (e.key === 'Escape' && !$('panel-tahun').hidden) { e.preventDefault(); bukaTahun(false); $('btn-tahun').focus(); } });
  $('daftar-tahun').addEventListener('change', () => {
    const on = [...$('daftar-tahun').querySelectorAll('input:checked')].map((i) => i.value);
    S.tahun = on.length === S.tahunList.length ? null : new Set(on);
    terapkanTahun();
  });
  $('panel-tahun').addEventListener('click', (e) => {
    const a = e.target.closest('[data-tahun-aksi]');
    if (!a) return;
    S.tahun = a.dataset.tahunAksi === 'semua' ? null : new Set();
    isiDaftarTahun();
    a.focus();
    terapkanTahun();
  });
  $('p-paket').addEventListener('click', (e) => {
    const b = e.target.closest('button[data-paket]');
    if (!b) return;
    S.paketPilih = b.dataset.paket;
    renderPaket();
    $('p-paket').querySelector('button[data-paket="' + b.dataset.paket + '"]')?.focus();
  });
  $('p-rs').addEventListener('click', (e) => {
    const b = e.target.closest('button[data-lihat-rs]');
    if (!b) return;
    S.b = { rs: b.dataset.lihatRs, mem: '', tanda: false, page: 0 };
    isiBarisFilter();
    pilihTab('baris', true);
  });
  for (const [id, k] of [['b-rs', 'rs'], ['b-mem', 'mem']]) $(id).addEventListener('change', (e) => { S.b[k] = e.target.value; S.b.page = 0; renderBaris(); });
  $('b-tanda').addEventListener('change', (e) => { S.b.tanda = e.target.checked; S.b.page = 0; renderBaris(); });
  $('baris-isi').addEventListener('click', (e) => {
    const b = e.target.closest('button[data-hal]');
    if (b) { S.b.page += +b.dataset.hal; renderBaris(); $('tab-baris').scrollIntoView({ block: 'nearest' }); }
    if (e.target.closest('button[data-aksi="reset-baris"]')) { S.b = { rs: '', mem: '', tanda: false, page: 0 }; isiBarisFilter(); renderBaris(); }
  });

  const ro = new ResizeObserver(() => { if (S.sidik && !$('view-konsep').hidden) gambarSidik(); });
  ro.observe($('sidik'));
  const roGraf = new ResizeObserver(() => { if (S.D && !$('view-konsep').hidden) gambarGraf(); });
  roGraf.observe($('graf'));
  const sorot = (t, on) => {
    if (!t) return;
    const k = t.dataset.m, r = t.dataset.r;
    const sel = t.classList.contains('g-anggota') ? '.g-e[data-m="' + k + '"]' : t.classList.contains('g-rs') ? '.g-e[data-r="' + r + '"]' : null;
    if (sel) for (const l of $('graf-svg').querySelectorAll(sel)) l.classList.toggle('is-on', on);
  };
  $('graf-svg').addEventListener('pointerover', (ev) => sorot(ev.target.closest('.g-node'), true));
  $('graf-svg').addEventListener('pointerout', (ev) => sorot(ev.target.closest('.g-node'), false));
  $('graf-svg').addEventListener('focusin', (ev) => sorot(ev.target.closest('.g-node'), true));
  $('graf-svg').addEventListener('focusout', (ev) => sorot(ev.target.closest('.g-node'), false));
  $('graf-svg').addEventListener('click', (ev) => aksiGraf(ev.target.closest('.g-node')));
  $('graf-svg').addEventListener('keydown', (ev) => { if ((ev.key === 'Enter' || ev.key === ' ') && ev.target.closest('.g-node')) { ev.preventDefault(); aksiGraf(ev.target.closest('.g-node')); } });
  addEventListener('hashchange', route);

  init();
}

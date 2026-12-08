# DOKUMEN SPESIFIKASI PROTOTIPE UAS: AGEN NAVIGASI CERDAS KAMPUS MENGGUNAKAN ALGORITMA A* SEARCH BERBASIS DATA GEOSPASIAL RIIL

* **Mata Kuliah:** Artificial Intelligence (AI) — Semester 5 (Kurikulum OBE)
* **Program Studi:** Teknik Informatika, UIN Maulana Malik Ibrahim Malang
* **Judul Proyek:** Rancang Bangun Agen Navigasi Cerdas Rute Antar-Gedung Kampus Menggunakan Algoritma A* Search Berbasis Data Geospasial Riil
* **Tim Pengembang:**
  1. Ahmed Yasser Luma' Nashril Ilah (240605110152)
  2. Fahmi Zaki Darmawan (240605110239)
  3. Muhammad Jalaluddin (240605110235)
* **Status Berkas:** **PROTOTIPE TAHAP UAS**


---

## 1. Identitas & Latar Belakang Pengembangan Tahap UAS

Pada tahap sebelumnya (UTS), sistem berfokus pada proposal konseptual dan model simulasi 12 simpul nominal. Pada **Tahap UAS**, prototipe ini mencakup lima bagian berikut.
1. **Objek Geospasial Riil (OOP):** Mengganti simpul teks menjadi entitas kelas `Gedung` berbasis *Object-Oriented Programming* dengan data koordinat GPS (Latitude & Longitude) asli Google Maps dari 36 fasilitas Kampus 1 UIN Maulana Malik Ibrahim Malang.
2. **Estimasi jarak dalam meter.** Menggunakan formula Haversine dengan radius bumi $R = 6.371.000$ meter.
3. **Topologi Pejalan Kaki Nyata (63 Ruas Jalan):** Menghubungkan 36 fasilitas melalui koridor, lorong asrama ma'had, boulevard rektorat, dan lapangan.
4. **Fitur Rintangan Dinamis (*Dynamic Obstacle & Re-routing*):** Simulasi penutupan jalan sementara secara interaktif (`tutup_jalan` dan `buka_jalan`) di mana agen A* secara adaptif menghitung lintasan memutar tercepat.
5. **Evaluasi tiga algoritma.** Membandingkan biaya rute A\* dengan UCS serta mengukur berapa sering rute BFS lebih panjang pada graf kampus berbobot.

---

## 2. Struktur Modul Prototipe UAS

```text
algorithm_project/
├── gedung.py               # Entitas OOP Gedung, formula Haversine, parser Excel mandiri & data cleansing
├── campus_network.py       # Topologi 36 gedung & 63 ruas jalan, verifikasi BFS, rintangan dinamis
├── search_engine.py        # A* Search, UCS (Dijkstra), BFS, dan laporan verifikasi all-pairs
├── visualize_campus.py     # Visualisasi graf 2D spasial berbasis koordinat GPS nyata dengan Matplotlib
├── campus_gui.py           # Aplikasi desktop Tkinter untuk navigasi, simulasi, dan pengujian
├── main_uas_demo.py        # CLI untuk skenario demo, rute kustom, dan --verify-all
├── test_campus_network.py  # 27 tes otomatis dengan log skenario dan regresi laporan CLI
└── data_gedung.xlsx        # Sumber data primer 36 fasilitas Kampus 1 UIN Malang
```

---

## 3. Data Cleansing & Integritas Geospasial

Sistem membaca langsung berkas mentah `data_gedung.xlsx` menggunakan pustaka bawaan Python (`zipfile` dan `xml.etree.ElementTree`) tanpa memerlukan pustaka eksternal pihak ketiga (`openpyxl`), dengan aturan pembersihan data:
1. **Fakultas Ekonomi (ID 22):** Nilai Longitude mentah tertulis `'11.2.606784'` (kesalahan ketik tanda titik ganda) berhasil dibersihkan menjadi `112.606784`.
2. **Mabna Al-Ghozali (ID 9):** Nilai Latitude mentah tertulis `-7.94048` (salah ketik kurang angka 9, berjarak 1 km dari kampus) berhasil diselaraskan dengan posisi gugus Ma'had Putra menjadi `-7.949048`.
3. **Pembersihan Whitespace & Title Case:** Nama fasilitas dinormalisasi dari spasi berlebih menggunakan regex dan diformat seragam.
4. **Type-Safety:** Mencegah injeksi nilai boolean pada koordinat numerik melalui validasi tipe eksplisit.

---

## 4. Landasan Teori AI: Admissibility & Consistency Heuristik

Fungsi evaluasi A* didefinisikan sebagai:
$$f(n) = g(n) + h(n)$$

* $g(n)$ adalah jumlah bobot ruas dari simpul awal ke simpul $n$, dalam meter. Pada graf kampus bawaan, bobot ruas diestimasi dari jarak Haversine antar-koordinat dikali 1,10 dan dibulatkan ke satu angka desimal.
* $h(n)$: Estimasi jarak garis lurus bola bumi dari simpul $n$ ke simpul tujuan (Haversine distance).
* **Admissibility dan consistency.** Jika setiap bobot memenuhi $w(u, v) \ge \text{Haversine}(u, v)$, ketidaksamaan segitiga menjamin $h(u) \le w(u, v) + h(v)$. Heuristik tersebut juga menjadi batas bawah biaya ke tujuan. Suite pengujian memeriksa syarat bobot ini pada seluruh ruas graf kampus bawaan.

---

## 5. Hasil Verifikasi Komputasional Prototipe UAS

### A. Verifikasi All-Pairs

Pada graf kampus bawaan, verifikasi mencakup $36 \times 35 = 1.260$ pasangan asal–tujuan. Rute dari A ke B dan dari B ke A dihitung sebagai dua pasangan.

* **Keterjangkauan.** A\* dan UCS menemukan rute pada **1.260 dari 1.260 pasangan**.
* **Kebenaran biaya.** A\* mencapai biaya minimum yang sama dengan UCS pada semua pasangan (**100%**, dengan UCS sebagai acuan pada graf ini).
* **Ekspansi simpul.** A\* mengekspansi lebih sedikit simpul pada **1.216 pasangan**, sama banyak pada **44 pasangan**, dan lebih banyak pada **0 pasangan**. Totalnya **9.830** untuk A\* dan **22.680** untuk UCS, atau **56,7%** lebih sedikit ekspansi. Angka ini mengukur jumlah ekspansi simpul.
* **Jarak rute BFS.** Dari seluruh pasangan, rute BFS lebih panjang daripada rute UCS pada **627 pasangan (49,8%)**. BFS meminimalkan jumlah ruas yang dilewati.

### B. Hasil Tiga Skenario Navigasi Riil
1. **Skenario 1: Jarak Dekat** (Mabna Farobi [1] $\to$ Kantin Al-Kautsar [4]):
   * Jarak: **115.6 meter** (2 langkah)
   * Simpul Diekspansi: A* = **2 simpul** vs UCS = **3 simpul** (hemat **33.3%**)
2. **Skenario 2: Jarak Menengah** (Pos Satpam Ma'had [10] $\to$ Fak. Saintek [18]):
   * Jarak: **186.2 meter** (4 langkah)
   * Simpul Diekspansi: A* = **5 simpul** vs UCS = **13 simpul** (hemat **61.5%**)
3. **Skenario 3: Jarak Jauh Lintas Kampus** (Mabna Farobi [1] $\to$ Gedung SC / Sport Center [29]):
   * Jarak Optimal (A* & UCS): **655.7 meter** (11 langkah)
   * Rute BFS: **720.7 meter** (10 langkah — **lebih panjang 65.0 meter** dari A*)
   * Simpul Diekspansi: A* = **22 simpul** vs UCS = **30 simpul** (hemat **26.7%**)

### C. Simulasi Rintangan Dinamis (*Dynamic Obstacle*)
Pada lintasan langsung antara **Masjid Tarbiyah [13]** dan **Fakultas Saintek [18]**:
* Kondisi Normal: **86.9 meter** (1 langkah langsung).
* Ditutup Sementara (`graph.tutup_jalan(13, 18)`): Agen A* secara otomatis mengalihkan rute melalui Menara UIN Malang sepanjang **96.3 meter** (2 langkah).
* Dibuka Kembali (`graph.buka_jalan(13, 18)`): Rute kembali optimal ke jalur langsung (**86.9 meter**).

---

## 6. Panduan Menjalankan Prototipe UAS

Jalankan perintah dari folder `algorithm_project`. Matplotlib diperlukan untuk GUI, demo lengkap, dan perintah yang menghasilkan peta. Perintah pengujian dan `--verify-all` menggunakan pustaka bawaan Python.

### GUI desktop

GUI memerlukan Python dengan Tkinter dan Matplotlib. Jika Matplotlib belum terpasang, jalankan `python -m pip install matplotlib`.

```powershell
python campus_gui.py
```

| Tab | Fitur |
|---|---|
| **Cari Rute** | Cari berdasarkan nama atau ID, pilih rute kustom atau salah satu dari tiga skenario demo, bandingkan A\*, UCS, dan BFS, serta buka jejak `g`, `h`, dan `f` A\*. Pilihan algoritma mengubah gambar rute. Tombol **Peta dasar**, **Perbesar**, dan **Simpan PNG** mengatur tampilan serta ekspor. |
| **Simulasi Jalan** | Pilih ruas, lalu tutup atau buka kembali. Peta dan rute dihitung ulang, dan tabel riwayat mencatat jarak sebelum dan sesudah. **Siapkan demo Masjid–Saintek** memilih pasangan gedung dan ruas untuk simulasi. |
| **Pengujian** | Jalankan `unittest` untuk melihat status dan log tes. Jalankan verifikasi semua pasangan untuk melihat kemajuan, ringkasan, serta rincian yang bisa difilter berdasarkan status. |
| **Daftar Gedung** | Telusuri 36 fasilitas beserta ID, nama, kategori, dan koordinat. Gunakan pilihan sebagai asal atau tujuan pencarian. |

Verifikasi GUI memakai salinan graf pada saat tombol ditekan, termasuk ruas yang sedang ditutup. `unittest` menjalankan suite proyek dengan data pengujiannya sendiri. Penutupan ruas di GUI berlaku selama sesi aplikasi.

### Pengujian otomatis

```powershell
python -m unittest test_campus_network.py -v
```

Suite berisi **27 tes** yang mencakup integritas data dan graf, hasil pencarian, penutupan jalan, dan regresi laporan CLI. Log menampilkan hasil aktual dari skenario rute, perbandingan all-pairs, BFS, dan kondisi graf terputus. Berikut contoh log dari dua tes evaluasi rute.

```text
[ALL-PAIRS] 1260/1260 pasangan terjangkau; 0 beda biaya, 0 beda status. Ekspansi A*/UCS: 9830/22680 (pengurangan 56.7%).
[BFS] Rute lebih panjang daripada UCS: 627/1260 (49.8%).
```

Opsi `-v` menampilkan nama dan status setiap tes. Log hasil juga tampil tanpa opsi tersebut.

### Laporan verifikasi setiap pasangan gedung

```powershell
python main_uas_demo.py --verify-all
```

Perintah ini mencetak satu baris per pasangan asal–tujuan. Setiap baris menunjukkan status perbandingan A\* dan UCS, serta jarak dan jumlah ekspansi A\*, UCS, dan BFS.

```text
[01] Mabna Farobi -> [02] Mabna Ibn Khaldun | BIAYA COCOK | A*: 79.50 m, 1 ekspansi | UCS: 79.50 m, 2 ekspansi | BFS: 79.50 m, 1 ekspansi
```

Ringkasan membedakan keterjangkauan dari kesesuaian biaya. Persentase keterjangkauan memakai seluruh pasangan sebagai pembagi, sedangkan persentase kesesuaian biaya memakai pasangan yang ditemukan oleh A\* dan UCS. Saat pembaginya nol, laporan menampilkan `n/a`. Tes regresi CLI mencakup graf dengan sebagian rute terjangkau, graf tanpa rute, graf satu gedung, dan hasil algoritma yang berbeda.

### Demo, daftar gedung, dan rute kustom

```powershell
python main_uas_demo.py
python main_uas_demo.py --list-gedung
python main_uas_demo.py --start "Masjid Tarbiyah" --goal "Fakultas Saintek" --visualize
```

Demo lengkap membuat `rute_skenario_1.png` sampai `rute_skenario_3.png`. Pencarian rute kustom dengan `--visualize` membuat `rute_kustom.png`. Berkas PNG ini dihasilkan dari data dan kode proyek saat perintah dijalankan.

## 7. Temuan audit yang masih terbuka

* **Validasi bobot kustom.** `buka_jalan()` menerima bobot seperti `NaN` atau nilai di bawah jarak Haversine. Bobot di bawah batas tersebut dapat membuat A\* menghasilkan rute yang lebih mahal daripada UCS.
* **Status optimal di CLI.** Mode rute kustom CLI dapat menampilkan `Rute Optimal Terverifikasi` meski perbandingan biaya dengan UCS menghasilkan `False`. GUI memakai hasil perbandingan aktual.
* **Pencarian nama di CLI.** Input kosong dan pencarian nama yang cocok dengan beberapa gedung dapat memilih hasil pertama. GUI meminta pengguna memilih satu gedung jika inputnya ambigu.

## 8. Presentasi UAS

[Presentasi UAS Navigasi Kampus](Presentasi_UAS_Navigasi_Kampus.pptx) memuat 9 slide, narasi untuk tiga presenter di Catatan Pembicara, dan langkah demo GUI. Durasi yang direncanakan sekitar 9 menit 35 detik.

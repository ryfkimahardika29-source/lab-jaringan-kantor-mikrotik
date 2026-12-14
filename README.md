# Lab Jaringan Kantor MikroTik: Dual-ISP Failover, VLAN & Firewall

Simulasi jaringan kantor kecil dengan **3 divisi + jaringan manajemen**, dibangun di
**MikroTik CHR (RouterOS 7)** yang berjalan di **VirtualBox**. Seluruh konfigurasi
ditulis sebagai skrip `.rsc` sehingga lab bisa dibangun ulang dari nol dalam beberapa menit.

![Topologi lab](docs/topologi.png)

## Masalah yang diselesaikan

Skenario: sebuah kantor (fiktif) dengan divisi Staff, Keuangan, dan Wi-Fi Tamu.

| Masalah di kantor | Solusi di lab ini |
|---|---|
| Internet sering putus, pekerjaan terhenti | **Dua ISP dengan failover otomatis.** Router mengecek koneksi tiap 10 detik dan memindahkan internet ke ISP cadangan saat ISP utama bermasalah. |
| Data Keuangan bisa diakses dari mana saja | **VLAN terpisah per divisi** dan firewall yang memblokir lalu lintas antar-VLAN. |
| Tamu bisa masuk ke jaringan internal | VLAN Tamu hanya boleh ke internet; percobaan akses ke jaringan internal **ditolak dan dicatat di log**. |
| Wi-Fi tamu menghabiskan bandwidth | **Limit per perangkat dengan PCQ** (maks 512 kbps unduh per tamu, total 4 Mbps). |
| Router mudah diutak-atik | Winbox/SSH **hanya dari VLAN manajemen**, layanan yang tidak perlu dimatikan. |
| Konfigurasi hilang saat router rusak | **Backup otomatis harian** lewat scheduler. |

## Pembagian VLAN dan IP

| VLAN | Nama | Subnet | Gateway | DHCP | Port di switch |
|------|------|--------|---------|------|----------------|
| 10 | Staff | 192.168.10.0/24 | 192.168.10.1 | .100 – .200 | ether2-staff |
| 20 | Keuangan | 192.168.20.0/24 | 192.168.20.1 | .100 – .200 | ether3-keuangan |
| 30 | Tamu | 192.168.30.0/24 | 192.168.30.1 | .100 – .250 | ether4-tamu |
| 99 | Manajemen | 192.168.56.0/24 | 192.168.56.1 | statis | ether5-admin |

| Perangkat | Peran | IP manajemen |
|---|---|---|
| R-KANTOR | Router utama (router-on-a-stick) | 192.168.56.1 |
| SW-KANTOR | Switch dengan bridge VLAN filtering | 192.168.56.2 |
| Laptop admin | Komputer host (VirtualBox host-only) | 192.168.56.10 |

> VLAN 99 memakai 192.168.56.0/24, rentang jaringan host-only VirtualBox, sehingga
> laptop host bisa langsung menjadi "laptop admin" yang tersambung ke port ether5-admin.

## Kebijakan firewall

| Dari \ Ke | Internet | Staff | Keuangan | Tamu | Router (kelola) |
|---|:-:|:-:|:-:|:-:|:-:|
| **Staff** | ✅ | – | ❌ | ❌ | ❌ |
| **Keuangan** | ✅ | ❌ | – | ❌ | ❌ |
| **Tamu** | ✅ (dibatasi) | ❌ | ❌ | – | ❌ |
| **Manajemen** | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Internet** | – | ❌ | ❌ | ❌ | ❌ |

Klien tetap boleh memakai DNS dan DHCP dari router.

## Cara kerja failover

```
0.0.0.0/0 via 8.8.4.4          distance=1  check-gateway=ping   (ISP1)
0.0.0.0/0 via 208.67.222.222   distance=2  check-gateway=ping   (ISP2)
8.8.4.4/32         via 10.0.2.2 (ISP1)   + blackhole cadangan
208.67.222.222/32  via 10.0.3.2 (ISP2)   + blackhole cadangan
```

Rute default tidak langsung menunjuk ke gateway ISP, tetapi ke **host cek** di internet
(*recursive routing*). Router mem-ping host cek itu; jika tidak ada balasan, rute ISP
tersebut nonaktif dan rute cadangan dipakai. Cara ini juga mendeteksi kasus
"modem menyala tapi internet mati", yang tidak terdeteksi kalau hanya mengecek gateway.
Rute *blackhole* memastikan host cek ISP1 tidak ikut lewat ISP2 (dan sebaliknya), sehingga
pengecekan tidak tertipu. Setiap perpindahan dicatat di log oleh **Netwatch**.

## Struktur folder

```
lab-jaringan-kantor-mikrotik/
├── konfigurasi/
│   ├── R-KANTOR.rsc        # router: VLAN, DHCP, DNS, failover, NAT, firewall, PCQ, hardening
│   ├── SW-KANTOR.rsc       # switch: bridge VLAN filtering, trunk + port akses
│   └── PC-*.rsc            # PC uji tiap divisi (CHR sebagai klien DHCP)
├── scripts/
│   ├── buat-lab-virtualbox.sh   # membuat & menyalakan 5 VM lab
│   ├── routeros_konsol.py       # menerapkan .rsc / menjalankan perintah lewat konsol serial
│   ├── uji-lab.py               # menjalankan 12 skenario uji, menulis docs/hasil-uji.md
│   ├── simulasi-isp.sh          # mencabut / memasang kabel ISP secara virtual
│   └── hapus-lab-virtualbox.sh  # menghapus semua VM lab
└── docs/
    ├── topologi.svg / .png
    └── hasil-uji.md             # hasil 12 uji beserta keluaran asli dari lab
```

## Menjalankan lab

**Prasyarat:** VirtualBox 7.2, image **CHR** dalam format `.vdi` dari
[mikrotik.com/download](https://mikrotik.com/download) (lisensi gratis, kecepatan dibatasi
sekitar 1 Mbps per port, cukup untuk lab), Python 3, RAM kosong sekitar 2 GB.
Diuji di macOS (Intel) dengan VirtualBox 7.2.22 dan RouterOS 7.25.3.

```bash
# 1. Buat dan nyalakan 5 VM
./scripts/buat-lab-virtualbox.sh ~/Downloads/chr-7.xx.vdi

# 2. Terapkan konfigurasi (switch dulu, lalu router, lalu PC)
python3 scripts/routeros_konsol.py terapkan SW-KANTOR   konfigurasi/SW-KANTOR.rsc
python3 scripts/routeros_konsol.py terapkan R-KANTOR    konfigurasi/R-KANTOR.rsc
python3 scripts/routeros_konsol.py terapkan PC-STAFF    konfigurasi/PC-STAFF.rsc
python3 scripts/routeros_konsol.py terapkan PC-KEUANGAN konfigurasi/PC-KEUANGAN.rsc
python3 scripts/routeros_konsol.py terapkan PC-TAMU     konfigurasi/PC-TAMU.rsc

# 3. Coba manual
python3 scripts/routeros_konsol.py jalankan PC-STAFF "/ping 1.1.1.1 count=5"
./scripts/simulasi-isp.sh putus isp1

# 4. Jalankan semua uji otomatis (sekitar 4 menit)
python3 scripts/uji-lab.py
```

Router dan switch juga bisa dikelola dengan **Winbox** dari laptop host ke
`192.168.56.1` (router) dan `192.168.56.2` (switch).

Setelah konfigurasi diterapkan, **ganti password admin** di setiap perangkat dengan
perintah `/password`. File konfigurasi sengaja tidak berisi password.

## Hasil pengujian

**12 dari 12 uji lulus**, dijalankan otomatis dengan `scripts/uji-lab.py`. Keluaran asli setiap uji
ada di [docs/hasil-uji.md](docs/hasil-uji.md).

| Uji | Hasil |
|---|---|
| DHCP per VLAN | Setiap PC mendapat IP dari VLAN-nya (192.168.10.10, .20.10, .30.10) |
| Internet dan DNS | Semua VLAN bisa ping 1.1.1.1 dan menerjemahkan nama domain lewat router |
| Isolasi Tamu | 0 balasan ke Staff dan Keuangan, setiap percobaan tercatat di log `BLOK-TAMU` |
| Isolasi Staff dan Keuangan | 0 balasan di kedua arah, tercatat di log `BLOK-FWD` |
| Akses manajemen | Ping, Winbox, dan SSH ke router dan switch hanya berhasil dari VLAN 99 |
| Failover: kabel ISP1 dicabut | Pindah ke ISP2 dalam **0,6 detik**, 39 dari 40 ping PC-STAFF tetap terbalas |
| Failback: kabel ISP1 dipasang | Kembali ke ISP1 dalam 2,3 detik, tercatat di log Netwatch |
| ISP1 menyala tapi internet putus | Terdeteksi lewat host cek dan pindah ke ISP2 dalam **23 detik** |
| Limit bandwidth Tamu | Tamu stabil di **498 kbps** (batas 512 kbps), Staff sekitar 930 kbps |
| Backup otomatis | Scheduler menghasilkan file `backup-R-KANTOR.rsc` |

## Catatan teknis

- **Fasttrack vs. limit bandwidth.** Lalu lintas yang di-*fasttrack* melewati antrean (queue),
  jadi limit tidak akan bekerja. Karena itu subnet Tamu dikecualikan dari aturan fasttrack.
- **VLAN filtering dinyalakan paling akhir** di switch agar akses manajemen tidak terputus
  di tengah konfigurasi.
- **Host cek failover** (8.8.4.4 dan 208.67.222.222) sengaja berbeda dari server DNS
  (1.1.1.1 dan 8.8.8.8), supaya rute khusus host cek tidak mengganggu DNS.
- **Host cek harus diuji dari jaringan setempat.** Rencana awal memakai 9.9.9.9 (Quad9), tetapi
  saat diuji alamat itu tidak membalas ping dari ISP yang dipakai, bahkan langsung dari laptop.
  Akibatnya rute ISP1 dianggap mati walaupun internetnya normal. Host cek diganti ke 8.8.4.4
  yang terbukti membalas. Pelajaran: pilih host cek yang pasti bisa dijangkau dari ISP kantor.
- **Deteksi gangguan di sisi ISP butuh waktu.** Kabel dicabut terdeteksi seketika karena port
  langsung mati, tetapi "internet putus di sisi ISP" baru terdeteksi setelah beberapa ping
  ke host cek gagal (sekitar 20 detik dengan interval 10 detik).
- **VirtualBox 7.2 di macOS** tidak lagi memakai kernel extension. Jaringan host-only dibuat
  sebagai *host-only network* (vmnet Apple), dan skrip pembuat lab sudah menanganinya.

## Rencana pengembangan

- Hotspot dengan halaman login untuk tamu
- Monitoring dengan Zabbix/Grafana dan notifikasi Telegram
- Load balancing dua ISP (PCC), bukan hanya failover
- VPN WireGuard untuk karyawan hybrid

## Penulis

**Rifqi Kalam Mahardika Fahmi**, IT Support & Network, MikroTik Certified Network Associate (MTCNA)
[LinkedIn](https://www.linkedin.com/in/rifqi-kalam-mahardika-fahmi-87a356456/)

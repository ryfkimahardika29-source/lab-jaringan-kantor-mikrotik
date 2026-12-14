# Hasil Uji Lab

Diuji pada 14-12-2026 15:42 WIB di VirtualBox (macOS), RouterOS 7.25.3 (CHR, lisensi gratis).
Dijalankan otomatis dengan `python3 scripts/uji-lab.py`. Semua keluaran di bawah
adalah keluaran asli dari lab, bukan perkiraan.

**Ringkasan: 12 dari 12 uji lulus.**

| ID | Yang diuji | Hasil yang diharapkan | Hasil aktual | Status |
|----|------------|------------------------|--------------|:------:|
| U-01 | DHCP per VLAN | Tiap PC dapat IP dari VLAN-nya | Ketiga PC dapat IP sesuai VLAN (.10.10, .20.10, .30.10) | ✅ Lulus |
| U-02 | Internet dari semua VLAN | Ping 1.1.1.1 dibalas | Balasan 5/5, 5/5, 5/5 (Staff, Keuangan, Tamu) | ✅ Lulus |
| U-03 | DNS lewat router | Nama domain bisa diterjemahkan | google.com berhasil diterjemahkan di ketiga PC | ✅ Lulus |
| U-04 | Isolasi VLAN Tamu | Tamu tidak bisa menjangkau Staff/Keuangan, tercatat di log | 0 balasan ke Staff dan Keuangan, 6 entri baru di log BLOK-TAMU | ✅ Lulus |
| U-05 | Isolasi Staff dan Keuangan | Staff dan Keuangan tidak saling menjangkau | 0 balasan di kedua arah, 6 entri baru di log BLOK-FWD | ✅ Lulus |
| U-06 | Akses manajemen dari laptop admin | Router dan switch bisa dikelola dari VLAN 99 | Ping, Winbox, dan SSH ke router dan switch berhasil | ✅ Lulus |
| U-07 | Router tertutup untuk klien | Port Winbox router tidak bisa dibuka dari VLAN klien | Koneksi ke port 8291 dari Tamu dan Staff ditolak (timeout) | ✅ Lulus |
| U-08 | Failover: kabel ISP1 dicabut | Internet pindah ke ISP2 tanpa putus lama | Pindah ke ISP2 dalam 0.6 detik; ping PC-STAFF 39/40 terbalas selama failover | ✅ Lulus |
| U-09 | Failback: kabel ISP1 dipasang lagi | Internet kembali ke ISP1 otomatis | Kembali ke ISP1 dalam 2.3 detik, tercatat di log | ✅ Lulus |
| U-10 | Failover: ISP1 menyala tapi internet putus | Gangguan di sisi ISP terdeteksi lewat host cek | Terdeteksi dan pindah ke ISP2 dalam 23.4 detik, internet tetap jalan; kembali ke ISP1 dalam 7.1 detik | ✅ Lulus |
| U-11 | Limit bandwidth Tamu (PCQ) | Tamu dibatasi sekitar 512 kbps per perangkat | Tamu stabil 498 kbps (1 MB dalam 19 detik); Staff 932 kbps (1 MB dalam 9 detik) | ✅ Lulus |
| U-12 | Backup otomatis | Scheduler membuat file backup konfigurasi | File backup-R-KANTOR.rsc terbentuk | ✅ Lulus |

## Bukti

### U-01 · DHCP per VLAN

```text
PC-STAFF> :put [/ip dhcp-client get [find] address]
    192.168.10.10/24
PC-KEUANGAN> :put [/ip dhcp-client get [find] address]
    192.168.20.10/24
PC-TAMU> :put [/ip dhcp-client get [find] address]
    192.168.30.10/24
```

### U-02 · Internet dari semua VLAN

```text
PC-STAFF> /ping 1.1.1.1 count=5
    sent=5 received=5
PC-KEUANGAN> /ping 1.1.1.1 count=5
    sent=5 received=5
PC-TAMU> /ping 1.1.1.1 count=5
    sent=5 received=5
```

### U-03 · DNS lewat router

```text
PC-STAFF> :put [:resolve google.com]
    142.251.10.139
PC-KEUANGAN> :put [:resolve google.com]
    142.251.10.102
PC-TAMU> :put [:resolve google.com]
    142.251.10.139
```

### U-04 · Isolasi VLAN Tamu

```text
# kontrol: PC tujuan hidup
R-KANTOR> /ping 192.168.10.10 count=2
    sent=2 received=2
R-KANTOR> /ping 192.168.20.10 count=2
    sent=2 received=2
# uji dari VLAN Tamu
PC-TAMU> /ping 192.168.10.10 count=3
    sent=3 received=0
PC-TAMU> /ping 192.168.20.10 count=3
    sent=3 received=0
R-KANTOR log BLOK-TAMU: 6 -> 12 entri
```

### U-05 · Isolasi Staff dan Keuangan

```text
PC-STAFF> /ping 192.168.20.10 count=3
    sent=3 received=0
PC-KEUANGAN> /ping 192.168.10.10 count=3
    sent=3 received=0
R-KANTOR log BLOK-FWD: 6 -> 12 entri
```

### U-06 · Akses manajemen dari laptop admin

```text
laptop$ ping -c 3 192.168.56.1   (R-KANTOR)
    3 packets transmitted, 3 packets received, 0.0% packet loss
laptop$ nc -z 192.168.56.1 8291   (Winbox) -> terbuka
laptop$ nc -z 192.168.56.1 22   (SSH) -> terbuka
laptop$ ping -c 3 192.168.56.2   (SW-KANTOR)
    3 packets transmitted, 3 packets received, 0.0% packet loss
laptop$ nc -z 192.168.56.2 8291   (Winbox) -> terbuka
laptop$ nc -z 192.168.56.2 22   (SSH) -> terbuka
```

### U-07 · Router tertutup untuk klien

```text
PC-TAMU> /tool fetch url=http://192.168.30.1:8291/ output=none idle-timeout=5s
    failure: timeout connecting
PC-STAFF> /tool fetch url=http://192.168.10.1:8291/ output=none idle-timeout=5s
    failure: timeout connecting
```

### U-08 · Failover: kabel ISP1 dicabut

```text
Gateway awal: 8.8.4.4
Kabel ISP1 dicabut (VBoxManage controlvm R-KANTOR setlinkstate1 off)
Gateway aktif menjadi 208.67.222.222 setelah 0.6 detik
PC-STAFF> /ping 1.1.1.1 count=40
    sent=40 received=39
Log 'FAILOVER: ISP1 putus' muncul: ya

R-KANTOR> /ip route print where dst-address=0.0.0.0/0
Flags: I - INACTIVE, A - ACTIVE; s - STATIC
Columns: DST-ADDRESS, GATEWAY, ROUTING-TABLE, DISTANCE
#    DST-ADDRESS  GATEWAY         ROUTING-TABLE  DISTANCE
;;; Internet via ISP1 (utama)
0 Is 0.0.0.0/0    8.8.4.4         main                  1
;;; Internet via ISP2 (cadangan)
1 As 0.0.0.0/0    208.67.222.222  main                  2
```

### U-09 · Failback: kabel ISP1 dipasang lagi

```text
Kabel ISP1 dipasang lagi (setlinkstate1 on)
Gateway aktif kembali 8.8.4.4 setelah 2.3 detik

R-KANTOR> /ip route print where dst-address=0.0.0.0/0
Flags: A - ACTIVE; s - STATIC
Columns: DST-ADDRESS, GATEWAY, ROUTING-TABLE, DISTANCE
#    DST-ADDRESS  GATEWAY         ROUTING-TABLE  DISTANCE
;;; Internet via ISP1 (utama)
0 As 0.0.0.0/0    8.8.4.4         main                  1
;;; Internet via ISP2 (cadangan)
1  s 0.0.0.0/0    208.67.222.222  main                  2

R-KANTOR> /log print where message~"FAILOVER" and topics~"script"
 2026-12-14 15:34:10 script,warning FAILOVER: ISP1 pulih, internet kembali ke ISP1
 2026-12-14 15:36:00 script,warning FAILOVER: ISP1 putus, internet dialihkan ke ISP2
 2026-12-14 15:36:40 script,warning FAILOVER: ISP1 pulih, internet kembali ke ISP1
 2026-12-14 15:36:50 script,warning FAILOVER: ISP1 putus, internet dialihkan ke ISP2
 2026-12-14 15:37:30 script,warning FAILOVER: ISP1 pulih, internet kembali ke ISP1
 2026-12-14 15:40:20 script,warning FAILOVER: ISP1 putus, internet dialihkan ke ISP2
 2026-12-14 15:41:00 script,warning FAILOVER: ISP1 pulih, internet kembali ke ISP1
```

### U-10 · Failover: ISP1 menyala tapi internet putus

```text
Simulasi: ping router ke host cek 8.8.4.4 diblokir (kabel tetap terpasang)
R-KANTOR> /ip firewall raw add chain=output dst-address=8.8.4.4 protocol=icmp action=drop comment="SIMULASI-UJI internet ISP1 putus"
Gateway aktif menjadi 208.67.222.222 setelah 23.4 detik
PC-STAFF> /ping 1.1.1.1 count=3
    sent=3 received=3
Aturan simulasi dihapus, kembali ke 8.8.4.4 setelah 7.1 detik
```

### U-11 · Limit bandwidth Tamu (PCQ)

```text
PC-STAFF> /tool fetch url=http://cachefly.cachefly.net/1mb.test output=none
    progres (detik:KiB): 1:214 2:214 3:398 4:516 5:633 6:751 7:870 8:987 9:1024
    selesai: 1024 KiB dalam 9 detik -> rata-rata 932 kbps, kecepatan stabil 967 kbps

PC-TAMU> /tool fetch url=http://cachefly.cachefly.net/1mb.test output=none
    progres (detik:KiB): 1:71 2:114 3:117 4:117 5:181 6:236 7:296 8:358 9:420 10:482 11:543 12:604 13:666 14:726 15:788 16:850 17:911 18:971 19:1024
    selesai: 1024 KiB dalam 19 detik -> rata-rata 442 kbps, kecepatan stabil 498 kbps
```

### U-12 · Backup otomatis

```text
R-KANTOR> /system scheduler print detail
0  ;;; Backup konfigurasi otomatis setiap hari jam 02.00
   name="backup-harian" start-date=2026-12-14 start-time=02:00:00 interval=1d
   on-event=/export file=backup-R-KANTOR owner="admin"
   policy=ftp,reboot,read,write,policy,test,password,sniff,sensitive,romon
   run-count=0 next-run=2026-12-15 02:00:00

Isi scheduler dijalankan, lalu:
R-KANTOR> /file print where name~"backup-R-KANTOR"
Columns: NAME, TYPE, SIZE, LAST-MODIFIED
# NAME                 TYPE    SIZE    LAST-MODIFIED      
0 backup-R-KANTOR.rsc  script  7.0KiB  2026-12-14 15:42:09
```

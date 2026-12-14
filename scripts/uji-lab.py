#!/usr/bin/env python3
"""Menjalankan 12 skenario uji lab dan menulis hasilnya ke docs/hasil-uji.md.

Pemakaian (dari folder proyek, setelah semua konfigurasi diterapkan):
  python3 scripts/uji-lab.py

Uji failover mencabut kabel ISP1 secara virtual (VBoxManage setlinkstate),
jadi jalankan di komputer yang menjalankan VirtualBox. Durasi sekitar 4 menit.
"""
import datetime
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from routeros_konsol import Konsol  # noqa: E402

PROYEK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILE_UJI = "http://cachefly.cachefly.net/1mb.test"   # file 1 MB untuk uji kecepatan
GW_ISP1, GW_ISP2 = "8.8.4.4", "208.67.222.222"     # host cek di rute default
PC = {"PC-STAFF": "192.168.10.10", "PC-KEUANGAN": "192.168.20.10", "PC-TAMU": "192.168.30.10"}

sesi = {}
hasil = []


# ---------------------------------------------------------------- pembantu
def konsol(vm):
    if vm not in sesi:
        k = Konsol(vm)
        k.login(password=os.environ.get("ROS_PASSWORD", ""))
        sesi[vm] = k
    return sesi[vm]


def ros(vm, perintah, timeout=60):
    return konsol(vm).jalankan(perintah, timeout=timeout)


def nilai(vm, perintah):
    """Jalankan perintah :put dan kembalikan baris terakhirnya."""
    keluaran = ros(vm, perintah).strip().splitlines()
    return keluaran[-1].strip() if keluaran else ""


def sh(*cmd, timeout=60):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return r.returncode, (r.stdout + r.stderr).strip()


def ringkas_ping(keluaran):
    # RouterOS mencetak ringkasan sementara tiap 20 ping; yang dipakai ringkasan terakhir
    semua = re.findall(r"sent=(\d+) received=(\d+)", keluaran)
    return (int(semua[-1][0]), int(semua[-1][1])) if semua else (0, 0)


def ping(vm, tujuan, n=3):
    keluaran = ros(vm, "/ping %s count=%d" % (tujuan, n), timeout=n * 3 + 20)
    kirim, terima = ringkas_ping(keluaran)
    return terima, "%s> /ping %s count=%d\n    sent=%d received=%d" % (vm, tujuan, n, kirim, terima)


def gateway_aktif():
    return nilai("R-KANTOR",
                 ":put [/ip route get [find where dst-address=0.0.0.0/0 and active] gateway]")


def jumlah_log(teks):
    # hanya kejadian sungguhan (topik script/firewall), bukan catatan "konfigurasi ditambahkan"
    try:
        return int(nilai("R-KANTOR", ':put [:len [/log find where message~"%s" and '
                                     '(topics~"script" or topics~"firewall")]]' % teks))
    except ValueError:
        return -1


def tunggu_gateway(target, batas):
    """Pantau rute default tiap detik sampai gateway = target. Kembalikan detik atau None."""
    t0 = time.time()
    while time.time() - t0 < batas:
        if gateway_aktif() == target:
            return round(time.time() - t0, 1)
        time.sleep(1)
    return None


def tunggu_log(teks, awal, batas=30):
    t0 = time.time()
    while time.time() - t0 < batas:
        if jumlah_log(teks) > awal:
            return True
        time.sleep(2)
    return False


def catat(uid, nama, harapan, aktual, lulus, bukti):
    hasil.append(dict(id=uid, nama=nama, harapan=harapan, aktual=aktual, lulus=lulus, bukti=bukti))
    print("%-5s %s  %s: %s" % ("LULUS" if lulus else "GAGAL", uid, nama, aktual), flush=True)


# ---------------------------------------------------------------- skenario uji
def u01():
    bukti, ok = [], True
    for vm, ip in PC.items():
        alamat = nilai(vm, ":put [/ip dhcp-client get [find] address]")
        ok &= alamat == ip + "/24"
        bukti.append("%s> :put [/ip dhcp-client get [find] address]\n    %s" % (vm, alamat))
    catat("U-01", "DHCP per VLAN", "Tiap PC dapat IP dari VLAN-nya",
          "Ketiga PC dapat IP sesuai VLAN (.10.10, .20.10, .30.10)" if ok else "Ada IP yang tidak sesuai",
          ok, "\n".join(bukti))


def u02():
    bukti, ok, ringkas = [], True, []
    for vm in PC:
        terima, b = ping(vm, "1.1.1.1", 5)
        ok &= terima >= 4
        ringkas.append("%d/5" % terima)
        bukti.append(b)
    catat("U-02", "Internet dari semua VLAN", "Ping 1.1.1.1 dibalas",
          "Balasan " + ", ".join(ringkas) + " (Staff, Keuangan, Tamu)", ok, "\n".join(bukti))


def u03():
    bukti, ok = [], True
    for vm in PC:
        ip = nilai(vm, ":put [:resolve google.com]")
        ok &= bool(re.fullmatch(r"\d+\.\d+\.\d+\.\d+", ip))
        bukti.append("%s> :put [:resolve google.com]\n    %s" % (vm, ip))
    catat("U-03", "DNS lewat router", "Nama domain bisa diterjemahkan",
          "google.com berhasil diterjemahkan di ketiga PC" if ok else "Ada PC yang gagal resolve DNS",
          ok, "\n".join(bukti))


def u04():
    bukti = []
    # kontrol: PC tujuan memang hidup (router bisa ping keduanya)
    k1, b1 = ping("R-KANTOR", PC["PC-STAFF"], 2)
    k2, b2 = ping("R-KANTOR", PC["PC-KEUANGAN"], 2)
    bukti += ["# kontrol: PC tujuan hidup", b1, b2, "# uji dari VLAN Tamu"]
    log0 = jumlah_log("BLOK-TAMU")
    t1, b3 = ping("PC-TAMU", PC["PC-STAFF"], 3)
    t2, b4 = ping("PC-TAMU", PC["PC-KEUANGAN"], 3)
    log1 = jumlah_log("BLOK-TAMU")
    bukti += [b3, b4, "R-KANTOR log BLOK-TAMU: %d -> %d entri" % (log0, log1)]
    ok = k1 == 2 and k2 == 2 and t1 == 0 and t2 == 0 and log1 > log0
    catat("U-04", "Isolasi VLAN Tamu", "Tamu tidak bisa menjangkau Staff/Keuangan, tercatat di log",
          "0 balasan ke Staff dan Keuangan, %d entri baru di log BLOK-TAMU" % (log1 - log0),
          ok, "\n".join(bukti))


def u05():
    log0 = jumlah_log("BLOK-FWD")
    t1, b1 = ping("PC-STAFF", PC["PC-KEUANGAN"], 3)
    t2, b2 = ping("PC-KEUANGAN", PC["PC-STAFF"], 3)
    log1 = jumlah_log("BLOK-FWD")
    ok = t1 == 0 and t2 == 0 and log1 > log0
    catat("U-05", "Isolasi Staff dan Keuangan", "Staff dan Keuangan tidak saling menjangkau",
          "0 balasan di kedua arah, %d entri baru di log BLOK-FWD" % (log1 - log0),
          ok, "\n".join([b1, b2, "R-KANTOR log BLOK-FWD: %d -> %d entri" % (log0, log1)]))


def u06():
    bukti, ok = [], True
    for host, nama in (("192.168.56.1", "R-KANTOR"), ("192.168.56.2", "SW-KANTOR")):
        rc, out = sh("ping", "-c", "3", "-t", "5", host)
        baris = [b for b in out.splitlines() if "packets transmitted" in b]
        ok &= rc == 0
        bukti.append("laptop$ ping -c 3 %s   (%s)\n    %s" % (host, nama, baris[0] if baris else out[-80:]))
        for port, layanan in ((8291, "Winbox"), (22, "SSH")):
            rc, _ = sh("nc", "-z", "-G", "3", host, str(port))
            ok &= rc == 0
            bukti.append("laptop$ nc -z %s %d   (%s) -> %s" % (host, port, layanan, "terbuka" if rc == 0 else "tertutup"))
    catat("U-06", "Akses manajemen dari laptop admin", "Router dan switch bisa dikelola dari VLAN 99",
          "Ping, Winbox, dan SSH ke router dan switch berhasil" if ok else "Ada akses manajemen yang gagal",
          ok, "\n".join(bukti))


def u07():
    bukti, ok = [], True
    for vm, gw in (("PC-TAMU", "192.168.30.1"), ("PC-STAFF", "192.168.10.1")):
        cmd = "/tool fetch url=http://%s:8291/ output=none idle-timeout=5s" % gw
        out = ros(vm, cmd, timeout=60)
        ditolak = "failure" in out or "timeout" in out
        ok &= ditolak
        bukti.append("%s> %s\n    %s" % (vm, cmd, out.strip().splitlines()[-1] if out.strip() else ""))
    catat("U-07", "Router tertutup untuk klien", "Port Winbox router tidak bisa dibuka dari VLAN klien",
          "Koneksi ke port 8291 dari Tamu dan Staff ditolak (timeout)" if ok else "Port router terbuka untuk klien",
          ok, "\n".join(bukti))


def u08_u09():
    gw0 = gateway_aktif()
    putus0 = jumlah_log("FAILOVER: ISP1 putus")
    pulih0 = jumlah_log("FAILOVER: ISP1 pulih")
    staff = konsol("PC-STAFF")
    staff.mulai("/ping 1.1.1.1 count=40")
    time.sleep(5)
    sh("VBoxManage", "controlvm", "R-KANTOR", "setlinkstate1", "off")
    detik_pindah = tunggu_gateway(GW_ISP2, 30)
    kirim, terima = ringkas_ping(staff.selesai(timeout=90))
    ada_log_putus = tunggu_log("FAILOVER: ISP1 putus", putus0)
    rute = ros("R-KANTOR", "/ip route print where dst-address=0.0.0.0/0")
    ok = gw0 == GW_ISP1 and detik_pindah is not None and terima >= kirim - 3 and ada_log_putus
    catat("U-08", "Failover: kabel ISP1 dicabut", "Internet pindah ke ISP2 tanpa putus lama",
          "Pindah ke ISP2 dalam %s detik; ping PC-STAFF %d/%d terbalas selama failover"
          % (detik_pindah, terima, kirim), ok,
          "Gateway awal: %s\nKabel ISP1 dicabut (VBoxManage controlvm R-KANTOR setlinkstate1 off)\n"
          "Gateway aktif menjadi %s setelah %s detik\nPC-STAFF> /ping 1.1.1.1 count=40\n    sent=%d received=%d\n"
          "Log 'FAILOVER: ISP1 putus' muncul: %s\n\nR-KANTOR> /ip route print where dst-address=0.0.0.0/0\n%s"
          % (gw0, GW_ISP2, detik_pindah, kirim, terima, "ya" if ada_log_putus else "tidak", rute))

    sh("VBoxManage", "controlvm", "R-KANTOR", "setlinkstate1", "on")
    detik_kembali = tunggu_gateway(GW_ISP1, 90)
    ada_log_pulih = tunggu_log("FAILOVER: ISP1 pulih", pulih0)
    rute = ros("R-KANTOR", "/ip route print where dst-address=0.0.0.0/0")
    log = ros("R-KANTOR", '/log print where message~"FAILOVER" and topics~"script"')
    ok = detik_kembali is not None and ada_log_pulih
    catat("U-09", "Failback: kabel ISP1 dipasang lagi", "Internet kembali ke ISP1 otomatis",
          "Kembali ke ISP1 dalam %s detik, tercatat di log" % detik_kembali, ok,
          "Kabel ISP1 dipasang lagi (setlinkstate1 on)\nGateway aktif kembali %s setelah %s detik\n\n"
          "R-KANTOR> /ip route print where dst-address=0.0.0.0/0\n%s\n\n"
          "R-KANTOR> /log print where message~\"FAILOVER\" and topics~\"script\"\n%s"
          % (GW_ISP1, detik_kembali, rute, log))


def u10():
    tambah = ('/ip firewall raw add chain=output dst-address=%s protocol=icmp action=drop '
              'comment="SIMULASI-UJI internet ISP1 putus"' % GW_ISP1)
    ros("R-KANTOR", tambah)
    detik_pindah = tunggu_gateway(GW_ISP2, 60)
    internet, b = ping("PC-STAFF", "1.1.1.1", 3)
    ros("R-KANTOR", '/ip firewall raw remove [find where comment~"SIMULASI-UJI"]')
    detik_kembali = tunggu_gateway(GW_ISP1, 90)
    ok = detik_pindah is not None and internet >= 2 and detik_kembali is not None
    catat("U-10", "Failover: ISP1 menyala tapi internet putus",
          "Gangguan di sisi ISP terdeteksi lewat host cek",
          "Terdeteksi dan pindah ke ISP2 dalam %s detik, internet tetap jalan; kembali ke ISP1 dalam %s detik"
          % (detik_pindah, detik_kembali), ok,
          "Simulasi: ping router ke host cek %s diblokir (kabel tetap terpasang)\nR-KANTOR> %s\n"
          "Gateway aktif menjadi %s setelah %s detik\n%s\nAturan simulasi dihapus, kembali ke %s setelah %s detik"
          % (GW_ISP1, tambah, GW_ISP2, detik_pindah, b, GW_ISP1, detik_kembali))


def u11():
    KBPS = 1024 * 8 / 1000  # 1 KiB per detik = 8,192 kbps
    bukti, data = [], {}
    for vm in ("PC-STAFF", "PC-TAMU"):
        cmd = "/tool fetch url=%s output=none" % FILE_UJI
        out = ros(vm, cmd, timeout=180)
        # /tool fetch mencetak progres tiap detik: downloaded, total, duration
        sampel = {}
        for kib, total, dtk in re.findall(
                r"downloaded: (\d+)KiB\s+total: (\d+)KiB\s+duration: (\d+)s", out):
            sampel[int(dtk)] = (int(kib), int(total))
        if not sampel:
            bukti.append("%s> %s\n%s" % (vm, cmd, out))
            continue
        t_akhir = max(sampel)
        kib_akhir, total = sampel[t_akhir]
        rata = kib_akhir * KBPS / t_akhir
        # kecepatan stabil: mulai detik ke-5 (setelah TCP slow start) sampai sebelum selesai
        tengah = sorted((t, k) for t, (k, _) in sampel.items() if t >= 5 and k < total)
        stabil = ((tengah[-1][1] - tengah[0][1]) * KBPS / (tengah[-1][0] - tengah[0][0])
                  if len(tengah) >= 2 else rata)
        data[vm] = dict(rata=rata, stabil=stabil, detik=t_akhir, kib=kib_akhir)
        progres = " ".join("%d:%d" % (t, sampel[t][0]) for t in sorted(sampel))
        bukti.append("%s> %s\n    progres (detik:KiB): %s\n    selesai: %d KiB dalam %d detik"
                     " -> rata-rata %.0f kbps, kecepatan stabil %.0f kbps"
                     % (vm, cmd, progres, kib_akhir, t_akhir, rata, stabil))
    s, t = data.get("PC-STAFF"), data.get("PC-TAMU")
    ok = bool(s and t and 400 <= t["stabil"] <= 600 and s["rata"] > t["rata"] * 1.5)
    aktual = ("Tamu stabil %.0f kbps (1 MB dalam %d detik); Staff %.0f kbps (1 MB dalam %d detik)"
              % (t["stabil"], t["detik"], s["rata"], s["detik"]) if s and t else "Unduhan gagal")
    catat("U-11", "Limit bandwidth Tamu (PCQ)", "Tamu dibatasi sekitar 512 kbps per perangkat",
          aktual, ok, "\n\n".join(bukti))


def u12():
    ros("R-KANTOR", '/file remove [find where name~"backup-R-KANTOR"]')
    jadwal = ros("R-KANTOR", "/system scheduler print detail")
    ros("R-KANTOR", ":execute [/system scheduler get [find name=backup-harian] on-event]")
    time.sleep(6)
    file = ros("R-KANTOR", '/file print where name~"backup-R-KANTOR"')
    ok = "backup-R-KANTOR.rsc" in file
    catat("U-12", "Backup otomatis", "Scheduler membuat file backup konfigurasi",
          "File backup-R-KANTOR.rsc terbentuk" if ok else "File backup tidak terbentuk", ok,
          "R-KANTOR> /system scheduler print detail\n%s\n\nIsi scheduler dijalankan, lalu:\n"
          "R-KANTOR> /file print where name~\"backup-R-KANTOR\"\n%s" % (jadwal, file))


# ---------------------------------------------------------------- laporan
def tulis_laporan(versi):
    lulus = sum(1 for h in hasil if h["lulus"])
    waktu = datetime.datetime.now().strftime("%d-%m-%Y %H:%M")
    baris = [
        "# Hasil Uji Lab",
        "",
        "Diuji pada %s WIB di VirtualBox (macOS), RouterOS %s (CHR, lisensi gratis)." % (waktu, versi),
        "Dijalankan otomatis dengan `python3 scripts/uji-lab.py`. Semua keluaran di bawah",
        "adalah keluaran asli dari lab, bukan perkiraan.",
        "",
        "**Ringkasan: %d dari %d uji lulus.**" % (lulus, len(hasil)),
        "",
        "| ID | Yang diuji | Hasil yang diharapkan | Hasil aktual | Status |",
        "|----|------------|------------------------|--------------|:------:|",
    ]
    for h in hasil:
        baris.append("| %s | %s | %s | %s | %s |" % (
            h["id"], h["nama"], h["harapan"], h["aktual"], "✅ Lulus" if h["lulus"] else "❌ Gagal"))
    baris += ["", "## Bukti", ""]
    for h in hasil:
        baris += ["### %s · %s" % (h["id"], h["nama"]), "", "```text", h["bukti"].strip(), "```", ""]
    with open(os.path.join(PROYEK, "docs", "hasil-uji.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(baris))
    return lulus


def main():
    versi = nilai("R-KANTOR", ":put [/system resource get version]")
    print("RouterOS", versi, flush=True)
    for uji in (u01, u02, u03, u04, u05, u06, u07, u08_u09, u10, u11, u12):
        try:
            uji()
        except Exception as e:  # catat sebagai gagal, lanjutkan uji berikutnya
            catat(uji.__name__.upper().replace("U0", "U-0").replace("U1", "U-1"), uji.__name__,
                  "-", "Error: %s" % e, False, repr(e))
    lulus = tulis_laporan(versi)
    for k in sesi.values():
        k.keluar()
    print("\n%d dari %d uji lulus. Laporan: docs/hasil-uji.md" % (lulus, len(hasil)))
    return 0 if lulus == len(hasil) else 1


if __name__ == "__main__":
    sys.exit(main())

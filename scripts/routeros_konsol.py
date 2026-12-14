#!/usr/bin/env python3
"""Konsol serial RouterOS untuk lab VirtualBox.

Setiap VM lab punya port serial yang dialihkan ke socket Unix (dibuat oleh
buat-lab-virtualbox.sh). Skrip ini login ke konsol itu, lalu:

  terapkan VM FILE.rsc       terapkan file konfigurasi baris per baris
  jalankan VM "PERINTAH"     jalankan satu perintah dan tampilkan hasilnya

Contoh:
  python3 scripts/routeros_konsol.py terapkan R-KANTOR konfigurasi/R-KANTOR.rsc
  python3 scripts/routeros_konsol.py jalankan PC-STAFF "/ping 1.1.1.1 count=3"

Password admin dibaca dari variabel lingkungan ROS_PASSWORD (bawaan kosong,
sesuai CHR yang baru dipasang). Hanya memakai pustaka standar Python 3.
"""
import argparse
import os
import re
import socket
import sys
import time

KONSOL_DIR = os.environ.get(
    "KONSOL_DIR", os.path.expanduser("~/VirtualBox VMs/lab-mikrotik/konsol"))

# Kode warna/kursor terminal dan carriage return dibuang dari keluaran
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b[=>78]|\r")
PROMPT = re.compile(r"\[[^\]\n]+@[^\]\n]+\] >\s*$")
PAGER = re.compile(r"-- \[Q quit[^\n]*$")
TANDA_GAGAL = re.compile(
    r"(failure:|syntax error|bad command name|expected end of command|"
    r"input does not match|no such item|invalid value|ambiguous value|"
    r"already have|not enough permissions|out of range|missing value|"
    r"expected command name)",
    re.IGNORECASE)


class Konsol:
    def __init__(self, vm, timeout=30):
        jalur = os.path.join(KONSOL_DIR, vm + ".sock")
        if not os.path.exists(jalur):
            sys.exit("Socket konsol tidak ada: %s (VM %s sudah menyala?)" % (jalur, vm))
        self.vm = vm
        self.timeout = timeout
        self.s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.s.connect(jalur)
        self.s.settimeout(0.3)
        self.buf = ""

    def _baca(self):
        try:
            data = self.s.recv(65536)
        except socket.timeout:
            return ""
        if not data:
            raise ConnectionError("konsol %s tertutup" % self.vm)
        return data.decode("utf-8", "replace")

    def kirim(self, teks):
        self.s.sendall(teks.encode())

    def tunggu(self, pola, timeout=None):
        """Baca keluaran sampai salah satu pola muncul. Kembalikan (indeks, teks)."""
        batas = time.time() + (timeout or self.timeout)
        while time.time() < batas:
            # kode terminal dibuang dari seluruh buffer, karena bisa terpotong antar-paket
            self.buf = ANSI.sub("", self.buf + self._baca())
            for i, p in enumerate(pola):
                m = p.search(self.buf)
                if m:
                    teks, self.buf = self.buf[:m.end()], self.buf[m.end():]
                    return i, teks
        raise TimeoutError("menunggu konsol %s, keluaran terakhir: %r" % (self.vm, self.buf[-300:]))

    def login(self, user="admin", password=""):
        pola = [
            re.compile(r"Login: ?$"),
            re.compile(r"Password: ?$"),
            re.compile(r"\[Y/n\]:? ?$"),
            PROMPT,
            re.compile(r"new password> ?$"),
        ]
        # Catatan: RouterOS 7 meminta password baru saat login pertama. Untuk lab,
        # permintaan itu dilewati dengan Ctrl-C. Ganti password dengan /password
        # sebelum perangkat dipakai di luar lab.
        self.kirim("\r")
        while True:
            i, _ = self.tunggu(pola, timeout=90)
            if i == 0:
                # +c: tanpa warna, +t: tanpa deteksi terminal (keluaran polos)
                self.kirim(user + "+ct\r")
            elif i == 1:
                self.kirim(password + "\r")
            elif i == 2:
                self.kirim("n\r")
            elif i == 3:
                return
            else:
                self.kirim("\x03")  # Ctrl-C: lewati penggantian password

    def kuras(self, detik=0.4):
        """Buang sisa keluaran lama (misalnya prompt ganda setelah login)."""
        batas = time.time() + detik
        while time.time() < batas:
            self._baca()
        self.buf = ""

    def mulai(self, perintah):
        """Kirim perintah tanpa menunggu selesai (dipakai untuk ping panjang)."""
        self.kuras()
        self._perintah = perintah
        self.kirim(perintah + "\r")

    def selesai(self, timeout=None):
        """Tunggu perintah yang dikirim lewat mulai() selesai, kembalikan keluarannya."""
        hasil = ""
        while True:
            i, teks = self.tunggu([PROMPT, PAGER], timeout)
            hasil += teks
            if i == 0:
                break
            self.kirim(" ")  # lanjutkan tampilan yang berhenti
        hasil = buang_gema(hasil, self._perintah)
        hasil = PROMPT.sub("", hasil.rstrip())
        # buang baris status sementara dari perintah pemantau (mis. /tool fetch)
        baris = [b for b in hasil.split("\n")
                 if "Q quit" not in b and not re.search(r"status: (connecting|downloading)", b)]
        return "\n".join(baris).strip("\n")

    def jalankan(self, perintah, timeout=None):
        """Jalankan satu perintah dan kembalikan keluarannya (tanpa gema dan prompt)."""
        self.mulai(perintah)
        return self.selesai(timeout)

    def keluar(self):
        try:
            self.kirim("/quit\r")
            time.sleep(0.5)
        finally:
            self.s.close()


def buang_gema(hasil, perintah):
    """Buang gema perintah di awal keluaran. Gema bisa terpotong ke baris baru
    jika perintahnya lebih panjang dari lebar terminal."""
    i, j = 0, 0
    teks = hasil.lstrip("\n ")
    while i < len(teks) and j < len(perintah):
        if teks[i] == perintah[j]:
            i, j = i + 1, j + 1
        elif teks[i] == "\n":
            i += 1
        else:
            break
    if j == len(perintah):
        return teks[i:]
    ekor = perintah[-25:]
    pos = hasil.find(ekor)
    return hasil[pos + len(ekor):] if pos >= 0 else hasil


def baca_rsc(jalur):
    """Ubah file .rsc menjadi daftar perintah (lewati komentar dan baris kosong)."""
    perintah, sambung = [], ""
    with open(jalur, encoding="utf-8") as f:
        for baris in f:
            baris = baris.rstrip()
            if sambung:
                baris, sambung = sambung + baris.lstrip(), ""
            if baris.endswith("\\"):
                sambung = baris[:-1]
                continue
            if baris.strip() and not baris.lstrip().startswith("#"):
                perintah.append(baris.strip())
    return perintah


def main():
    ap = argparse.ArgumentParser(description="Konsol serial RouterOS untuk lab VirtualBox")
    sub = ap.add_subparsers(dest="aksi", required=True)
    t = sub.add_parser("terapkan", help="terapkan file .rsc")
    t.add_argument("vm")
    t.add_argument("file")
    t.add_argument("--lanjut", action="store_true", help="tetap lanjut walau ada perintah gagal")
    j = sub.add_parser("jalankan", help="jalankan satu perintah")
    j.add_argument("vm")
    j.add_argument("perintah")
    j.add_argument("--timeout", type=int, default=60)
    args = ap.parse_args()

    k = Konsol(args.vm)
    k.login(password=os.environ.get("ROS_PASSWORD", ""))
    try:
        if args.aksi == "jalankan":
            print(k.jalankan(args.perintah, timeout=args.timeout))
            return 0
        daftar = baca_rsc(args.file)
        gagal = 0
        for n, cmd in enumerate(daftar, 1):
            keluaran = k.jalankan(cmd)
            if TANDA_GAGAL.search(keluaran):
                gagal += 1
                print("[%3d/%d] GAGAL  %s\n          %s" % (n, len(daftar), cmd, keluaran.strip()))
                if not args.lanjut:
                    return 1
            else:
                print("[%3d/%d] OK     %s" % (n, len(daftar), cmd[:100]))
        print("\n%s: %d perintah, %d gagal" % (args.vm, len(daftar), gagal))
        return 1 if gagal else 0
    finally:
        k.keluar()


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env bash
# =====================================================================
#  Membuat 5 VM lab di VirtualBox dari satu image MikroTik CHR (.vdi):
#    R-KANTOR, SW-KANTOR, PC-STAFF, PC-KEUANGAN, PC-TAMU
#
#  Prasyarat : VirtualBox 7 terpasang (perintah VBoxManage tersedia)
#  Pemakaian : ./scripts/buat-lab-virtualbox.sh ~/Downloads/chr-7.xx.vdi
#
#  Setiap VM memakai RAM 256 MB. Konsol serial tiap VM dialihkan ke
#  socket di $KONSOL_DIR agar bisa dipakai scripts/routeros_konsol.py.
# =====================================================================
set -euo pipefail

CHR_VDI="${1:-}"
if [[ -z "$CHR_VDI" || ! -f "$CHR_VDI" ]]; then
  echo "Pemakaian: $0 /path/ke/chr-7.xx.vdi" >&2
  exit 1
fi
command -v VBoxManage >/dev/null || { echo "VBoxManage tidak ditemukan. Pasang VirtualBox dulu." >&2; exit 1; }

LAB_DIR="${LAB_DIR:-$HOME/VirtualBox VMs/lab-mikrotik}"
KONSOL_DIR="${KONSOL_DIR:-$LAB_DIR/konsol}"
IP_LAPTOP_ADMIN="192.168.56.10"
mkdir -p "$LAB_DIR" "$KONSOL_DIR"

# ---------- Host-only: menyambungkan laptop ini ke VLAN 99 (manajemen) ----------
# VirtualBox 7 di macOS memakai "host-only network" berbasis vmnet Apple.
# Laptop host mendapat alamat terendah dari rentang (192.168.56.10).
HOSTONLY_NET="lab-mgmt"
if ! VBoxManage list hostonlynets | grep -qE "^Name: +$HOSTONLY_NET$"; then
  VBoxManage hostonlynet add --name="$HOSTONLY_NET" --netmask=255.255.255.0 \
    --lower-ip="$IP_LAPTOP_ADMIN" --upper-ip=192.168.56.20 --enable
fi
echo "Host-only network $HOSTONLY_NET: laptop admin = $IP_LAPTOP_ADMIN"

buat_vm() {
  local nama="$1"; shift
  if VBoxManage showvminfo "$nama" >/dev/null 2>&1; then
    echo "- $nama sudah ada, dilewati"
    return
  fi
  echo "- Membuat $nama"
  VBoxManage createvm --name "$nama" --ostype Linux_64 --basefolder "$LAB_DIR" --register >/dev/null
  VBoxManage modifyvm "$nama" --memory 256 --cpus 1 --audio-driver none \
    --boot1 disk --boot2 none --boot3 none --boot4 none \
    --uart1 0x3F8 4 --uart-mode1 server "$KONSOL_DIR/$nama.sock"
  VBoxManage storagectl "$nama" --name SATA --add sata --controller IntelAhci --portcount 1
  VBoxManage clonemedium disk "$CHR_VDI" "$LAB_DIR/$nama/$nama.vdi" >/dev/null
  VBoxManage storageattach "$nama" --storagectl SATA --port 0 --device 0 --type hdd \
    --medium "$LAB_DIR/$nama/$nama.vdi"
  VBoxManage modifyvm "$nama" "$@"
}

# ---------- Router: 2 ISP (NAT VirtualBox) + 1 trunk ----------
# Adapter NAT ke-1 memakai 10.0.2.0/24, adapter NAT ke-2 memakai 10.0.3.0/24.
buat_vm R-KANTOR \
  --nic1 nat --nic-type1 virtio --cable-connected1 on \
  --nic2 nat --nic-type2 virtio --cable-connected2 on \
  --nic3 intnet --intnet3 lab-trunk --nic-type3 virtio --nic-promisc3 allow-all

# ---------- Switch: 1 trunk + 4 port akses ----------
buat_vm SW-KANTOR \
  --nic1 intnet --intnet1 lab-trunk    --nic-type1 virtio --nic-promisc1 allow-all \
  --nic2 intnet --intnet2 lab-staff    --nic-type2 virtio --nic-promisc2 allow-all \
  --nic3 intnet --intnet3 lab-keuangan --nic-type3 virtio --nic-promisc3 allow-all \
  --nic4 intnet --intnet4 lab-tamu     --nic-type4 virtio --nic-promisc4 allow-all \
  --nic5 hostonlynet --host-only-net5 "$HOSTONLY_NET" --nic-type5 virtio --nic-promisc5 allow-all

# ---------- PC uji (MAC tetap, cocok dengan static lease di R-KANTOR) ----------
buat_vm PC-STAFF    --nic1 intnet --intnet1 lab-staff    --nic-type1 virtio --mac-address1 080027001010
buat_vm PC-KEUANGAN --nic1 intnet --intnet1 lab-keuangan --nic-type1 virtio --mac-address1 080027002010
buat_vm PC-TAMU     --nic1 intnet --intnet1 lab-tamu     --nic-type1 virtio --mac-address1 080027003010

# ---------- Nyalakan semua VM tanpa jendela ----------
for vm in R-KANTOR SW-KANTOR PC-STAFF PC-KEUANGAN PC-TAMU; do
  if VBoxManage list runningvms | grep -q "\"$vm\""; then
    echo "- $vm sudah menyala"
  else
    VBoxManage startvm "$vm" --type headless >/dev/null && echo "- $vm dinyalakan"
  fi
done

echo
echo "Lab siap. Tunggu sekitar 30 detik sampai RouterOS selesai boot, lalu terapkan konfigurasi:"
echo "  python3 scripts/routeros_konsol.py terapkan SW-KANTOR konfigurasi/SW-KANTOR.rsc"
echo "  python3 scripts/routeros_konsol.py terapkan R-KANTOR  konfigurasi/R-KANTOR.rsc"
echo "  (lalu PC-STAFF, PC-KEUANGAN, PC-TAMU dengan file .rsc masing-masing)"

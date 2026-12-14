#!/usr/bin/env bash
# Mematikan dan menghapus semua VM lab (beserta disk-nya) dari VirtualBox.
set -euo pipefail

for vm in PC-TAMU PC-KEUANGAN PC-STAFF SW-KANTOR R-KANTOR; do
  if VBoxManage showvminfo "$vm" >/dev/null 2>&1; then
    VBoxManage controlvm "$vm" poweroff >/dev/null 2>&1 || true
    sleep 2
    VBoxManage unregistervm "$vm" --delete >/dev/null
    echo "- $vm dihapus"
  fi
done

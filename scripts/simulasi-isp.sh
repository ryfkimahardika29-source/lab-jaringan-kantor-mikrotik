#!/usr/bin/env bash
# Mensimulasikan kabel ISP dicabut atau dipasang lagi di R-KANTOR.
#
# Pemakaian:
#   ./scripts/simulasi-isp.sh putus isp1      # cabut kabel ISP1
#   ./scripts/simulasi-isp.sh sambung isp1    # pasang lagi kabel ISP1
set -euo pipefail

aksi="${1:-}"; isp="${2:-}"
case "$isp" in
  isp1) port=1 ;;
  isp2) port=2 ;;
  *) echo "Pemakaian: $0 putus|sambung isp1|isp2" >&2; exit 1 ;;
esac
case "$aksi" in
  putus)   VBoxManage controlvm R-KANTOR setlinkstate$port off ;;
  sambung) VBoxManage controlvm R-KANTOR setlinkstate$port on ;;
  *) echo "Pemakaian: $0 putus|sambung isp1|isp2" >&2; exit 1 ;;
esac
echo "Kabel $(echo "$isp" | tr '[:lower:]' '[:upper:]') di R-KANTOR: $aksi"

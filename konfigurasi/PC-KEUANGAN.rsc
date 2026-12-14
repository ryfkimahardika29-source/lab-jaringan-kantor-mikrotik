# =====================================================================
#  PC-KEUANGAN - PC uji divisi Keuangan (MikroTik CHR dipakai sebagai klien)
#  Terhubung ke port akses VLAN 20 di SW-KANTOR, IP didapat dari DHCP
#  (IP tetap 192.168.20.10 lewat static lease di R-KANTOR).
# =====================================================================
/system identity set name=PC-KEUANGAN
/system clock set time-zone-name=Asia/Jakarta
/ip dhcp-client remove [find]
/ip dhcp-client add interface=ether1 comment="IP otomatis dari R-KANTOR"
/ip neighbor discovery-settings set discover-interface-list=none

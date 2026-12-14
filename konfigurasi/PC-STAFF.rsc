# =====================================================================
#  PC-STAFF - PC uji divisi Staff (MikroTik CHR dipakai sebagai klien)
#  Terhubung ke port akses VLAN 10 di SW-KANTOR, IP didapat dari DHCP
#  (IP tetap 192.168.10.10 lewat static lease di R-KANTOR).
# =====================================================================
/system identity set name=PC-STAFF
/system clock set time-zone-name=Asia/Jakarta
/ip dhcp-client remove [find]
/ip dhcp-client add interface=ether1 comment="IP otomatis dari R-KANTOR"
/ip neighbor discovery-settings set discover-interface-list=none

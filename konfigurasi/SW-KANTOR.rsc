# =====================================================================
#  SW-KANTOR - Switch distribusi (MikroTik CHR, RouterOS v7)
#  Bridge dengan VLAN filtering: 1 port trunk + 4 port akses
#  Penulis: Rifqi Kalam Mahardika Fahmi
#
#  Port:
#    ether1-trunk    = trunk 802.1Q ke R-KANTOR (VLAN 10, 20, 30, 99)
#    ether2-staff    = akses VLAN 10 (PC-STAFF)
#    ether3-keuangan = akses VLAN 20 (PC-KEUANGAN)
#    ether4-tamu     = akses VLAN 30 (PC-TAMU / access point tamu)
#    ether5-admin    = akses VLAN 99 (laptop admin IT)
# =====================================================================

/system identity set name=SW-KANTOR
/system clock set time-zone-name=Asia/Jakarta

/interface ethernet set [find default-name=ether1] name=ether1-trunk comment="Trunk ke R-KANTOR"
/interface ethernet set [find default-name=ether2] name=ether2-staff comment="Akses VLAN 10 - Staff"
/interface ethernet set [find default-name=ether3] name=ether3-keuangan comment="Akses VLAN 20 - Keuangan"
/interface ethernet set [find default-name=ether4] name=ether4-tamu comment="Akses VLAN 30 - Tamu"
/interface ethernet set [find default-name=ether5] name=ether5-admin comment="Akses VLAN 99 - Laptop admin"
/ip dhcp-client remove [find]

# Bridge dibuat dengan VLAN filtering mati dulu, baru dinyalakan di akhir
# supaya akses manajemen tidak terputus saat konfigurasi.
/interface bridge add name=br-kantor vlan-filtering=no protocol-mode=rstp comment="Switch kantor"
/interface bridge port add bridge=br-kantor interface=ether1-trunk frame-types=admit-only-vlan-tagged comment="Trunk ke R-KANTOR"
/interface bridge port add bridge=br-kantor interface=ether2-staff pvid=10 frame-types=admit-only-untagged-and-priority-tagged comment="Akses VLAN 10"
/interface bridge port add bridge=br-kantor interface=ether3-keuangan pvid=20 frame-types=admit-only-untagged-and-priority-tagged comment="Akses VLAN 20"
/interface bridge port add bridge=br-kantor interface=ether4-tamu pvid=30 frame-types=admit-only-untagged-and-priority-tagged comment="Akses VLAN 30"
/interface bridge port add bridge=br-kantor interface=ether5-admin pvid=99 frame-types=admit-only-untagged-and-priority-tagged comment="Akses VLAN 99"

/interface bridge vlan add bridge=br-kantor vlan-ids=10 tagged=ether1-trunk untagged=ether2-staff comment="Staff"
/interface bridge vlan add bridge=br-kantor vlan-ids=20 tagged=ether1-trunk untagged=ether3-keuangan comment="Keuangan"
/interface bridge vlan add bridge=br-kantor vlan-ids=30 tagged=ether1-trunk untagged=ether4-tamu comment="Tamu"
/interface bridge vlan add bridge=br-kantor vlan-ids=99 tagged=ether1-trunk,br-kantor untagged=ether5-admin comment="Manajemen"

# IP manajemen switch ada di VLAN 99
/interface vlan add interface=br-kantor name=vlan99-mgmt vlan-id=99 comment="Manajemen switch"
/ip address add address=192.168.56.2/24 interface=vlan99-mgmt comment="IP manajemen SW-KANTOR"
/ip route add dst-address=0.0.0.0/0 gateway=192.168.56.1 comment="Gateway ke R-KANTOR"
/ip dns set servers=192.168.56.1

# Switch hanya bisa dikelola dari VLAN 99
/interface list add name=MGMT comment="VLAN manajemen"
/interface list member add list=MGMT interface=vlan99-mgmt
/ip neighbor discovery-settings set discover-interface-list=MGMT
/tool mac-server set allowed-interface-list=MGMT
/tool mac-server mac-winbox set allowed-interface-list=MGMT
/ip service set telnet disabled=yes
/ip service set ftp disabled=yes
/ip service set www disabled=yes
/ip service set www-ssl disabled=yes
/ip service set api disabled=yes
/ip service set api-ssl disabled=yes
/ip service set ssh address=192.168.56.0/24
/ip service set winbox address=192.168.56.0/24
/tool bandwidth-server set enabled=no
/system ntp client set enabled=yes
/system ntp client servers add address=192.168.56.1

# Terakhir: aktifkan VLAN filtering
/interface bridge set br-kantor vlan-filtering=yes

# Selesai. Langkah terakhir (lakukan sendiri): ganti password admin dengan perintah  /password

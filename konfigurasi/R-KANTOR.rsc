# =====================================================================
#  R-KANTOR - Router utama kantor (MikroTik CHR, RouterOS v7)
#  Lab Jaringan Kantor: Dual-ISP Failover, VLAN, Firewall, Limit Bandwidth
#  Penulis: Rifqi Kalam Mahardika Fahmi
#
#  Port:
#    ether1-isp1  = WAN ISP1 (utama),    DHCP, gateway 10.0.2.2
#    ether2-isp2  = WAN ISP2 (cadangan), DHCP, gateway 10.0.3.2
#    ether3-trunk = trunk 802.1Q ke SW-KANTOR (VLAN 10, 20, 30, 99)
#
#  Cara pakai: unggah file ini ke router lalu jalankan
#      /import file-name=R-KANTOR.rsc
#  atau terapkan lewat scripts/routeros_konsol.py (lihat README).
# =====================================================================

# ---------- Identitas dan waktu ----------
/system identity set name=R-KANTOR
/system clock set time-zone-name=Asia/Jakarta

# ---------- Nama port ----------
/interface ethernet set [find default-name=ether1] name=ether1-isp1 comment="WAN ISP1 (utama)"
/interface ethernet set [find default-name=ether2] name=ether2-isp2 comment="WAN ISP2 (cadangan)"
/interface ethernet set [find default-name=ether3] name=ether3-trunk comment="Trunk ke SW-KANTOR"

# ---------- VLAN (router-on-a-stick) ----------
/interface vlan add interface=ether3-trunk name=vlan10-staff vlan-id=10 comment="VLAN 10 - Staff"
/interface vlan add interface=ether3-trunk name=vlan20-keuangan vlan-id=20 comment="VLAN 20 - Keuangan"
/interface vlan add interface=ether3-trunk name=vlan30-tamu vlan-id=30 comment="VLAN 30 - Wi-Fi Tamu"
/interface vlan add interface=ether3-trunk name=vlan99-mgmt vlan-id=99 comment="VLAN 99 - Manajemen IT"

# ---------- Kelompok interface (dipakai firewall) ----------
/interface list add name=WAN comment="Port ke internet"
/interface list add name=LAN comment="Semua VLAN internal"
/interface list add name=MGMT comment="VLAN manajemen, khusus admin IT"
/interface list member add list=WAN interface=ether1-isp1
/interface list member add list=WAN interface=ether2-isp2
/interface list member add list=LAN interface=vlan10-staff
/interface list member add list=LAN interface=vlan20-keuangan
/interface list member add list=LAN interface=vlan30-tamu
/interface list member add list=LAN interface=vlan99-mgmt
/interface list member add list=MGMT interface=vlan99-mgmt

# ---------- WAN: IP dari ISP, rute default diatur manual di bawah ----------
/ip dhcp-client remove [find]
/ip dhcp-client add interface=ether1-isp1 add-default-route=no use-peer-dns=no use-peer-ntp=no comment="ISP1 (utama)"
/ip dhcp-client add interface=ether2-isp2 add-default-route=no use-peer-dns=no use-peer-ntp=no comment="ISP2 (cadangan)"

# ---------- Alamat gateway tiap VLAN ----------
/ip address add address=192.168.10.1/24 interface=vlan10-staff comment="Gateway Staff"
/ip address add address=192.168.20.1/24 interface=vlan20-keuangan comment="Gateway Keuangan"
/ip address add address=192.168.30.1/24 interface=vlan30-tamu comment="Gateway Tamu"
/ip address add address=192.168.56.1/24 interface=vlan99-mgmt comment="Gateway Manajemen"

# ---------- DHCP server per VLAN ----------
/ip pool add name=pool-staff ranges=192.168.10.100-192.168.10.200
/ip pool add name=pool-keuangan ranges=192.168.20.100-192.168.20.200
/ip pool add name=pool-tamu ranges=192.168.30.100-192.168.30.250
/ip dhcp-server add name=dhcp-staff interface=vlan10-staff address-pool=pool-staff lease-time=8h disabled=no
/ip dhcp-server add name=dhcp-keuangan interface=vlan20-keuangan address-pool=pool-keuangan lease-time=8h disabled=no
/ip dhcp-server add name=dhcp-tamu interface=vlan30-tamu address-pool=pool-tamu lease-time=1h disabled=no
/ip dhcp-server network add address=192.168.10.0/24 gateway=192.168.10.1 dns-server=192.168.10.1 comment="Staff"
/ip dhcp-server network add address=192.168.20.0/24 gateway=192.168.20.1 dns-server=192.168.20.1 comment="Keuangan"
/ip dhcp-server network add address=192.168.30.0/24 gateway=192.168.30.1 dns-server=192.168.30.1 comment="Tamu"

# IP tetap untuk PC uji (MAC diatur di VirtualBox)
/ip dhcp-server lease add server=dhcp-staff mac-address=08:00:27:00:10:10 address=192.168.10.10 comment="PC-STAFF"
/ip dhcp-server lease add server=dhcp-keuangan mac-address=08:00:27:00:20:10 address=192.168.20.10 comment="PC-KEUANGAN"
/ip dhcp-server lease add server=dhcp-tamu mac-address=08:00:27:00:30:10 address=192.168.30.10 comment="PC-TAMU"

# ---------- DNS (router jadi DNS cache untuk semua VLAN) ----------
/ip dns set servers=1.1.1.1,8.8.8.8 allow-remote-requests=yes

# ---------- Failover dua ISP (recursive routing) ----------
# Router mengecek internet lewat host "cek" yang hanya boleh dijangkau lewat ISP-nya
# sendiri. Jika host cek tidak membalas ping, rute ISP itu dimatikan otomatis.
/ip route add dst-address=8.8.4.4/32 gateway=10.0.2.2 scope=10 comment="Host cek ISP1"
/ip route add dst-address=208.67.222.222/32 gateway=10.0.3.2 scope=10 comment="Host cek ISP2"
/ip route add dst-address=8.8.4.4/32 blackhole distance=20 comment="Host cek ISP1 tidak boleh lewat ISP2"
/ip route add dst-address=208.67.222.222/32 blackhole distance=20 comment="Host cek ISP2 tidak boleh lewat ISP1"
/ip route add dst-address=0.0.0.0/0 gateway=8.8.4.4 target-scope=11 check-gateway=ping distance=1 comment="Internet via ISP1 (utama)"
/ip route add dst-address=0.0.0.0/0 gateway=208.67.222.222 target-scope=11 check-gateway=ping distance=2 comment="Internet via ISP2 (cadangan)"

# Catat di log setiap kali ISP1 putus atau pulih
/tool netwatch add host=8.8.4.4 interval=10s timeout=2s comment="Pantau ISP1" down-script=":log warning \"FAILOVER: ISP1 putus, internet dialihkan ke ISP2\"" up-script=":log warning \"FAILOVER: ISP1 pulih, internet kembali ke ISP1\""

# ---------- NAT ----------
/ip firewall nat add chain=srcnat out-interface-list=WAN action=masquerade comment="NAT: LAN ke internet"

# ---------- Firewall: akses ke router (input) ----------
/ip firewall filter add chain=input action=accept connection-state=established,related,untracked comment="INPUT: izinkan koneksi yang sudah terjalin"
/ip firewall filter add chain=input action=drop connection-state=invalid comment="INPUT: buang paket tidak valid"
/ip firewall filter add chain=input action=accept protocol=icmp comment="INPUT: izinkan ping"
/ip firewall filter add chain=input action=accept in-interface-list=MGMT comment="INPUT: admin dari VLAN 99 boleh mengelola router"
/ip firewall filter add chain=input action=accept in-interface-list=LAN protocol=udp dst-port=53,67 comment="INPUT: DNS dan DHCP untuk klien"
/ip firewall filter add chain=input action=accept in-interface-list=LAN protocol=tcp dst-port=53 comment="INPUT: DNS (TCP) untuk klien"
/ip firewall filter add chain=input action=drop comment="INPUT: tolak akses lain ke router (termasuk dari internet)"

# ---------- Firewall: lalu lintas antarjaringan (forward) ----------
/ip firewall filter add chain=forward action=fasttrack-connection connection-state=established,related src-address=!192.168.30.0/24 dst-address=!192.168.30.0/24 hw-offload=yes comment="FORWARD: fasttrack, kecuali tamu agar limit bandwidth tetap berlaku"
/ip firewall filter add chain=forward action=accept connection-state=established,related,untracked comment="FORWARD: izinkan koneksi yang sudah terjalin"
/ip firewall filter add chain=forward action=drop connection-state=invalid comment="FORWARD: buang paket tidak valid"
/ip firewall filter add chain=forward action=accept in-interface-list=MGMT comment="FORWARD: admin boleh menjangkau semua VLAN"
/ip firewall filter add chain=forward action=drop in-interface=vlan30-tamu out-interface-list=LAN log=yes log-prefix="BLOK-TAMU" comment="FORWARD: tamu dilarang masuk jaringan internal"
/ip firewall filter add chain=forward action=accept in-interface-list=LAN out-interface-list=WAN comment="FORWARD: semua VLAN boleh ke internet"
/ip firewall filter add chain=forward action=drop log=yes log-prefix="BLOK-FWD" comment="FORWARD: tolak sisanya (antar-VLAN dan dari internet)"

# ---------- Limit bandwidth Wi-Fi tamu (PCQ, adil per perangkat) ----------
/queue type add name=pcq-tamu-unduh kind=pcq pcq-classifier=dst-address pcq-rate=512k
/queue type add name=pcq-tamu-unggah kind=pcq pcq-classifier=src-address pcq-rate=256k
/queue simple add name=limit-tamu target=192.168.30.0/24 queue=pcq-tamu-unggah/pcq-tamu-unduh max-limit=2M/4M comment="Tamu: maks 512 kbps unduh per perangkat, total 4 Mbps"

# ---------- Pengamanan router ----------
/ip service set telnet disabled=yes
/ip service set ftp disabled=yes
/ip service set www disabled=yes
/ip service set www-ssl disabled=yes
/ip service set api disabled=yes
/ip service set api-ssl disabled=yes
/ip service set ssh address=192.168.56.0/24
/ip service set winbox address=192.168.56.0/24
/ip ssh set strong-crypto=yes
/ip neighbor discovery-settings set discover-interface-list=MGMT
/tool mac-server set allowed-interface-list=MGMT
/tool mac-server mac-winbox set allowed-interface-list=MGMT
/tool bandwidth-server set enabled=no

# ---------- Jam dari internet dan backup otomatis ----------
/system ntp client set enabled=yes
/system ntp client servers add address=id.pool.ntp.org
/system scheduler add name=backup-harian interval=1d start-time=02:00:00 on-event="/export file=backup-R-KANTOR" comment="Backup konfigurasi otomatis setiap hari jam 02.00"

# Selesai. Langkah terakhir (lakukan sendiri): ganti password admin dengan perintah  /password

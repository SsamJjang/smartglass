sudo nmcli connection up "ssamjjang"

172.29.106.81

192.168.0.30

sudo systemctl restart smartglass.service

sudo nmcli connection modify "NewSunHwee" connection.autoconnect-priority 10 connection.autoconnect yes
sudo nmcli connection modify "ssamjjang" connection.autoconnect-priority 1 connection.autoconnect yes
nmcli device wifi list
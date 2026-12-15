#!/system/bin/sh
# Boot script for Hi3798CV200 (Android 5.1.1):
# - Launches Aerial Launcher (bypasses disabled carrier loading screen)
# - Loads custom MT7601U USB WiFi driver (ra0), configures DHCP + Android netd routing/DNS + NTP
# - Auto-launches live TV app after network & clock sync
# - Runs a lightweight 25s WiFi auto-reconnect watchdog
#
# Adjust SUBNET, GATEWAY, NET_ID, and package names to match your LAN and apps:
# - HDC6910-90: NET_ID=100 works
# - DVC-8178:   eth1 (Cable Modem) occupies netd ID 100, so use NET_ID=105

SUBNET="192.168.5.0/24"
GATEWAY="192.168.5.1"
DNS1="223.5.5.5"
DNS2="114.114.114.114"
NTP_IP="203.107.6.88"
NET_ID="105"
LAUNCHER_ACT="app.orchard.tv/.MainActivity"
AUTO_APP_PKG="com.arrow36.litetvlive"
AUTO_APP_ACT="com.arrow36.litetvlive/.MainActivity"

setup_net() {
  dhcpcd -t 10 -L ra0 2>/dev/null
  ndc network create $NET_ID 2>/dev/null
  ndc network interface add $NET_ID ra0 2>/dev/null
  ndc network route add $NET_ID ra0 $SUBNET 2>/dev/null
  ndc network route add $NET_ID ra0 0.0.0.0/0 $GATEWAY 2>/dev/null
  ndc resolver setnetdns $NET_ID localdomain $DNS1 $DNS2 2>/dev/null
  ndc network default set $NET_ID 2>/dev/null
}

# 1) Launch desktop launcher as soon as ActivityManager is ready
(
  i=0
  while [ $i -lt 40 ]; do
    if dumpsys window windows 2>/dev/null | grep -q "app.orchard.tv"; then
      break
    fi
    am start -n $LAUNCHER_ACT >/dev/null 2>&1
    sleep 2
    i=$((i + 1))
  done
) &

# 2) Bring up MT7601U WiFi + DNS + NTP in parallel
insmod /system/lib/modules/mt7601Usta.ko 2>/dev/null
sleep 1
ifconfig ra0 up 2>/dev/null
j=0
while [ $j -lt 12 ]; do
  if iwconfig ra0 2>/dev/null | grep -q "Access Point: [0-9A-Fa-f]"; then
    break
  fi
  sleep 1
  j=$((j + 1))
done
setup_net
busybox ntpd -n -q -p $NTP_IP >/dev/null 2>&1 &

# 3) Wait briefly for NTP clock sync (max 4s) and launcher initial self-relaunch
t=0
while [ $t -lt 4 ]; do
  if [ "$(date +%Y)" -ge 2025 ] 2>/dev/null; then
    break
  fi
  sleep 1
  t=$((t + 1))
done
sleep 3

# 4) Auto-launch preferred TV app and confirm foreground focus
k=0
ok=0
while [ $k -lt 25 ]; do
  if dumpsys window windows 2>/dev/null | grep mCurrentFocus | grep -q "$AUTO_APP_PKG"; then
    ok=$((ok + 1))
    if [ $ok -ge 2 ]; then
      break
    fi
  else
    ok=0
    am start -n $AUTO_APP_ACT >/dev/null 2>&1
  fi
  sleep 2
  k=$((k + 1))
done

# 5) Lightweight WiFi auto-reconnect watchdog (every 25s)
fails=0
while true; do
  sleep 25
  if ping -c 1 -W 3 $GATEWAY >/dev/null 2>&1; then
    fails=0
  else
    fails=$((fails + 1))
    if [ $fails -ge 2 ]; then
      ifconfig ra0 down 2>/dev/null
      sleep 1
      ifconfig ra0 up 2>/dev/null
      w=0
      while [ $w -lt 10 ]; do
        if iwconfig ra0 2>/dev/null | grep -q "Access Point: [0-9A-Fa-f]"; then
          break
        fi
        sleep 1
        w=$((w + 1))
      done
      setup_net
      fails=0
    fi
  fi
done

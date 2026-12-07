#!/bin/busybox sh
set -eu
export PATH=/bin:/usr/bin
export LANG=C
/bin/busybox --install -s /bin
mount -t proc proc /proc
mount -t sysfs sys /sys
mount -t devtmpfs dev /dev
mount -t tmpfs -o mode=1777,nosuid,nodev tmp /tmp
mount -t cgroup2 none /sys/fs/cgroup
. /module-load.sh
mount -t ext4 -o ro,noload,noatime /dev/vda /data
mount -t 9p -o trans=virtio,version=9p2000.L,cache=none bench /exchange
mkdir -p /run/bench
cp -R /exchange/payload/. /run/bench/
ln -s /proc/self/mounts /etc/mtab
export PYTHONPATH=/usr/lib/python3/dist-packages
exec /usr/bin/python3.10 /run/bench/guest.py

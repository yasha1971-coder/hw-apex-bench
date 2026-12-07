#!/usr/bin/env bash
set -euo pipefail
work=$(realpath "${1:?usage: launch-guest.sh WORK}")
cd "$work"
if [[ -f qemu.pid ]] && kill -0 "$(cat qemu.pid)" 2>/dev/null; then
    printf 'Step 5 VM is already running\n' >&2
    exit 1
fi
# These files are owned by this VM's host/guest command exchange.
rm -f -- exchange/ready.json exchange/command.json
exec taskset -c 0 qemu-system-x86_64 \
    -accel kvm -cpu host -smp 1 -m 4096 \
    -display none -monitor none -net none -no-reboot \
    -serial "file:$work/guest-console.log" -pidfile "$work/qemu.pid" \
    -kernel "$work/vmlinuz" -initrd "$work/initramfs.cpio" \
    -append 'console=ttyS0 rdinit=/init nbd1step5=1' \
    -drive "file=$work/data.ext4,format=raw,if=virtio,readonly=on,cache=none" \
    -virtfs "local,path=$work/exchange,mount_tag=bench,security_model=none"

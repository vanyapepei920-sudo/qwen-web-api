#!/bin/bash
set -euo pipefail
for mode in bios uefi; do
  extra=()
  if [[ $mode == uefi ]]; then
    cp /usr/share/OVMF/OVMF_VARS_4M.fd vars.fd
    extra=(-drive if=pflash,format=raw,unit=0,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd -drive if=pflash,format=raw,unit=1,file=vars.fd)
  fi
  sudo setfacl -m u:"$USER":rw /dev/kvm || true
  qemu-system-x86_64 -machine accel=kvm:tcg -cpu max -smp 2 -m 4096 -nic none -display none -no-reboot -serial file:$mode.log "${extra[@]}" -cdrom Curto-OS-0.3-amd64.iso -boot d &
  pid=$!
  for _ in {1..200}; do
    sleep 3
    if grep -q CURTO_LIVE_OK "$mode.log"; then break; fi
    kill -0 "$pid" || break
  done
  kill "$pid" || true
  wait "$pid" || true
  tail -c 1000 "$mode.log"
  grep -q CURTO_LIVE_OK "$mode.log"
  echo "$mode passed"
done

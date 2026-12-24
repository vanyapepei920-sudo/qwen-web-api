#!/bin/bash
set -euo pipefail
root=$(realpath "$1")
cleanup() {
  set +e
  for d in run sys proc dev; do mountpoint -q "$root/$d" && umount -R "$root/$d"; done
  rm -f "$root/etc/resolv.conf" "$root/usr/sbin/policy-rc.d"
  [[ ! -e "$root/etc/resolv.conf.curto-build" && ! -L "$root/etc/resolv.conf.curto-build" ]] || mv "$root/etc/resolv.conf.curto-build" "$root/etc/resolv.conf"
  [[ ! -e "$root/usr/sbin/policy-rc.d.curto-build" && ! -L "$root/usr/sbin/policy-rc.d.curto-build" ]] || mv "$root/usr/sbin/policy-rc.d.curto-build" "$root/usr/sbin/policy-rc.d"
}
for p in etc/resolv.conf usr/sbin/policy-rc.d; do
  if [[ -e "$root/$p" || -L "$root/$p" ]]; then mv "$root/$p" "$root/$p.curto-build"; fi
done
trap cleanup EXIT
cp -L /etc/resolv.conf "$root/etc/resolv.conf"
printf '#!/bin/sh\nexit 101\n' > "$root/usr/sbin/policy-rc.d"
chmod 755 "$root/usr/sbin/policy-rc.d"
for d in dev proc sys; do
  mkdir -p "$root/$d"
  mount --rbind "/$d" "$root/$d"
  mount --make-rslave "$root/$d"
done
mkdir -p "$root/run"
mount -t tmpfs -o size=32m tmpfs "$root/run"
chroot "$root" env DEBIAN_FRONTEND=noninteractive apt-get -o Acquire::Retries=3 update
chroot "$root" env DEBIAN_FRONTEND=noninteractive apt-get -o Acquire::Retries=3 install -y --no-install-recommends plasma-discover plasma-discover-backend-flatpak plasma-discover-backend-packagekit flatpak gamemode mangohud zram-tools python3-pyqt5 mesa-vulkan-drivers
chroot "$root" apt-get clean
rm -rf "$root/var/lib/apt/lists/"*
printf 'ALGO=lz4\nPERCENT=25\nPRIORITY=100\n' > "$root/etc/default/zramswap"
chroot "$root" systemctl enable zramswap.service
chroot "$root" dpkg-query -W -f='\${Package}\t\${Version}\n' > changes/casper/filesystem.manifest

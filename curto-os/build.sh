#!/bin/bash
set -euxo pipefail
export LC_ALL=C
iso=Curto-OS-0.2-amd64.iso
mkdir -p changes/{boot/grub,casper}
sudo unsquashfs -no-progress -d rootfs media/casper/filesystem.squashfs
sudo mv rootfs/usr/bin/{calamares,calamares.curto-real}
for file in chooser setup liquid; do bash -n "curto-os/$file"; done
sudo install curto-os/chooser rootfs/usr/bin/calamares
sudo install curto-os/setup rootfs/usr/local/sbin/curto-setup
sudo install curto-os/liquid rootfs/usr/local/bin/curto-liquid
rsvg-convert curto-os/wallpaper.svg -o glass.png
sudo install -Dm644 glass.png rootfs/usr/share/backgrounds/curto.png
sudo sed -i '/^instances:$/a - id: curto\n  module: shellprocess\n  config: curto.conf
/^  - shellprocess@logs/i\  - shellprocess@curto' rootfs/etc/calamares/settings.conf
grep -q 'shellprocess@curto' rootfs/etc/calamares/settings.conf
sudo tee rootfs/etc/calamares/modules/curto.conf <<'EOF'
dontChroot: false
timeout: 3600
script:
  - "/usr/local/sbin/curto-setup liquid"
EOF
sudo tee rootfs/etc/systemd/system/curto-check.service <<'EOF'
[Unit]
Description=Curto live media smoke check
After=local-fs.target
ConditionPathExists=/cdrom/casper/filesystem.squashfs
[Service]
Type=oneshot
ExecStart=/bin/sh -c 'test -x /usr/bin/calamares.curto-real && test -x /usr/bin/kdialog && test -x /usr/local/sbin/curto-setup && grep -q shellprocess@curto /etc/calamares/settings.conf && echo CURTO_LIVE_OK > /dev/ttyS0'
[Install]
WantedBy=multi-user.target
EOF
sudo ln -s ../curto-check.service rootfs/etc/systemd/system/multi-user.target.wants/curto-check.service
sudo du -sx --block-size=1 rootfs | cut -f1 > changes/casper/filesystem.size
sudo mksquashfs rootfs changes/casper/filesystem.squashfs -noappend -no-progress -comp zstd -Xcompression-level 12 -b 1M
sed -e 's/timeout=30/timeout=6/' -e 's/Kubuntu/Curto OS 0.2/g' -e '/menuentry "OEM install/,/^}/d' media/boot/grub/grub.cfg > changes/boot/grub/grub.cfg
cat media/casper/SHA256SUMS
extra=()
if grep -q filesystem.squashfs media/casper/SHA256SUMS; then
  (cd changes/casper && sha256sum -b filesystem.squashfs) > changes/casper/SHA256SUMS
  extra=(-map changes/casper/SHA256SUMS /casper/SHA256SUMS -rm /casper/SHA256SUMS.gpg --)
fi
grep -vE '(casper/(filesystem\.(size|squashfs)|SHA256SUMS(\.gpg)?)|boot/grub/grub.cfg|boot/grub/i386-pc/eltorito.img|boot.catalog|md5sum.txt)$' media/md5sum.txt > changes/md5sum.txt
(cd changes && md5sum ./casper/filesystem.* ./boot/grub/grub.cfg >> md5sum.txt)
if [[ -f changes/casper/SHA256SUMS ]]; then
  (cd changes && md5sum ./casper/SHA256SUMS >> md5sum.txt)
else
  (cd media && md5sum ./casper/SHA256SUMS* >> ../changes/md5sum.txt)
fi
xorriso -indev upstream.iso -outdev "$iso" \
  -map changes/boot/grub/grub.cfg /boot/grub/grub.cfg \
  -map changes/casper/filesystem.squashfs /casper/filesystem.squashfs \
  -map changes/casper/filesystem.size /casper/filesystem.size \
  -map changes/md5sum.txt /md5sum.txt "${extra[@]}" -boot_image any replay -commit
xorriso -indev "$iso" -report_el_torito plain
mkdir check
sudo mount -o loop,ro "$iso" check
(cd check && md5sum --quiet -c md5sum.txt)
sha256sum "$iso" | tee SHA256SUMS

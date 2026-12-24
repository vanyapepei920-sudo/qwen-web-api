# Curto OS 0.2 · amd64

Тестовая производная Kubuntu 24.04.5 LTS с установщиком Calamares. Сначала проверьте в виртуальной машине. Сохраните резервную копию данных перед установкой на диск.

В GitHub Actions → Curto OS amd64 → Artifacts доступен ZIP с целым ISO в течение 7 дней после сборки. Для загрузки войдите в GitHub.

Для скачивания из Releases загрузите все части Curto-OS.iso.partNN в одну папку вместе с SHA256SUMS и PARTS.sha256. В папке не должно быть частей другой версии.

**Windows** — откройте cmd в папке файлов и выполните

```bat
copy /b Curto-OS.iso.part* Curto-OS-0.2-amd64.iso
certutil -hashfile Curto-OS-0.2-amd64.iso SHA256
```

**Linux**

```sh
sha256sum -c PARTS.sha256 && cat Curto-OS.iso.part* > Curto-OS-0.2-amd64.iso && sha256sum -c SHA256SUMS
```

**macOS**

```sh
cat Curto-OS.iso.part* > Curto-OS-0.2-amd64.iso
shasum -a 256 -c SHA256SUMS
```

Сверьте сумму ISO с SHA256SUMS. Записывайте на флешку только собранный ISO. Запись стирает содержимое флешки.

В меню выберите Try or Install Curto OS, затем установку Kubuntu. Часть надписей сохраняет название базового дистрибутива. Перед разметкой выберите профиль Plasma Liquid Glass или KDE. GNOME, Xfce, Cinnamon и MATE добавляются к Plasma через интернет. При необходимости переключите сеанс в SDDM перед входом. Эффекты Liquid применяются при первом входе после установки.

Тестируется загрузка Live в QEMU с BIOS и UEFI без Secure Boot. Полная установка на физический диск не проверена. Сборка сообщества на базе Kubuntu, без официальной поддержки Canonical. Исходные пакеты доступны через архив Ubuntu и Launchpad.

# NVIDIA sürücüsü `.run` ile — kurum reçetesi (B300 / H200, RHEL 9)

> Kaynak: saha 2026-12-23 (sdlg/splg B300 kurulumu, Alp) + NVIDIA README (kernel_open 560/595) + NVIDIA forumu (compat32).
> SKILL.md §2'den okunur. Uygulama: `sablon/nvidia-run-kurulum.yaml` + `ansible/uygula.sh` (kontrol → ilk sunucu → kalanlar).
> Tek sunucuda elle de aynı sıra. Sürüm her sunucuda aynı (kurumda dosya NVIDIA'dan indirilip `/models/nvidia/`'ya konur).

## Sıra (atlanmaz)

| # | Adım | Komut / ölçüt |
|---|---|---|
| 0 | **Dosyalar** kontrol makinesinden veri dizinine | `ansible copy`/`rsync` → `/models/nvidia/` (sürücü `.run` + `nvidia-fabricmanager-<sürüm>` rpm). Sunucudan sunucuya kopya yok |
| 1 | **Ön koşul (okuma)** | `command -v tar zstd bzip2; uname -r; rpm -q kernel-devel-$(uname -r) kernel-headers gcc make elfutils-libelf-devel` — eksik varsa paket playbook'u (`kernel-devel-{{ ansible_kernel }}`; sürümsüz `kernel-devel` en yenisini kurar → derleme düşer) |
| 2 | **Şu anki durum (okuma)** | `cat /proc/driver/nvidia/version; modinfo nvidia \| grep -i license; nvidia-smi -L` — kurulu ve `Dual MIT/GPL` + doğru sürüm + N GPU ise 3–4 atlanır |
| 3 | Yanlış kurulum varsa **kaldır** | `sh <run> --uninstall --silent` → **reboot** (eski modül bellekten çıksın) |
| 4 | **Kur** | `sh <run> --kernel-module-type=open --no-install-compat32-libs --silent` (`-M=open` kısa hali; 32-bit hesaplama sunucusunda gerekmez, `--silent`'te varsayılan kurulur) |
| 5 | **Fabric Manager** (NVSwitch'li HGX: H200/B300) | `dnf localinstall /models/nvidia/nvidia-fabricmanager-<sürüm>-1.x86_64.rpm -y` — sürüm sürücüyle **aynı** (FM guide). B300 ek: NVLSM, DOCA-OFED, `libibumad`, `infiniband-diags` |
| 6 | **Persistence kalıcı** | `nvidia-smi -pm 1` reboot'ta kaybolur. `.run` systemd birimi kurmaz (saha: `nvidia-persistenced.service` yoktu) → **NVIDIA paketi, sürücüyle aynı sürüm (saha 2026-12-25, çalıştı):** `dnf install -y /models/nvidia/libnvidia-cfg-<sürüm>-1.el9.x86_64.rpm /models/nvidia/nvidia-persistenced-<sürüm>-1.el9.x86_64.rpm` (birim paketten gelir; elle birim yazma, sunucudan sunucuya kopyalama). Paket yoksa yedek yol, NVIDIA'nın kendi örneği: `tar -xjf /usr/share/doc/NVIDIA_GLX-1.0/samples/nvidia-persistenced-init.tar.bz2 -C /tmp && /tmp/nvidia-persistenced-init/install.sh` (yol ve `install.sh --help` sunucuda doğrulanır; `bzip2` gerekir) |
| 7 | **Servisler** | `systemctl enable --now nvidia-persistenced nvidia-fabricmanager` (yalnız `enable` başlatmaz — saha: FM `enabled` ama `inactive (dead)`) |
| 8 | **Doğrula** | `nvidia-smi -L` = N · `modinfo nvidia \| grep license` = `Dual MIT/GPL` · `nvidia-smi --query-gpu=persistence_mode --format=csv,noheader` hepsi `Enabled` · `systemctl is-active nvidia-fabricmanager nvidia-persistenced` = active · `nvidia-smi -q -i 0 \| grep -i -A2 fabric` (State Completed / Status Success) |
| 9 | **Reboot → 8'i yeniden** | Kalıcılığın kanıtı: reboot sonrası aynı sonuç. Olmadıysa "kuruldu" denmez |

## B300 (NVLink 5 / 4. nesil NVSwitch) — Fabric Manager tek başına yetmez (araştırma 2026-12-23)

| Bileşen | Nereden | Kaynak |
|---|---|---|
| `nvidia-fabricmanager` (sürücüyle aynı sürüm) | `.run` ile gelen rpm ya da CUDA deposu (Satellite'taki `developer.download.nvidia.com/compute/cuda/repos/rhel9/x86_64/`) | FM guide; saha |
| `libnvidia-nscq`, `libnvsdm` (aynı sürüm) | CUDA deposu — Satellite'ta `…-580.82.07` görüldü (saha ekranı 2026-12-22) | Lenovo HPC kılavuzu |
| **`nvlsm`** (NVLink Subnet Manager; FM birlikte başlatır) — gerekirse `nvlink5` | CUDA deposu (AWS ve Lenovo kılavuzları buradan kurar) — Satellite'ta **`nvlsm` ara**; dizin listesinden doğrulanamadı | AWS re:Post RHEL; Lenovo |
| `libibumad`, `infiniband-diags` | RHEL BaseOS/AppStream (rdma-core) — ayrı depo gerekmez | FM guide (SKILL §2) |
| `ib_umad` çekirdek modülü | `modprobe ib_umad` + kalıcı: `/etc/modules-load.d/ib_umad.conf` | AWS re:Post |
| DOCA-OFED | Yalnız FM/NVLSM yukarıdakilerle açılmazsa (FM guide "OFED/MOFED (DOCA)" der; RHEL 9.4 rdma yığınıyla yeterliliği **ölçülmedi**) | FM guide |

Çelişki notu: NVIDIA DGX EL9 yükseltme kılavuzu DGX B200/B300'de `nvlsm`'i **kaldır** der (DGX'in kendi yığını); HGX + CUDA deposu
kılavuzları kurar. Karar sahada: FM açılıyor ve `nvidia-smi -q -i 0 | grep -i -A2 fabric` "Completed/Success" mi.
Satellite'ta depo → Content View'a ekle, yayınla → sunucuda `subscription-manager repos --list | grep -i nvidia` → `--enable=<etiket>`
(etiketi listeden oku). Şablonda: `-e '{"fabric_paketler":["libnvidia-nscq-580.82.07","libnvsdm-580.82.07","nvlsm"]}' -e ib_umad=true`.

## Belirti → sebep → çözüm (sahada yaşananlar)

| Belirti | Sebep | Çözüm |
|---|---|---|
| "Uncompressing …" sonrası **nokta basmadan** "Extraction failed" | `tar` (ya da `zstd`) yok — minimal kurulum; çıkış 127 | `command -v tar zstd` → paketle kur. `/tmp`, disk, RAM araştırması değil (saatler gitti) |
| `nvidia-smi`: "No devices were found"; `dmesg`: "requires use of the NVIDIA open kernel modules" | Kapalı (proprietary) modül kuruldu; Blackwell yalnız açık modül (NVIDIA 560 README) | 3 → 4 (`--kernel-module-type=open`). Lisans konusu değil — iki tür de aynı ücretsiz sürücü |
| Kurulum yerine yardım/sürüm metni basıp çıkıyor | Tanınmayan bayrak (`--driver`, `--open-kernel-modules` — model uydurdu) | Yalnız tablodaki bayraklar; emin değilsen `sh <run> --advanced-options \| grep <sözcük>` |
| `nvidia-smi` tablosunda Persistence-M **Off** | Persistence daemon/birim yok; `-pm 1` geçici | Adım 6–7 |
| FM `enabled` ama `inactive (dead)` | `enable` başlatmaz | `systemctl start` / `enable --now`; düşerse `journalctl -u nvidia-fabricmanager -n 50` (B300'de NVLSM/OFED eksikliği) |
| X / Vulkan / pkg-config uyarıları | Grafik bileşenleri; hesaplama sunucusunda kullanılmaz | Önemsiz, OK |
| Model "çalışan sunucudan modülü/kütüphaneyi kopyalayalım" diyor | Kısa yol yanılgısı | **Yasak** (eklenti reddeder): kaldır → doğru seçenekle kur |

## Notlar

- `.run` modülü **o anki çekirdeğe** kurar: çekirdek güncellemesinden sonra 1 → 4 yeniden (ya da Satellite deposundan `kmod-nvidia-open-dkms`
  yoluna geçilir — DKMS çekirdekle yeniden derler; SKILL §1).
- **`nvidia-persistenced` RPM'i `.run` sürücüsünün üstüne** (paket içeriği 2026-12-25'te okundu): yalnız `libnvidia-cfg` ister, sürücü paketi istemez. İki
  dosya `.run`'ınkiyle aynı yoldadır (`/usr/bin/nvidia-persistenced`, `/usr/lib64/libnvidia-cfg.so.<sürüm>`) → sürüm **aynı** olmalı: önce
  `cat /proc/driver/nvidia/version`. Sürücü yükseltilince iki RPM de aynı sürüme çıkarılır; `.run --uninstall` bu dosyaları da silebilir (ölçülmedi) →
  sonra RPM'ler `dnf reinstall`. Kaynak: CUDA deposu `rhel9/x86_64` (Satellite'taki aynası).
  Yalnız persistence eksikse de aynı şablon koşulur (`persistenced_paketler`): doğru kurulu sürücüye dokunmaz; tek komutla (ad-hoc) dağıtma.
- CUDA host'a kurulmaz: Kubernetes'te GPU Operator getirir (Alp, 2026-12-23).
- Kurulum ve reboot iş yükünü düşürür — canlı node'da drain + yetki (SKILL "Yapmayacakların").

# Incident Index

| Tarih | Kısa ad | Etki | Kök neden | Kalıcı önlem | Dosya |
|---|---|---|---|---|---|
| 2026-09-19 | Root'tan typecheck makineyi dondurdu | Sunucu 5x tamamen dondu, hard-reset gerekti | `bun turbo typecheck` sinirsiz paralel `tsgo` acti (2 vCPU, swapsiz) | `script/safe-concurrency.sh` (CPU+RAM farkinda concurrency), koke tasindi | `2026-09-19-typecheck-donma.md` |
| 2026-09-22 | Derlenmiş ikili `a.name` çökmesi | Sahada `oc` ilk prompt'ta çöküyordu, hiç istek gitmiyordu | `build.ts`'de `splitting: true` — tek-dosya derlemede dairesel import sırası bozuluyordu | `splitting: false` (sürüm 1.0.1, commit `cca807db28`) + reference guard (`9ad34675c6`); `script/smoke-ikili.sh` | `2026-09-22-derlenmis-ikili-a-name-cokmesi.md` |
| 2026-12-21 | Yeni sunucu kurulumunda kitaplık üzerine yazma, değer uydurma | GPU sunucu kurulumu 1 gün uzadı; kitaplıkta 2 ajan playbook'u, istemci chrony.conf bozuk, Satellite kaydı yarım | Kitaplık kapısı yok, yönlendirme şablona gidiyordu, uzun oturum, süreç kararı modelde | Kitaplık onaylı, Plan modu, `uygula.sh`, karne + 6 davranış senaryosu | `2026-12-21-b300-kitaplik-uzerine-yazma.md` |
| 2026-12-23 | B300 NVIDIA .run kurulamadı | 4 sunucuda sürücü yarım gün gecikti | `tar` yok + kapalı modül seçildi (Blackwell yalnız açık) | run-kurulum.md + sablon/nvidia-run-kurulum.yaml, kopya yasağı, 127 kuralı | `2026-12-23-b300-nvidia-run.md` |

> Yeni kaydı eklerken bu tabloya bir satır ekle.
| 2026-12-24 | B300 node'unda bütün pod'lar düştü | GPU test node'u ~10 saat kullanılamadı | containerd ayarında pause satırı yok → `registry.k8s.io`'ya çıkmaya çalıştı (kapalı ağ) | `gpu-hazir.py` ön kontrol, `rke2-gpu-kurulum` §7, `[ipucu]` pause-imaji | `2026-12-24-b300-pause-imaji.md` |

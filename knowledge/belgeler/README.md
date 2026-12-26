# Belgeler — ekiplere verilen PDF'ler

| Belge | Konu | Ne zaman güncellenir |
|---|---|---|
| `raid10-models` | GPU sunucularında RAID 10: yapı, kontrol, uyarı, disk arızası | Ölçüm sonucu gelince (bölüm 7 tablosu), disk düzeni değişince |
| `gpu-yukseltme` | OS, sürücü, CUDA: sıra, sürümler, görevler, DevOps mesajı | Yeni sürücü / RHEL / GPU Operator sürümünde; ilk gerçek yükseltmeden sonra |

`.md` kaynaktır, PDF ondan üretilir; PDF elle değiştirilmez. Başlıktaki sürüm numarasını ve tarihi artır, sonra:

```bash
cd /root/ai/opencode/knowledge/belgeler
python3 ../skills/approved/rapor/pdf-rapor.py gpu-yukseltme.md yeni.pdf && command mv -f yeni.pdf gpu-yukseltme.pdf   # araç var olan PDF'in üzerine yazmaz; eskisi git geçmişinde
```

Bu depo herkese açıktır: sunucu adı, IP, kişi ve kurum adı yazılmaz; bunları içeren belgeler (ör. IdM kurulum rehberi) burada durmaz.
Sürüm bilgisi kaynaksız eklenmez. `gpu-yukseltme` ile `rhel-gpu-surucu/yukseltme-sirasi.md` aynı bilgiyi taşır; birlikte güncellenir.

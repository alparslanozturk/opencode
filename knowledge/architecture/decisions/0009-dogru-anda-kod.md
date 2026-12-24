# ADR-0009: Kural metni değil, doğru anda kod — yönlendirme, ipucu, duruş kontrolü, tek onay katmanı

- **Tarih:** 2026-12-23
- **Durum:** kabul edildi (Alp, 2026-12-23: "Kilit sadeleştirme … hepsini onaylıyorum. Ne yaparsan yap"); sahada ölçülmedi
- **Genişletir:** ADR-0008 (ilke 2 "kural koda"), ADR-0004 (kilitler), ADR-0007 (playbook akışı)

## Bağlam

- Alp: "sadece bana komutu gösteriyor, çalıştırmıyor", "yaptım deyip yapmaması", "abuk subuk kilit mekanizmaları".
- B300 kurulumunda (2026-12-23) gereken bilgi beceride yazılacak kadar basitti (`tar` yok, çıkış 127); model beceriyi yüklemedi, /tmp ve disk araştırdı.
- Kilit karnesi (saha, 30 gün): 3912 çağrı, 643 onay ekranı, 625'i onaylandı (~%97). Bu kadar onaylanan ekran koruma değil gürültüdür.
- Karneye girmeyen ikinci soru: kilit "değişiklik yok" dese de motorun `bash: ask` varsayılanı tekrar soruyordu (`--check`, iş dizini).
- Literatür (yalnız özetler okundu): becerideki kuralın etkisi, beceri istek üzerine yüklenince %38-51'e iner; kazanç en çok kesin komut/yol yazan
  kuraldan gelir (arXiv 2610.04832).
- Model kartı (Qwen3.6-35B-A3B): ajan kullanımında `preserve_thinking: true` önerilir; varsayılanda yalnız son turun düşüncesi kalır. Bizde yoktu.

## Karar

| Sorun | Çözüm | Yer |
|---|---|---|
| Beceri yüklenmiyor | İş haritası kodla uygulanır, beceri mesaja iliştirilir (motorun `prompt.skills` alanı); oturumda beceri başına bir kez | `lib/yonlendir.ts` |
| Hata sonrası yanlış yöne araştırma | Bilinen hata metni → sonucun altında tek satır `[ipucu]`; görevde bir kez | `lib/ipucu.ts` |
| Komutu gösterip bırakma · doğrulamadan "bitti" | `experimental.idle` kancası: durmadan önce aynı turda geri çevirir; kullanıcı mesajı başına en çok bir kez | `lib/durus.ts` |
| Plan'da "yap" deyince takılma | Onay cümlesi → `switchAgent` ile Build (ilk mesajda değil) | `guvenlik-v2.ts` |
| Çift soru | Kilit "değişiklik yok" + tanınan dar komut kümesi → sorulmaz | `kilit.ts` `yerelIsKomutu` |
| Aynı işte tekrar tekrar onay | Onay görev + sunucu başına; ağır işlem, yeni sunucu, yeni mesaj yine sorulur | `guvenlik-v2.ts` `AGIR` |
| Playbook kalitesi | Playbook yazılınca `playbook-denetim.py` bulgusu sonuca eklenir | `yonEkle` |
| Düşünce geçmişi kayboluyor | `chat_template_kwargs.preserve_thinking` | `engine/opencode.json` |

Kilidin kesin redleri (K5, K6, kopya ile kurulum, parola/anahtar) değişmedi. Playbook, betik ve kurucu içeriği komut satırında görünmediği için
görev onayına girmez, her seferinde sorulur.

## Bedel ve risk

- İliştirilen beceri ilk mesaja 5-25 bin karakter ekler; yanlış eşleşme boşuna yer tutar.
- `preserve_thinking` bağlamı daha hızlı doldurur; uç parametreyi tanımazsa istek hata verebilir → geri alma: `engine/opencode.json`'dan o satır.
- `experimental.idle` upstream'de deneysel; adı değişirse duruş kontrolü sessizce düşer → `yon`/`guvenlik-v2` testleri ve davranış karnesi yakalar.
- Uçtan uca denemeler sahte uçla yapıldı; gerçek modelin davranışı **ölçülmedi**.

## Kabul ölçütü

`./kur.sh karne` (69 senaryo) önceki sayının altına düşmemeli; iki hafta sonra `kilit-ozet.py --gun 14` onay oranı %16'dan belirgin düşük olmalı.

İlk ölçüm (saha 2026-12-24, kit `ffc5bccc27`): 43/69 (%62). Bu değişiklikten önceki sürümün 69 senaryoluk sayısı yok; taban budur.

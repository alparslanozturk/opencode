# KURUMSAL BİLGİ — kalıcı kurum gerçekleri (sahada tutulur, bu depoya kurum verisi girmez)

> Yer: `~/ai/work/opencode/kurumsal-bilgi.ini` (adı tarihsel; içerik bu şablondaki bölümler). Ajan yalnız kullanıcı "kaydet" deyince, verilen bilgiyi ekler (`engine/AGENTS.md`; `/kaydet` komutu 2026-11-23'te kaldırıldı).
> **Girer:** her işte yeniden lazım olan, kanıtlı, uzun ömürlü bilgi. **Girmez:** tek seferlik iş adımları ve sonuçları
> ve anlık değerler (sunucu sunucu kernel, disk yüzdesi) → en alttaki "10. İş geçmişi"; tahmin `[doğrula]` ile; ajanın yorumu hiç.
> **Yüklenen dosya kısa kalır (Alp, 2026-12-10):** her işte lazım olan kural/ağ/erişim bilgisi burada; ayrıntı (servis düzeni, erişim
> noktaları, tek seferlik işler, iş geçmişi, GPU notu) `~/ai/work/opencode/kurumsal/<konu>.md` dosyalarında — yüklenmez, grep ile okunur.
> Küme/node listesi hiçbir zaman buraya yazılmaz: `ansible/inventories/*.ini` (kume-bul.py üretir). Ajanın yazması onaylıdır (kilit).
> Parola/token yazılabilir (Alp, 2026-11-03: yerel ortam, gizlilik gereği yok).
> Her satırın sonunda kaynak: `[Alp YYYY-MM-DD]` · `[komut: <kısa komut> YYYY-MM-DD]` · doğrulanmamışsa `[doğrula]`.
> Aynı bilgi tek yerde. Çelişki varsa iki satır `ÇELİŞKİ:` altında kalır, Alp karar verene kadar.

## 1. Ağ, DNS, NTP
- İç ağ (alan adı: … ) DNS sunucuları — ortama göre:
- NTP:

## 2. DMZ (alan adları: … )
- DNS sunucuları:
- Çözümleme yolu (iç DNS DMZ adlarını çözmez):

## 3. Sunucu adlandırma (3 harf: lokasyon · ortam · yer)
- Kaynak tablo: opencode deposu `engine/AGENTS.md` "Sunucu adı → ortam" — burada yalnız kuruma özel ek/istisna.

## 4. Ağ blokları ↔ ortam ↔ envanter grubu
| Ansible grubu | IP bloğu | Ortam | Önek | Kaynak |
|---|---|---|---|---|

## 5. Erişim ve izin akışı (sunucuya ulaşılamıyorsa)
- Sıra:
- İzin/FW talebi: kime (rol/ekip adresi), biçim:

## 6. Kurum süreçleri
- CN: ne zaman gerekir / gerekmez:
- Kurulum (2. onay) playbook seti ve iç ağ/DMZ farkı:
- İş envanteri dosya adı biçimi:

## 7. Servis davranışı (OS işinde bilinmesi gereken — uygulama analizi değil)
| Sunucu grubu | Motor / compose yolu | Restart politikası (reboot sonrası) | Elle adım | Kaynak |
|---|---|---|---|---|

## 8. Erişim noktaları
- Azure DevOps / git: adres, proje, yerel klon yolu, kimlik bilgisi

## 9. Bilinen sorunlar → kanıtlı çözüm
- Belirti · neden (kanıt) · çözüm (yapılan ve ölçülen) · kaynak

## 10. İş geçmişi (tek seferlik işler — kısa, tarihli)
-

## ÇELİŞKİ / DOĞRULA
-

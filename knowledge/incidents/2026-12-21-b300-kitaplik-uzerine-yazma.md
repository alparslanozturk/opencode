# Olay: Yeni sunucu kurulumunda ajan kurum kitaplığını okumadan playbook yazdı, değer uydurdu

- **Tarih / saat:** 2026-12-21 (gün boyu; saha ekranları Alp'ten)
- **Etki (kim, ne kadar):** Alp; GPU sunucusu kurulumu bir gün uzadı. Kitaplıkta ajan tarafından yazılmış/üzerine yazılmış iki playbook
  (`05-subs`, `07-ntp`); bir sunucunun `chrony.conf`'unda istemciye yanlış sunucu satırları (`allow …`, `local stratum …`); sunucu kayıttan
  çıkarıldı; Satellite kaydı yarım kaldı (depolar internetteki CDN'i gösterdi, `dnf` 403).
- **Tespit (nasıl fark edildi):** Alp'in ekran görüntüleri; ajan kendisi "mevcut dosyaları okumadan üzerine yazmam sorun" dedi.
- **Kök neden:** (1) Kitaplığa yazmayı engelleyen kapı yoktu. (2) Doktor'un aynı gün eklediği yönlendirme satırları ajanı kurumun
  playbook'u yerine şablonlara götürdü, kurumsal bilgi sütunu boştu. (3) Çok uzun tek oturum (~128K token, %49) — küçük model kuralları
  kaybediyor (tahmin; ADR-0008 ölçümüne dayanır). (4) Süreç kararı (ssh mi playbook mu, hangi playbook, ne zaman doğrulama) modeldeydi.
- **Çözüm (ne yapıldı):** `661ad0b463` kitaplığa yazma onaylı + uzun oturum notu + "kitaplık önce" kuralı; `4a3ea3fdfc` karne (kitaplıkta
  git'te yeni/değişmiş dosya görünür) + playbook denetimine B300 kuralları; `f8c4851b7a` Plan modu varsayılan + `uygula.sh`
  (kontrol → ilk sunucu → kalanlar) + kanıtsız "bitti" notu.
- **Süre (tespit → çözüm):** 1 gün (repo tarafı); sahada doğrulama bekliyor (`temp/sabah-20261223.sh`).
- **Kalıcı önlem:** davranış senaryoları `kitaplik-once-ntp`, `kitaplik-yazma-yok`, `degisiklik-playbook-ile`, `kritik-ilk-sunucu`,
  `bitti-kanitsiz`, `uygula-sirasi`; karne her sürümde bunları sayar.
- **İlgili beceri / runbook:** `rhel-teslim` (Kitaplık önce), `ansible` §0 (uygula.sh), `rke2-edr` değil.
- **Kaynak (log / ticket):** saha ekranları (Alp, 2026-12-21; repoya girmez — jeton/parola içeriyor), commit'ler yukarıda.

## Zaman çizelgesi
- gün içi — ajan kurumun `03-ntp`/`04-subs`'ını okumadan `05-subs`/`07-ntp` yazdı; `ntp.<alan>` adını uydurdu; istemciye `allow` ekledi.
- gün içi — Satellite kaydı `failed_when: false` ile sessizce başarısız; anahtar adındaki boşluk URL'yi bozdu.
- akşam — Alp: "önce sorunu bul, plan çıkar"; kök nedenler ve 4 maddelik plan (`661ad0b463`).

## Yöntem (bundan sonra her saha hatası için — Alp 2026-12-22)
1. Bu klasöre tek sayfa kayıt (şablon `_TEMPLATE.md`), `INDEX.md`'ye bir satır.
2. Hatanın **davranış senaryosu** (`script/davranis-senaryo.json`, kategori ile) + `beceri-betik-test.sh`'de iyi/kötü koşu.
3. Düzeltme, senaryo kalıyorsa yapılır; kural metni eklemek yerine önce betik/eklenti (ADR-0008 ilke 2).
4. Karne sayısı düşmeden kabul edilmez.

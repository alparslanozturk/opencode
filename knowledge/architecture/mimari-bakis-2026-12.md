# Mimari bakış — 2026-12 (ilk rapor)

> Ayda bir (Alp, 2026-12-08: "küçük geliştirmeler güzel ama arada yukarıdan bakıp genel gidişatta yanlış var mı kontrol etmek lazım").
> Her sayı ölçüm komutuyla; tahmin "tahmin:" diye ayrı. Sonraki rapor: ~2026-01-08.

## 1. Ölçümler (2026-12-08, main `fba266eaa7`)

| Ne | Değer | Ölçüm |
|---|---|---|
| Motor | opencode 2.4.5 (upstream son 2.4.5) | `script/upstream-kontrol.sh` |
| Fork sapması (`packages/`) | 3 yama: A35 izin sınırı, TUI RGBA, TUI glifleri | `git diff --no-renames refs/upstream/v<sürüm> HEAD -- packages`; ADR-0006 "Güncel" tablosu |
| Eklenti kodu (test hariç) | 3.478 satır; `kilit.ts` 2.269 | `wc -l engine/plugins/lib/*.ts engine/plugins/guvenlik-v2.ts` |
| `kur.sh` | 2.510 satır | `wc -l kur.sh` |
| Beceri | 48; gövdesi > 20 bin karakter olan 8 (en büyük `rke2-edr` 30,5 bin, `ansible` 29,6 bin) | `wc -c knowledge/skills/approved/*/SKILL.md` |
| AGENTS.md | 24.993 / 25.000 karakter | `script/beceri-yazim-denetim.py` BÜTÇE |
| Testler | eklenti 443 · betik 592 · beceri komut kilidi 85 · core 8247 (+6 bilinen) · davranış 33 senaryo | ilgili test komutları |

## 2. Bulgular

1. **Kilit metinden kabuk ayrıştırıyor ve her istisna yeni kaçış yolu açıyor.** `.opencode/skills` istisnası tek başına üç atlatma
   getirdi (yönlendirme, kısayol, bash yazımı — 2026-12-07 incelemesi, `12fb56c8ff`'te kapandı). Ders: **istisna metinle değil gerçek
   yolla** (realpath) yazılır; yeni istisna eklenmeden önce "bash ile, kısayolla, yönlendirmeyle nasıl aşılır" testi yazılır.
   Upstream'in izin katmanı (`permission/policy.ts`: deny her zaman kazanır) dosya araçları için sağlam, ama sunucu kapsamını
   bilmez — kilit gerekli kalır.
2. **AGENTS.md bütçenin sınırında.** Son üç turda her yeni kural için başka satır kırpıldı. Öneri: işe özel kuralları becerilere taşı,
   AGENTS'ta yalnız ilke + iş haritası kalsın; hedef ≈ 20 bin. (Karar Alp'in.)
3. **Plan, metin kuralından kilide bağlandı (2026-12-08, `3fcc1bcec1`).** "Bugünkü hedef:" satırı onaylanınca kapsamı daraltır.
   Bundan sonraki adım: davranış testinde `plan-bugunku-hedef` senaryosunun sahadaki sonucu.
4. **Büyük beceriler.** 8 becerinin gövdesi 20 bin karakterin üstünde; küçük bağlamlı modelde (16K pencere) bir beceri yüklemek
   bağlamın büyük kısmını alıyor (tahmin: ölçülmedi — sahada bağlam yüzdesi ekranda görünüyor, bir sonraki turda ölç). Aday:
   `rke2-edr` ve `ansible`'ı konu başına iki beceriye bölmek.
5. **`kur.sh` tek dosya, 2.510 satır.** Derleme, kurulum, kontrol, davranış testi aynı dosyada. Şimdilik çalışıyor; bölmek risk
   (sahada tek komut alışkanlığı). Öneri: yalnız yeni alt komutlar ayrı betikte, `kur.sh` çağırır.
6. **Upstream'de kullanılmayan, işe yarayan özellik:** `policies` → `provider.use` yalnız kurum (2026-12-08, `5568e97a5f`'te açıldı;
   ikiliyle doğrulandı). Plan ajanı (Tab) bizde zaten `bash: deny` ile yapılandırılmış (`engine/opencode.json`), sahada
   kullanılmıyor — planlama için denenebilir. Oturumlar arası hafıza upstream'de yok (kodda bulunamadı) → `hafiza.ts` gerekli.
   Upstream "sandbox" bulut çalışma alanıdır, yerel kum havuzu değil.
7. **Bayat kayıt.** ADR-0006 tablosu (9 satır, 3 gerçek yama) ve ALP-README sapma cümlesi düzeltildi. `operations-notes/
   saha-gozlem-2026-10.md` 191 bin karakter — yalnız geçmiş kaydı; yeni gözlemler beceriye/olay kaydına gidiyor (doğru).
8. **Upstream pre-push kancası fork'ta çalışmıyordu** (`lint:changed` upstream `dev` ile ortak geçmiş arıyor) — taban `origin/main`
   yapıldı (`fba266eaa7`). Ders: her vendor güncellemesinden sonra `git push`'u da doğrulama listesine koy.

## 3. Önerilen sıradaki işler (Alp seçer)

- AGENTS diyeti (≈ 20 bin) — kurallar becerilere.
- `rke2-edr` / `ansible` bölme.
- Sahada: `./kur.sh davranis` ile 33 senaryonun sonucu (özellikle `plan-bugunku-hedef`, `node-ekle-surum`, `master-erisilmez`).

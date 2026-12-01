---
name: beceri-yaz
description: Sahada yeni beceri (yetenek) yazmak ya da sahadaki yerel beceriyi güncellemek — kullanıcının notları/komut geçmişi/man sayfasından; yer ~/ai/work/opencode/.opencode/skills/AD/SKILL.md, biçim, "Önce sor", kaynak etiketi, parola/kişi adı yazmama. "beceri yaz", "yetenek yaz", "skill oluştur", "bunu beceriye çevir", "notlardan beceri" isteklerinde.
---

# Beceri yaz — sahada, yerel

Beceri = bir klasör ve içinde `SKILL.md`. Modele yalnız `name` + `description` satırı her istekte gider; gövde `skill` aracıyla
istenince yüklenir. Bu yüzden `description` en önemli satırdır: kullanıcının kuracağı cümlenin sözcüklerini taşımalı.

## Nereye (tek yer)

| Beceri | Yer | Kim |
|---|---|---|
| **Kurum/saha becerisi** (sunucu adı, kurum düzeni, notlardan çıkan yöntem) | `~/ai/work/opencode/.opencode/skills/<ad>/SKILL.md` | sen yazarsın, **kullanıcı her yazmayı onaylar** |
| Genel beceri (kit) | `/root/ai/opencode/knowledge/skills/approved/` | yalnız Doktor (repo) — buraya **yazma** (`al.sh` ezer) |
| Kurulu kopyalar | `~/.config/opencode/skills/` | **yazma** — ajanın kendi alanı, kilit K6 kapatır |

- opencode bu dizini, **`~/ai/work/opencode` altında açıldığında** kendiliğinden yükler (çalışma dizininden yukarı `.opencode/skills`
  aranır — `packages/core/src/config/discovery.ts`). Yeni beceri **yeni oturumda** (`/new` ya da opencode'u yeniden aç) görünür.
- Doğrula: `./kur.sh kontrol` → "beceri" satırında `yerel <n> (<adlar>)`.
- `<ad>`: küçük harf, tire (`kurum-solaris`); genel becerinin adını **kullanma** (ör. `solaris-ldom` varsa `kurum-solaris`).

## Önce sor (tek mesaj, numaralı — cevabı oturumda varsa sorma)

1. **Konu ve sınır:** hangi iş (ör. "LDOM'a LUN ekleme"), neyi kapsamaz.
2. **Kaynak:** notlar nerede (git reposu/dizin/dosya adı), hangi sunucuların komut geçmişi okunabilir.
3. **Var olan beceri:** bu konuda genel beceri var mı (`skill` listesi) — varsa yerel beceri yalnız **kurum farkını** yazar, aynısını
   kopyalamaz.
4. **Tetik cümleleri:** kullanıcı bu işi nasıl ister ("asm disk ekle", "lun ver") — `description`'a girer.

## Yordam

1. **Oku (yalnız okuma):** notlar (`git clone`/`git pull` kullanıcının verdiği repo, iş dizinine), sunucuda komut geçmişi
   (`ssh <sunucu> 'tail -n 500 ~/.bash_history'` — yoksa `ls -a ~` ile geçmiş dosyasını bul), aracın `man`/`--help` çıktısı.
2. **Ayıkla:** tekrar eden iş akışlarını sırasıyla çıkar (hangi komut hangi sırada, hangi değişkenle). Tek seferlik/hatalı denemeleri
   (aynı komutun yazım hataları) atla. Notla geçmiş çelişirse ikisini de göster, kullanıcıya sor.
3. **Doğrula:** her komutun seçeneklerini o sunucunun `man` sayfasıyla karşılaştır; uymayanı "şüpheli" işaretle, sor.
4. **Yaz:** aşağıdaki iskeletle; önce taslağı **mesajda göster**, kullanıcı "yaz" deyince dosyaya yaz.
5. **Dene:** yeni oturumda tetik cümlesiyle iste; becerinin yüklendiğini ve ilk adımın okuma olduğunu gör.

## İskelet

```markdown
---
name: <ad>
description: <ne işe yarar, hangi sunucu türünde> — <ana adımlar>. "<tetik 1>", "<tetik 2>", … isteklerinde. (≤ 400 karakter)
---

# <Başlık>

Kaynak etiketleri: (not:<dosya>) kullanıcının notu · (geçmiş:<sunucu>) komut geçmişi · (man) sunucudaki man · (kullanıcı) mesaj.

## Önce sor (tek mesaj, numaralı)
1. …

## 1. Oku
<salt-okunur komutlar — kaynak etiketiyle>

## 2. Yap
<değişiklik adımları — sırayla; her biri kaynak etiketli; yıkıcı adım "onay" diye işaretli>

## 3. Doğrula
<sonucu ölçen komut>
```

## Yazma — yasaklar

- **Parola, anahtar, token, kişi adı, telefon yazma** — notlarda/geçmişte görsen de (`root/<parola>` satırı, `passwd` sonrası, `-c "Ad
  Soyad …"`). Yerine `<parola: kasada>` / `<kullanıcı>`.
- Uydurma yok: kaynağı olmayan komut/seçenek/değer yazılmaz; eksikse `[SAHA]` yaz ve sor.
- Genel kuralları (AGENTS, güvenlik kilidi, onay akışı) beceride gevşetme — beceri kilidi açmaz.
- Kurum gerçeği (önek açılımı, ağ bloğu) yalnız kullanıcı "kurumsal bilgiye kaydet" derse `kurumsal-bilgi.ini`'ye; beceriye iş yöntemi
  girer.

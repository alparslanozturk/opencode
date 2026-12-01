# Tek seferlik talimat — Solaris LDOM kurum becerisi (2026-12-01)

Kullanıcı bu dosyayı "uygula" dedi. Amaç: kullanıcının Solaris notlarından ve LDOM host'larının komut geçmişinden **yerel** bir beceri
(`kurum-solaris`) yazmak. Genel yöntem `solaris-ldom` becerisinde; bu beceri yalnız **kurum farkını** taşır.

**Kurallar:** bu iş boyunca sunucularda **yalnız okuma** (ldm ls/list, echo | format, mpathadm, man, geçmiş dosyası). Hiçbir `ldm add/rm`,
`format <disk>`, `fmthard` çalıştırma. Her dosya yazımı kullanıcının onayıyla.

1. `beceri-yaz` ve `solaris-ldom` becerilerini yükle.
2. Tek mesajda sor (cevabı varsa sorma):
   1. Notlar reposunun adresi ya da sahadaki dizini (Solaris notları `solaris/` klasöründe).
   2. Komut geçmişi okunacak LDOM host'ları (ad/IP).
3. Notları oku: repo dizinde yoksa kullanıcının verdiği adresle `git clone` → `~/ai/work/opencode/notlar/` (varsa `git -C … pull`).
   `solaris/` altındaki dosyaları oku.
4. Her host için (tek ssh, okuma):
   `ssh root@<host> 'uname -a; ldm -V 2>&1 | head -3; ls -a ~ | grep -i hist; tail -n 1500 ~/.bash_history 2>/dev/null'`
   ve `ssh root@<host> 'man ldm | col -b | grep -n -A3 -E "add-vdsdev|add-spconfig|add-config"; man fmthard | col -b | head -60'`.
   Sonra §1 okuma komutuyla tablo: `solaris-ldom` §1 (`ldom-ozet.py`).
5. Notlar + geçmişten **kurum düzenini** çıkar (her satıra kaynak: `(not:<dosya>)` / `(geçmiş:<host>)` / `(man:<host>)`):
   - vds adı(ları), hacim adı kalıbı (`<ldom-taban>_asmNN` vb.), etiket önekleri (`i_asm` …), RAC çiftleri (hangi iki LDOM),
     host başına kullanılan id aralıkları, misafirde sahip/denetleyici (`c1dNN`), kayıt adı biçimi (`add-config <tarih>`).
   - **Şüpheli** listesi (belgeyle/man ile karşılaştır): RAC'ta aynı LUN'u ikinci export'ta `-f` gerekiyor mu (`ldm -V` sürümü + man);
     `add-config` ile `add-spconfig` aynı mı; `fmthard -n` var mı. Notla geçmiş çelişirse ikisini de yaz.
6. Taslağı `beceri-yaz` iskeletiyle **mesajda göster**. Parola, kişi adı, kasadan gelen değer YAZMA (notlarda görsen de).
   Kullanıcı "yaz" deyince: `~/ai/work/opencode/.opencode/skills/kurum-solaris/SKILL.md`.
7. Bitince tek cümle: ne yazıldı, kaç host/not okundu, şüpheli kaç madde. Kullanıcıya: `/new` ile yeni oturum aç,
   `./kur.sh kontrol` "beceri" satırında `yerel 1 (kurum-solaris)` görünmeli.

<!-- kur.sh: calisma-alani sablonu (knowledge/templates/calisma-alani-AGENTS.md) — kur.sh bu satırı görürse günceller; kendin yazdıysan bu satırı sil -->
# Çalışma alanı — ne nerede

Bu dizin opencode'un iş köküdür (`ock` buradan açar). Kurallar `~/.config/opencode/AGENTS.md`'de; bu dosya yalnız harita. Komutları
bu dizinden çalıştır; çıktı, log ve geçici dosya `isler/` altına — kökte ya da `/tmp`'de dağınık dosya bırakma.

| Yer | Ne | Kim yazar |
|---|---|---|
| `kurumsal-bilgi.ini` | her oturumda yüklenen kurum gerçekleri | yalnız kullanıcı "kurumsal bilgi" deyince, onayla |
| `kurumsal/*.md` | ayrıntı (yüklenmez; `grep -n -i <sözcük> kurumsal/*.md`) | aynı |
| `ansible/inventories/` | ana envanter | betik (`kume-bul --kaydet`, envanter işi); elle yazma onaylı |
| `ansible/roles/` · `ansible/playbooks/` | baseline rolleri · denenmiş playbook kitaplığı | kitaplığa ekleme onayla (`ansible` becerisi) |
| `git/` | kurumun git depoları | yalnız oku |
| `isler/dn/<numara>/` | değişiklik numaralı işler (hosts.ini, playbook, README, memory.md, logs/) | `is-kaydi.py`, `is-envanter.py` |
| `isler/is/<gün>-<etiket>/` | numarasız işler (kontrol, kriz, kurulum, bulgu) | aynı |
| `isler/cikti/` | betik ve `ansible -t` çıktıları (`-t isler/cikti/filo/<etiket>`) | betikler |

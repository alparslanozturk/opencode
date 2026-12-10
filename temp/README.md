# temp/ — tek seferlik sahaya talimatlar

Doktor'un sahadaki modele tek seferlik yaptırmak istediği işler. Kullanım (sahada, `git pull` sonrası, opencode içinde):

    /root/ai/opencode/temp/<dosya>.md dosyasındaki talimatı uygula

İş bitince dosyayı sahada silme (git kirlenir) — Doktor bir sonraki committe repodan kaldırır. `kur.sh` bu dizini kurmaz.

Betik olan işler (`*.py`) modele verilmez — Alp doğrudan çalıştırır; betik işi bitince kendini siler, Doktor sonraki committe repodan kaldırır:

    python3 /root/ai/opencode/temp/kurumsal-bilgi-duzenle.py --kuru  # yalnız rapor + önizleme
    python3 /root/ai/opencode/temp/kurumsal-bilgi-duzenle.py         # yedek alır, düzenler, kendini siler

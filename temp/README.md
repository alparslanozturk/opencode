# temp/ — tek seferlik sahaya talimatlar

Doktor'un sahadaki modele tek seferlik yaptırmak istediği işler. Kullanım (sahada, `git pull` sonrası, opencode içinde):

    /root/ai/opencode/temp/<dosya>.md dosyasındaki talimatı uygula

İş bitince dosyayı sahada silme (git kirlenir) — Doktor bir sonraki committe repodan kaldırır. `kur.sh` bu dizini kurmaz.

Betik olan işler (`*.py`) modele verilmez — Alp doğrudan çalıştırır; betik işi bitince kendini siler, Doktor sonraki committe repodan kaldırır:

    python3 /root/ai/opencode/temp/<betik>.py --kuru   # varsa: yalnız rapor
    python3 /root/ai/opencode/temp/<betik>.py          # yedek alır, işi yapar, kendini siler

Şu an bekleyen: `isler-tasi.py` (2026-12-11) — işleri `isler/` altına toplar · `sabah-20261223.sh` (2026-12-22) — Alp çalıştırır:
`bash temp/sabah-20261223.sh` (7 adım, her adımda durur, ekran görüntüsü; adım 1 = ./kur.sh, gerisi okur).

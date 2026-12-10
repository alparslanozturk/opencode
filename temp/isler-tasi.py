#!/usr/bin/env python3
# isler-tasi.py — TEK SEFERLİK (Doktor, 2026-12-11; Alp onayı 2026-12-10: "işler daha uygun"). Çalışma alanındaki işleri isler/ altına toplar.
#
#   python3 /root/ai/opencode/temp/isler-tasi.py --kuru   → yalnız plan (ne nereye); hiçbir şeye dokunmaz
#   python3 /root/ai/opencode/temp/isler-tasi.py          → taşır, kökte eski adlarla bağlantı bırakır, listeyi yazar, kendini siler
#   [kök] verilmezse: $OPS_CALISMA_KOK ya da ~/ai/work/opencode
#
# Taşır (SİLMEZ, üstüne yazmaz — hedefte aynı ad varsa "<ad>-ansible" / "<ad>-2" olur):
#   dn/<numara>/            → isler/dn/<numara>/
#   dn/<numara olmayan>/    → isler/is/<gün>-<ad>/        (değişiklik numarası olmayan iş dn/ altına girmişti)
#   is/                     → isler/is/
#   cikti/                  → isler/cikti/
#   ansible/cikti/          → isler/cikti/ ile birleşir   (betik ansible/ içinden çalıştırılınca açılmıştı)
#   ansible/<sayı>/         → isler/cikti/eski-ansible-<sayı>/   (içleri sunucu adlı ansible sonuç dosyaları: `ansible -t` çıktısı)
#   knowledge/              → isler/eski-knowledge/        (eski olay kayıtları)
#   kurumsal-bilgi.ini.*    → kurumsal/yedek/
#   kökteki diğer dosyalar  → isler/is/<gün>-<dosya adı>/  (AGENTS.md, CLAUDE.md, kurumsal-bilgi.ini, gizli dosyalar hariç)
# Sonra: kökte dn → isler/dn, is → isler/is, cikti → isler/cikti bağlantıları (eski yollar çalışmaya devam eder; ~1 ay sonra
# kaldırılır), isler/ izni 700, yapılan her taşıma isler/tasima-<gün>.txt'ye. Dokunmaz: ansible/ (cikti ve sayılı dizinler dışında),
# git/, kurumsal/, kurumsal-bilgi.ini, AGENTS.md.
# Çalışan ansible varsa DURUR (log yazan bir koşunun dizini taşınmasın).
import datetime
import os
import re
import shutil
import subprocess
import sys

GUN = datetime.date.today().strftime("%Y%m%d")


def gun_of(yol):
    return datetime.date.fromtimestamp(os.stat(yol).st_mtime).strftime("%Y%m%d")


def plan_kur(kok):
    p = []  # (kaynak, hedef, not)
    isler = os.path.join(kok, "isler")

    def ekle(kaynak, hedef, notu=""):
        p.append((kaynak, hedef, notu))

    def var(h):
        # taşımalar yapıldıktan SONRA h dolu olacak mı: bugün var, ya da bir taşımanın hedefi / hedefinin içinde kalıyor
        if os.path.lexists(h):
            return True
        for k, t, _ in p:
            if h == t or (h.startswith(t + os.sep) and os.path.lexists(k + h[len(t):])):
                return True
        return False

    def bos(h):
        if not var(h):
            return h
        for i in range(2, 100):
            x = "%s-%d" % (h, i)
            if not var(x):
                return x
        raise SystemExit("HATA: boş ad bulunamadı: %s" % h)

    def birlestir(kaynak_dizin, hedef_dizin, ek):
        # kaynak_dizin'in her öğesi hedef_dizin'e; hedefte varsa bir alt düzeyde birleştir, orada da varsa "-<ek>" adı
        for ad in sorted(os.listdir(kaynak_dizin)):
            k = os.path.join(kaynak_dizin, ad)
            h = os.path.join(hedef_dizin, ad)
            if not var(h):
                ekle(k, h)
            elif os.path.isdir(k) and not os.path.islink(k):
                for alt in sorted(os.listdir(k)):
                    hk = os.path.join(h, alt)
                    if var(hk):
                        ekle(os.path.join(k, alt), bos(hk + "-" + ek), "hedefte aynı ad vardı")
                    else:
                        ekle(os.path.join(k, alt), hk)
            else:
                ekle(k, bos(h + "-" + ek), "hedefte aynı ad vardı")

    dn = os.path.join(kok, "dn")
    if os.path.isdir(dn) and not os.path.islink(dn):
        for ad in sorted(os.listdir(dn)):
            k = os.path.join(dn, ad)
            if re.fullmatch(r"\d{3,}", ad):
                ekle(k, bos(os.path.join(isler, "dn", ad)))
            else:
                ekle(k, bos(os.path.join(isler, "is", "%s-%s" % (gun_of(k), ad))), "numara değil → isler/is")
    for ad in ("is", "cikti"):
        d = os.path.join(kok, ad)
        if os.path.isdir(d) and not os.path.islink(d):
            birlestir(d, os.path.join(isler, ad), "eski")
    ac = os.path.join(kok, "ansible", "cikti")
    if os.path.isdir(ac) and not os.path.islink(ac):
        birlestir(ac, os.path.join(isler, "cikti"), "ansible")
    an = os.path.join(kok, "ansible")
    if os.path.isdir(an):
        for ad in sorted(os.listdir(an)):
            k = os.path.join(an, ad)
            if re.fullmatch(r"\d+", ad) and os.path.isdir(k) and not os.path.islink(k):
                ekle(k, bos(os.path.join(isler, "cikti", "eski-ansible-" + ad)), "sunucu adlı ansible sonuç dosyaları")
    kn = os.path.join(kok, "knowledge")
    if os.path.isdir(kn) and not os.path.islink(kn):
        ekle(kn, bos(os.path.join(isler, "eski-knowledge")), "eski olay kayıtları")
    for ad in sorted(os.listdir(kok)):
        k = os.path.join(kok, ad)
        if ad.startswith(".") or not os.path.isfile(k) or os.path.islink(k):
            continue
        if ad in ("AGENTS.md", "CLAUDE.md", "kurumsal-bilgi.ini", "README.md"):
            continue
        if ad.startswith("kurumsal-bilgi.ini."):
            ekle(k, bos(os.path.join(kok, "kurumsal", "yedek", ad)))
            continue
        kok_ad = re.sub(r"[^A-Za-z0-9_.-]+", "-", os.path.splitext(ad)[0])[:50].strip("-") or "dosya"
        ekle(k, os.path.join(bos(os.path.join(isler, "is", "%s-%s" % (gun_of(k), kok_ad))), ad), "kökte dağınık dosya")
    return p


def main():
    kuru = "--kuru" in sys.argv
    arg = [a for a in sys.argv[1:] if not a.startswith("--")]
    kok = os.path.abspath(os.path.expanduser(arg[0] if arg else os.environ.get("OPS_CALISMA_KOK") or "~/ai/work/opencode"))
    if not os.path.isdir(kok):
        print("HATA: %s yok" % kok)
        return 2
    calisan = subprocess.run(["pgrep", "-af", r"ansible(-playbook)?\s"], capture_output=True, text=True).stdout.strip()
    calisan = "\n".join(x for x in calisan.splitlines() if "isler-tasi" not in x)
    if calisan:
        print("DUR: çalışan ansible var — bitince (ya da durdurunca) tekrar çalıştır:\n" + calisan)
        return 1
    p = plan_kur(kok)
    if not p:
        print("taşınacak bir şey yok (zaten yapılmış olabilir) — %s" % kok)
    for k, h, notu in p:
        print("  %s → %s%s" % (os.path.relpath(k, kok), os.path.relpath(h, kok), "   (%s)" % notu if notu else ""))
    baglantilar = [ad for ad in ("dn", "is", "cikti") if not os.path.lexists(os.path.join(kok, ad)) or
                   any(os.path.relpath(k, kok) == ad or os.path.relpath(k, kok).startswith(ad + os.sep) for k, _, _ in p)]
    print("\n  %d taşıma · kökte bağlantı: %s · isler/ izni 700" % (len(p), ", ".join("%s → isler/%s" % (a, a) for a in baglantilar) or "yok"))
    if kuru:
        print("\n--kuru: hiçbir şeye dokunulmadı.")
        return 0
    isler = os.path.join(kok, "isler")
    os.makedirs(isler, exist_ok=True)
    kayit = []
    for k, h, notu in p:
        os.makedirs(os.path.dirname(h), exist_ok=True)
        shutil.move(k, h)
        kayit.append("%s\t%s" % (k, h))
    for ad in ("dn", "is", "cikti"):  # boşalan eski dizinler → bağlantı
        d = os.path.join(kok, ad)
        if os.path.isdir(d) and not os.path.islink(d) and not os.listdir(d):
            os.rmdir(d)
        os.makedirs(os.path.join(isler, ad), exist_ok=True)
        if not os.path.lexists(d):
            os.symlink(os.path.join("isler", ad), d)
            kayit.append("bağlantı\t%s -> isler/%s" % (d, ad))
    ac = os.path.join(kok, "ansible", "cikti")
    for d, _, _ in sorted(os.walk(ac), key=lambda x: -len(x[0])) if os.path.isdir(ac) else []:  # boşalan dizinler (alttan üste)
        if not os.listdir(d):
            os.rmdir(d)
    os.chmod(isler, 0o700)
    liste = os.path.join(isler, "tasima-%s.txt" % GUN)
    with open(liste, "a", encoding="utf-8") as f:
        f.write("# isler-tasi.py %s — kaynak<TAB>hedef (geri almak: her satırda mv hedef kaynak)\n" % datetime.datetime.now().isoformat(timespec="seconds"))
        f.write("\n".join(kayit) + "\n")
    print("\n  yapıldı · liste: %s" % liste)
    os.remove(os.path.abspath(__file__))
    print("  betik silindi: %s" % os.path.abspath(__file__))
    print("  sonra: cd /root/ai/opencode && ./kur.sh   (çalışma alanı haritası AGENTS.md kurulur), opencode'da /new")
    return 0


if __name__ == "__main__":
    sys.exit(main())

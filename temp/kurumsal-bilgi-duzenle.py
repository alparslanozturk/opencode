#!/usr/bin/env python3
# kurumsal-bilgi-duzenle.py — TEK SEFERLİK (Doktor, 2026-12-10; Alp onayı 2026-12-10). Model değil, bu betik düzenler.
#
#   python3 /root/ai/opencode/temp/kurumsal-bilgi-duzenle.py          → yedek alır, düzenler, rapor basar, kendini siler
#   python3 /root/ai/opencode/temp/kurumsal-bilgi-duzenle.py --kuru   → yalnız rapor + yeni dosyanın önizlemesi; hiçbir şeye dokunmaz
#   [dosya] verilmezse: /root/ai/work/opencode/kurumsal-bilgi.ini
#
# Neden: kurumsal-bilgi.ini her oturumda modele yüklenir (909 satır). İçinde tekrarlar, tek seferlik işler, anlık değerler ve
# 2026-12-10'da modelin kendi yazdığı node listeleri + "kurallar" vardı. Küçük model uzun/çelişkili metinde yanlış satırı tutuyor.
#
# Yaptıkları — HİÇBİR SATIR KAYBOLMAZ: yüklenen dosyadan çıkan her satır ya bir ayrıntı dosyasına taşınır ya da
# kurumsal/cikarilan-20261210.txt'ye (tekrarlar ve modelin yazdığı kurallar) yazılır. Tam yedek: kurumsal-bilgi.ini.20261210-SSDD.
#   Taşınan bölümler (her oturumda YÜKLENMEZ; ~/ai/work/opencode/kurumsal/<dosya>.md, gerekince grep ile okunur):
#     islemler.md        LVM genişletme, Rancher worker kurulumu (tek seferlik iş kayıtları)
#     erisim-noktalari.md Azure DevOps / git
#     servisler.md       Redis Sentinel ve uygulama servisleri
#     bilinen-sorunlar.md AD kullanıcısı /bin/sh sorunu
#     gpu.md             GPU node bakımı (asıl kaynak: rhel-gpu-surucu becerisi)
#     platform-nodlari.md 2026-12-10'da modelin yazdığı küme/node listeleri (asıl kaynak: ansible/inventories/*.ini)
#     is-gecmisi.md      iş geçmişi + tarihli notlar + anlık sayımlar
#   Çıkarılan (cikarilan-20261210.txt): tekrar eden ad kuralı, tekrar eden AD/SSSD bölümü, tekrar eden Windows erişim bloğu,
#     tekrar eden DNS/NTP satırları, modelin yazdığı "Uydurma Yapmama Kuralları" (AGENTS.md'deki kurallarla çelişiyordu).
#   Kaynaksız iki satıra [doğrula] eklenir (Tip sütunu, "rollout deploy" satırı); bölüm numaraları sırayla yeniden verilir;
#   sona "Ayrıntı dosyaları" bölümü eklenir. Bulunamayan her adım "BULUNAMADI" diye raporlanır — tahminle iş yapılmaz.
import datetime
import os
import re
import shutil
import sys

VARSAYILAN = "/root/ai/work/opencode/kurumsal-bilgi.ini"
GUN = "2026-12-10"
ISARET = "Ayrinti dosyalari (her oturumda yuklenmez)"
DEGISEN = set()  # sonuna [doğrula] eklenen eski satırlar (kayıp sayılmaz)
TR = str.maketrans("ıİşŞğĞüÜöÖçÇ", "iisSgGuUoOcC")


def n(s):
    return s.translate(TR).lower()


CIZGI = re.compile(r"^\s*={10,}\s*$")
BASLIK = re.compile(r"^(\s*)(\d+(?:\.\d+)?)\.\s+(\S.*)$")


def baslik_mi(sat, i):
    """'N. Başlık' / 'N.M. Başlık' satırı, hemen önünde ya da arkasında ==== çizgisi varsa bölüm başlığıdır."""
    if not BASLIK.match(sat[i]):
        return False
    for j in (i - 1, i + 1):
        if 0 <= j < len(sat) and CIZGI.match(sat[j]):
            return True
    return False


def bolumle(sat):
    """[(başlık_indeksi | None, [satırlar])] — ilk öğe başlıktan önceki üst kısım. ==== çizgileri bölüme dahil değildir."""
    bas = [i for i in range(len(sat)) if baslik_mi(sat, i)]
    out = [(None, sat[: bas[0]] if bas else sat[:])]
    for k, i in enumerate(bas):
        son = bas[k + 1] if k + 1 < len(bas) else len(sat)
        out.append((i, sat[i:son]))
    return out


def temizle(blok):
    """Bölüm gövdesinden ==== çizgilerini ve baştaki/sondaki boşlukları at."""
    b = [s for s in blok if not CIZGI.match(s)]
    while b and not b[0].strip():
        b.pop(0)
    while b and not b[-1].strip():
        b.pop()
    return b


# Bölüm sınıfı: başlığın sadeleştirilmiş hâlinde aranır. İlk eşleşen kazanır.
SINIF = [
    (r"lvm|partition genisletme", "tasi", "islemler"),
    (r"worker kurulum", "tasi", "islemler"),
    (r"azure devops|git credential", "tasi", "erisim-noktalari"),
    (r"redis|sentinel", "tasi", "servisler"),
    (r"ad kullanicilari.*(/bin/sh|bashrc)", "tasi", "bilinen-sorunlar"),
    (r"ad/sssd.*shell", "cikar", "AD/SSSD shell bölümü — 'AD kullanıcıları /bin/sh' bölümünün tekrarı"),
    (r"gpu node bakimi|nvidia driver", "tasi", "gpu"),
    (r"uydurma yapmama", "cikar", "modelin yazdığı kurallar — kaynaksız, AGENTS.md ile çelişiyor (Alp 2026-12-10)"),
    (r"is gecmisi", "tasi", "is-gecmisi"),
]

DOSYA_BASLIK = {
    "islemler": "Tek seferlik işlemler (kurulum, genişletme) — kayıt",
    "erisim-noktalari": "Erişim noktaları (Azure DevOps / git)",
    "servisler": "Uygulama servisleri (compose yolu, restart politikası, küme düzeni)",
    "bilinen-sorunlar": "Bilinen sorunlar — ayrıntı",
    "gpu": "GPU node bakımı — eski not (asıl kaynak: rhel-gpu-surucu becerisi)",
    "platform-nodlari": "Küme/node listeleri — 2026-12-10 model yazımı (asıl kaynak: ansible/inventories/*.ini, kume-bul.py)",
    "is-gecmisi": "İş geçmişi ve tarihli notlar",
}

DOSYA_NOT = {
    "gpu": "> [doğrula] 'nvidia-smi -pm 1 reboot'ta kaybolmaz' iddiası rhel-gpu-surucu becerisiyle çelişir (orada nvidia-persistenced servisi "
           "esas). Prosedür için beceriyi kullan.",
    "platform-nodlari": "> Bu listeyi 2026-12-10'da model kurumsal bilgiye yazmıştı (Alp ini dosyasına yazılmasını istemişti). Güncel ve "
                        "kaynaklı liste: `python3 $B/kume-bul/kume-bul.py platform \"<ad>\"` ve ansible/inventories/rancher-*.ini. Ad/IP "
                        "buradan alınmaz.",
}


def bul(blok, desen, bas=0):
    r = re.compile(desen)
    for i in range(bas, len(blok)):
        if r.search(n(blok[i])):
            return i
    return -1


def girinti(s):
    return len(s) - len(s.lstrip())


def duzenle(sat):
    rapor = []
    tasinan = {k: [] for k in DOSYA_BASLIK}
    cikarilan = []
    bolumler = bolumle(sat)
    if len(bolumler) < 4:
        return None, ["BULUNAMADI: bölüm başlıkları (==== çizgili 'N. Başlık') tanınmadı — hiçbir şey değiştirilmedi"], {}, []

    kalan = []  # (başlık_metni | None, gövde satırları)
    for bi, blok in bolumler:
        if bi is None:
            kalan.append((None, blok))
            continue
        m = BASLIK.match(blok[0])
        baslik = m.group(3).strip()
        numara = m.group(2)
        sinif = next(((t, h) for d, t, h in SINIF if re.search(d, n(baslik))), None)
        govde = temizle(blok[1:])
        if sinif and sinif[0] == "tasi":
            tasinan[sinif[1]].append((baslik, govde))
            rapor.append("taşındı → kurumsal/%s.md : %s (%d satır)" % (sinif[1], baslik, len(govde)))
        elif sinif:
            cikarilan.append((baslik + " — " + sinif[1], govde))
            rapor.append("çıkarıldı (cikarilan-20261210.txt) : %s (%d satır)" % (baslik, len(govde)))
        else:
            kalan.append((("ALT " if "." in numara else "") + baslik, govde))

    # Kalan bölümler içindeki alt bloklar
    def alt_blok_tasi(desen_bas, desen_son, hedef, aciklama, cikar=False, son_dahil=False):
        for k, (b, g) in enumerate(kalan):
            if b is None:
                continue
            a = bul(g, desen_bas)
            if a < 0:
                continue
            s = bul(g, desen_son, a + 1) if desen_son else -1
            if desen_son and s < 0:
                continue
            if not desen_son:  # girinti/boşlukla biten blok
                s = a + 1
                while s < len(g) and g[s].strip() and not BASLIK.match(g[s]):
                    s += 1
            if son_dahil:
                s += 1
            parca = g[a:s]
            while parca and not parca[-1].strip():
                parca.pop()
            if cikar:
                cikarilan.append((aciklama, parca))
            else:
                tasinan[hedef].append((aciklama, parca))
            kalan[k] = (b, g[:a] + g[s:])
            rapor.append("%s : %s (%d satır, '%s' bölümünden)" % ("çıkarıldı" if cikar else "taşındı → kurumsal/%s.md" % hedef,
                                                                 aciklama, len(parca), b))
            return True
        rapor.append("BULUNAMADI (dokunulmadı): %s" % aciklama)
        return False

    # 1 Ad kuralı tekrarı: "Isimlendirme Sistemi (3 harfli)" … "Kural (Alp 2026-11-23)" öncesi
    alt_blok_tasi(r"isimlendirme sistemi", r"^\s*kural \(alp", None, "3 harf ad kuralının eski tekrarı", cikar=True)
    # 2 Erişim bölümünün başındaki DNS/NTP tekrarı (ilk "Erisim Yontemleri:" alt başlığına kadar) — yalnız Erişim bölümünde
    for k, (b, g) in enumerate(kalan):
        if b and re.search(r"erisim yontemleri", n(b)):
            s = bul(g, r"^\s*erisim yontemleri:")
            if s > 0 and all(not x.strip() or x.lstrip().startswith("-") for x in g[:s]):
                parca = [x for x in g[:s] if x.strip()]
                cikarilan.append(("Erişim bölümü başındaki DNS/NTP/AD satırları — 1. ve 2. bölümün tekrarı", parca))
                kalan[k] = (b, g[s:])
                rapor.append("çıkarıldı : Erişim bölümü başındaki DNS/NTP tekrarı (%d satır)" % len(parca))
            else:
                rapor.append("BULUNAMADI (dokunulmadı): Erişim bölümü başındaki DNS/NTP tekrarı")
            break
    # 3 Windows erişim bloğu tekrarı ("Windows Sunucu Erisim" … "Erisim Akisi" öncesi)
    alt_blok_tasi(r"^\s*windows sunucu erisim", r"^\s*erisim akisi", None, "Windows erişim bloğu — erişim yöntemleri + erişim akışının tekrarı",
                  cikar=True)
    # 4 "NOT: GG-AA-YYYY" tarihli not → iş geçmişi
    alt_blok_tasi(r"^\s*not: \d\d-\d\d-\d{4}", None, "is-gecmisi", "tarihli not")
    # 5 Anlık envanter sayımı ("Envanter: N sunucu, M grup" + UNREACHABLE listesi) → iş geçmişi
    for k, (b, g) in enumerate(kalan):
        a = bul(g, r"envanter: \d+ sunucu")
        if a < 0 or b is None:
            continue
        s = a + 1
        if s < len(g) and re.search(r"unreachable", n(g[s])):
            gi = girinti(g[s])
            s += 1
            while s < len(g) and g[s].strip() and girinti(g[s]) > gi:
                s += 1
        parca = g[a:s]
        tasinan["is-gecmisi"].append(("anlık envanter sayımı ('%s' bölümünden)" % b, parca))
        kalan[k] = (b, g[:a] + g[s:])
        rapor.append("taşındı → kurumsal/is-gecmisi.md : anlık envanter sayımı (%d satır)" % len(parca))
        break
    else:
        rapor.append("BULUNAMADI (dokunulmadı): anlık envanter sayımı")
    # 6 Platform bölümündeki node listeleri ("=== … node … küme …" ilk satırından "Envanter dosyalari" satırına kadar)
    for k, (b, g) in enumerate(kalan):
        if not b or not re.search(r"rke2 platform|platformlar", n(b)):
            continue
        a = bul(g, r"^\s*===.*\bnode\b.*\bkume\b")
        s = bul(g, r"^\s*envanter dosyalari", a + 1) if a >= 0 else -1
        if a >= 0 and s > a:
            parca = g[a:s]
            while parca and not parca[-1].strip():
                parca.pop()
            tasinan["platform-nodlari"].append((b, parca))
            isaretci = ["Kume/node listeleri: ansible/inventories/rancher-*.ini ve hosts-rke2.ini (kume-bul.py uretir; ad/IP yalniz oradan). "
                        "Eski el yazimi liste: kurumsal/platform-nodlari.md [Alp %s]" % GUN, ""]
            kalan[k] = (b, g[:a] + isaretci + g[s:])
            rapor.append("taşındı → kurumsal/platform-nodlari.md : küme/node listeleri (%d satır)" % len(parca))
            # Envanter dosyaları listesinin ikinci tekrarı (Envanter Çıkarma Prosedürü içindeki "Envanter dosyaları:" alt listesi)
            g2 = kalan[k][1]
            ilk = bul(g2, r"^\s*envanter dosyalari")
            ikinci = bul(g2, r"^\s*envanter dosyalari", ilk + 1) if ilk >= 0 else -1
            if ikinci > 0:
                t = ikinci + 1
                while t < len(g2) and g2[t].strip().startswith("-"):
                    t += 1
                cikarilan.append(("'Envanter dosyaları' listesinin tekrarı", g2[ikinci:t]))
                kalan[k] = (b, g2[:ikinci] + g2[t:])
                rapor.append("çıkarıldı : 'Envanter dosyaları' listesinin tekrarı (%d satır)" % (t - ikinci))
            break
    else:
        rapor.append("BULUNAMADI (dokunulmadı): platform bölümündeki node listeleri")
    # 7 Kaynaksız iki satıra [doğrula]
    dogrula = [
        (r"^\s*envanter kaynagi:", "Tip sütunu", "insert", "Not: yukaridaki tablonun Tip sutununun kaynagi yok [dogrula] - tur icin kume-bul.py "
                                                         "platform ciktisindaki 'tur' esastir (Rancher status.driver/provider). [Alp %s]" % GUN),
        (r"rollout deploy", "'rollout deploy' satırı", "ek", " [dogrula - kaynak yok, komut anlamsiz]"),
    ]
    for desen, ad, tur, metin in dogrula:
        for k, (b, g) in enumerate(kalan):
            if b is None:
                continue
            i = bul(g, desen)
            if i >= 0:
                if tur == "insert":
                    g = g[:i] + [metin, ""] + g[i:]
                elif "[dogrula" not in n(g[i]):
                    DEGISEN.add(g[i])
                    g = g[:i] + [g[i].rstrip() + metin] + g[i + 1:]
                kalan[k] = (b, g)
                rapor.append("[doğrula] eklendi : %s" % ad)
                break
        else:
            rapor.append("BULUNAMADI (dokunulmadı): %s" % ad)

    # Yeni dosyayı kur: üst kısım + yeniden numaralı bölümler + ayrıntı dosyaları bölümü
    cizgi = "=" * 80
    yeni = list(kalan[0][1])
    while yeni and not yeni[-1].strip():
        yeni.pop()
    yeni += ["Duzenleme %s: tekrarlar cikarildi, ayrintilar ~/ai/work/opencode/kurumsal/ altina tasindi (betik: kurumsal-bilgi-duzenle.py; "
             "yedek: kurumsal-bilgi.ini.<tarih>) [Alp %s]" % (GUN, GUN), ""]
    no = 0
    alt = 0
    for b, g in kalan[1:]:
        # alt bölüm (ör. "14.1. …") bir önceki ana bölümün altına girer
        govde_basligi = b[4:] if BASLIK_ALT(b) else b
        if BASLIK_ALT(b) and no:
            alt += 1
            etiket = "%d.%d. %s" % (no, alt, govde_basligi)
        else:
            no += 1
            alt = 0
            etiket = "%d. %s" % (no, govde_basligi)
        yeni += ["", cizgi, etiket, cizgi, ""] + g
    no += 1
    yeni += ["", cizgi, "%d. %s" % (no, ISARET), cizgi, "",
             "Bu dosya her oturumda yuklenir; asagidakiler YUKLENMEZ. Gerekince ara:",
             "  grep -n -i <sozcuk> ~/ai/work/opencode/kurumsal/*.md",
             "Dosyaya kendiliginden yazma; kullanici acikca 'kurumsal bilgi' demeden ekleme yapilmaz (yazma onayli). [Alp %s]" % GUN]
    for ad, bas in DOSYA_BASLIK.items():
        if tasinan[ad]:
            yeni.append("  - kurumsal/%s.md : %s" % (ad, bas))
    yeni.append("")
    sik = []
    for x in yeni:  # art arda boş satırları teke indir
        if not x.strip() and sik and not sik[-1].strip():
            continue
        sik.append(x)
    return sik, rapor, tasinan, cikarilan


def BASLIK_ALT(b):
    return (b or "").startswith("ALT ")


def dosya_metni(ad, parcalar, kaynak):
    out = ["# " + DOSYA_BASLIK[ad], "",
           "> Her oturumda yüklenmez; gerekince `grep -n -i <sözcük> ~/ai/work/opencode/kurumsal/*.md`. Kaynak: %s, %s tarihinde "
           "kurumsal-bilgi-duzenle.py ile taşındı (metin aynen)." % (kaynak, GUN)]
    if ad in DOSYA_NOT:
        out.append(DOSYA_NOT[ad])
    for baslik, govde in parcalar:
        out += ["", "## " + re.sub(r"^\d+(\.\d+)?\.\s*", "", baslik), "", "```"] + govde + ["```"]
    return "\n".join(out) + "\n"


def main():
    kuru = "--kuru" in sys.argv
    arg = [a for a in sys.argv[1:] if not a.startswith("--")]
    yol = os.path.expanduser(arg[0] if arg else VARSAYILAN)
    if not os.path.isfile(yol):
        print("HATA: %s yok" % yol)
        return 2
    metin = open(yol, encoding="utf-8").read()
    if ISARET in metin:
        print("zaten yapılmış (dosyada '%s' bölümü var) — dokunulmadı" % ISARET)
        if not kuru:
            os.remove(os.path.abspath(__file__))
            print("betik silindi: %s" % os.path.abspath(__file__))
        return 0
    sat = metin.split("\n")
    if sat and sat[-1] == "":
        sat.pop()
    yeni, rapor, tasinan, cikarilan = duzenle(sat)
    for r in rapor:
        print("  " + r)
    if yeni is None:
        return 1
    kok = os.path.join(os.path.dirname(yol), "kurumsal")
    hedefler = {ad: os.path.join(kok, ad + ".md") for ad, p in tasinan.items() if p}
    cik_yol = os.path.join(kok, "cikarilan-%s.txt" % GUN.replace("-", ""))  # .txt: kurumsal/*.md aramasına girmez
    cakisan = [h for h in list(hedefler.values()) + [cik_yol] if os.path.exists(h)]
    if cakisan:
        print("HATA: hedef dosya zaten var, üzerine yazılmaz: %s" % ", ".join(cakisan))
        return 1
    # Sağlama: kaybolan satır var mı? (boş ve ==== satırları hariç her eski satır yeni dosyada ya da taşınan/çıkarılanda olmalı)
    kalanlar = set(yeni)
    for p in list(tasinan.values()) + [cikarilan]:
        for _, g in p:
            kalanlar.update(g)
    basliklar = {sat[i] for i in range(len(sat)) if baslik_mi(sat, i)}  # eski numaralı başlıklar yeni numarayla yazılır
    kayip = [s for s in sat if s.strip() and not CIZGI.match(s) and s not in kalanlar and s not in basliklar and s not in DEGISEN]
    print("\n  satır: %d → yüklenen %d · taşınan %d · çıkarılan %d · kayıp %d" % (
        len(sat), len(yeni), sum(len(g) for p in tasinan.values() for _, g in p), sum(len(g) for _, g in cikarilan), len(kayip)))
    if kayip:
        print("HATA: %d satır hiçbir yere gitmiyor — dokunulmadı. İlk: %r" % (len(kayip), kayip[0][:100]))
        return 1
    if kuru:
        print("\n--kuru: dosyaya dokunulmadı. Yeni kurumsal-bilgi.ini önizlemesi:\n")
        print("\n".join(yeni))
        for ad, h in hedefler.items():
            print("  yazılacak: %s (%d bölüm)" % (h, len(tasinan[ad])))
        return 0
    damga = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    yedek = "%s.%s" % (yol, damga)
    shutil.copy2(yol, yedek)
    os.makedirs(kok, exist_ok=True)
    for ad, h in hedefler.items():
        open(h, "w", encoding="utf-8").write(dosya_metni(ad, tasinan[ad], "kurumsal-bilgi.ini"))
    if cikarilan:
        open(cik_yol, "w", encoding="utf-8").write(
            "# Çıkarılan satırlar (%s)\n\n> Yüklenen dosyadan çıkarıldı: tekrar ya da kaynaksız model yazımı. Yalnız kayıt için; "
            "model bu dosyayı bilgi kaynağı olarak KULLANMAZ.\n" % GUN +
            "".join("\n## %s\n\n```\n%s\n```\n" % (b, "\n".join(g)) for b, g in cikarilan))
    open(yol, "w", encoding="utf-8").write("\n".join(yeni) + "\n")
    print("\n  yedek  : %s" % yedek)
    print("  yeni   : %s (%d satır)" % (yol, len(yeni)))
    for h in list(hedefler.values()) + ([cik_yol] if cikarilan else []):
        print("  ayrıntı: %s" % h)
    yazilan = list(hedefler.values()) + ([cik_yol] if cikarilan else [])
    print("  geri almak için: cp -p %s %s && rm %s" % (yedek, yol, " ".join(yazilan)))
    os.remove(os.path.abspath(__file__))
    print("  betik silindi: %s" % os.path.abspath(__file__))
    return 0


if __name__ == "__main__":
    sys.exit(main())

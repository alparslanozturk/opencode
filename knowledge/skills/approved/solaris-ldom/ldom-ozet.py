#!/usr/bin/env python3
# ldom-ozet.py — Solaris LDOM host'unda (control/primary domain) LUN → vdsdev → LDOM/vdisk/id tablosu, path sayısı, boş LUN'lar ve
# yeni LUN ekleme komutları. Yalnız okur (stdin/dosya); host'a hiçbir şey göndermez. Komutları ÜRETİR, çalıştırmaz.
# Neden (Alp, 2026-12-01): LUN ekleme bloklarını (add-vdsdev/add-vdisk/chown/chmod — LUN başına 4 satır, RAC'ta iki LDOM) elle yazmak
# hata üretir; hangi LUN'un boş olduğu `echo | format` + `ldm ls -o disk` + `mpathadm list lu` karşılaştırmasıyla kafadan çıkarılıyordu.
#
# kullanım:
#   ldom-ozet.py komut                                   → host'ta çalıştırılacak SALT-OKUNUR komutu basar
#   ssh root@<host> '<komut>' | ldom-ozet.py - [--path 4]
#   ... | ldom-ozet.py - --ekle <ldom>[,<ldom2>] --lun <lun|son ek>[,...] | --lun-etiket <önek>  --onek asm --ilk-id 60 [--vds primary-vds0]
#                        [--sahip grid:oinstall] [--misafir-ctrl c1] [--ref-lun <etiketli lun> --etiket i_asm]
#
# Biçim notu: ayrıştırıcı Oracle VM Server for SPARC `ldm list -o disk`, Solaris `format` ve `mpathadm list lu` çıktısına göre
# yazıldı; örnekler Alp'in saha notlarından (2026-12-01). Sahadaki ilk koşuda tabloyu `ldm ls -o disk` ham çıktısıyla karşılaştır —
# satır tanınmazsa "TANINMAYAN" bölümünde aynen basılır, uydurulmaz.
import argparse
import re
import sys

KOMUT = ("echo '#LDM'; ldm ls -o disk; echo '#FORMAT'; echo | format 2>&1; echo '#MPATH'; mpathadm list lu 2>&1; "
         "echo '#ZPOOL'; zpool status 2>&1")
LUN_RE = re.compile(r"\b(c\d+t[0-9A-Fa-f]+d\d+)(?:s\d+)?\b")


def lun_ad(s):
    m = LUN_RE.search(s or "")
    return m.group(1) if m else None


def bolumle(metin):
    bol, cur = {}, None
    for satir in metin.splitlines():
        m = re.match(r"^#(LDM|FORMAT|MPATH|ZPOOL)\s*$", satir.strip())
        if m:
            cur = m.group(1)
            bol[cur] = []
        elif cur:
            bol[cur].append(satir)
    return bol


def ldm_ayristir(satirlar):
    """→ (vdsdev: {hacim@vds: aygıt}, vdisk: [(ldom, ad, hacim@vds, id)], vds_adlari, taninmayan)"""
    vdsdev, vdisk, vdslar, taninmayan = {}, [], [], []
    ldom, bolum, vds = None, None, None
    onceki_name = False
    for s in satirlar:
        t = s.split()
        if not t or re.match(r"^-{5,}$", s.strip()):
            continue  # boş satır / domain ayracı
        if t == ["NAME"]:
            onceki_name = True
            continue
        if onceki_name:
            ldom, bolum, onceki_name = t[0], None, False
            continue
        if len(t) == 1 and t[0] in ("VDS", "DISK", "VCC", "VSW", "VDPCS", "VDPCC"):
            bolum, vds = t[0], None
            continue
        if t[0] in ("NAME",) or "VOLUME" in t:
            continue  # sütun başlığı
        if bolum == "VDS":
            aygit = next((x for x in t if x.startswith("/")), None)
            if not aygit:
                if len(t) == 1:
                    vds = t[0]  # hacimsiz vds satırı
                    vdslar.append(vds)
                continue
            kalan = [x for x in t if x != aygit]
            if len(kalan) >= 2 and (kalan[0] in vdslar or re.search(r"vds\d*$", kalan[0])):
                vds = kalan[0]
                if vds not in vdslar:
                    vdslar.append(vds)
                kalan = kalan[1:]
            if not vds or not kalan:
                taninmayan.append(s)
                continue
            vdsdev["%s@%s" % (kalan[0], vds)] = aygit
        elif bolum == "DISK":
            hacim = next((x for x in t if "@" in x and not x.startswith("disk@")), None)
            if not hacim:
                taninmayan.append(s)
                continue
            sonra = t[t.index(hacim) + 1:]
            kimlik = next((x for x in sonra if x.isdigit()), None)
            vdisk.append((ldom, t[0], hacim, int(kimlik) if kimlik else None))
    return vdsdev, vdisk, vdslar, taninmayan


def format_ayristir(satirlar):
    """→ {lun: {'tanim':…, 'etiket':…, 'gib':…, 'etiketsiz':bool}}"""
    d = {}
    for s in satirlar:
        m = re.match(r"^\s*(c\w+d\d+):\s*configured with capacity of\s*(\S+)", s)
        if m:
            d.setdefault(m.group(1), {})["etiketsiz"] = True
            d[m.group(1)]["kapasite"] = m.group(2)
            continue
        m = re.match(r"^\s*\d+\.\s+(c\w+d\d+)\s+<([^>]*)>\s*(\S+)?", s)
        if m:
            g = d.setdefault(m.group(1), {})
            g["tanim"] = " ".join(m.group(2).split())
            g["etiket"] = m.group(3) or ""
            geo = re.search(r"cyl\s+(\d+)\s+alt\s+\d+\s+hd\s+(\d+)\s+sec\s+(\d+)", m.group(2))
            if geo:
                c, h, se = (int(x) for x in geo.groups())
                g["gib"] = c * h * se * 512 / 1024.0 ** 3
    return d


def mpath_ayristir(satirlar):
    d, cur = {}, None
    for s in satirlar:
        lun = lun_ad(s) if "/dev/rdsk/" in s else None
        if lun:
            cur = lun
            d[cur] = [None, None]
            continue
        m = re.search(r"(Total|Operational) Path Count:\s*(\d+)", s)
        if m and cur:
            d[cur][0 if m.group(1) == "Total" else 1] = int(m.group(2))
    return d


def ozet(metin, args):
    bol = bolumle(metin)
    if "LDM" not in bol or "FORMAT" not in bol:
        sys.exit("girdi bölümleri yok (#LDM/#FORMAT) — komutu `ldom-ozet.py komut` çıktısıyla çalıştır")
    vdsdev, vdisk, vdslar, taninmayan = ldm_ayristir(bol["LDM"])
    fmt = format_ayristir(bol["FORMAT"])
    mp = mpath_ayristir(bol.get("MPATH", []))
    pool = {lun_ad(s) for s in bol.get("ZPOOL", []) if lun_ad(s)}
    lun_hacim = {}
    for hacim, aygit in vdsdev.items():
        lun_hacim.setdefault(lun_ad(aygit), []).append(hacim)
    hacim_ldom = {h: (l, i) for (l, _a, h, i) in vdisk}

    print("== LUN tablosu (host) — kaynak: echo | format · ldm ls -o disk · mpathadm list lu · zpool status")
    print("%-44s %-9s %-10s %-6s %s" % ("LUN", "≈GiB", "etiket", "path", "kullanım"))
    bos = []
    for lun in sorted(set(fmt) | set(lun_hacim)):
        f = fmt.get(lun, {})
        gib = "%.1f" % f["gib"] if "gib" in f else (f.get("kapasite", "?") if f.get("etiketsiz") else "?")
        etiket = "ETIKETSIZ" if f.get("etiketsiz") else (f.get("etiket") or "-")
        t, o = mp.get(lun, [None, None])
        yol = "?" if t is None else ("%s/%s" % (o, t))
        uyari = "" if t is None or (o == t and t >= args.path) else "  ⚠️ path %s (beklenen %d)" % (yol, args.path)
        kul = []
        for h in lun_hacim.get(lun, []):
            l, i = hacim_ldom.get(h, ("(vdisk yok)", None))
            kul.append("%s → %s id=%s" % (h, l, i if i is not None else "-"))
        if lun in pool:
            kul.append("zpool (host)")
        if not kul and lun in fmt:
            bos.append(lun)
        print("%-44s %-9s %-10s %-6s %s%s" % (lun, gib, etiket, yol, "; ".join(kul) or "BOŞ (vdsdev/pool yok)", uyari))

    print("\n== LDOM başına disk id'leri")
    ldomlar = sorted({l for (l, _a, _h, _i) in vdisk if l})
    for l in ldomlar:
        ids = sorted(i for (x, _a, _h, i) in vdisk if x == l and i is not None)
        print("  %-28s id: %s · sıradaki boş: %s" % (l, ", ".join(map(str, ids)) or "-", (max(ids) + 1) if ids else "?"))
    print("\n== BOŞ LUN adayları (format'ta var, hiçbir vdsdev'de ve host pool'unda yok): %s" % (", ".join(bos) or "yok"))
    print("   Not: başka bir host'un/kümenin kullandığını bu tablo göremez — LUN'un bu iş için verildiğini kullanıcı teyit eder.")
    if taninmayan:
        print("\n== TANINMAYAN ldm satırları (aynen; ayrıştırıcıyı güncelle):")
        for s in taninmayan:
            print("   " + s)
    if args.ekle:
        uret(args, fmt, lun_hacim, vdslar, vdisk, pool)


def lun_coz(args, fmt, lun_hacim, pool=frozenset()):
    """LUN adını model/kullanıcı elle YAZMASIN (saha 2026-12-02: model LUN adına bir harf ekledi): --lun tam ad ya da format'ta TEK
    eşleşen son ek (ör. A61), --lun-etiket format etiketi öneki (ör. i_asm → etiket sırasıyla). Tam ad hep format çıktısından gelir."""
    if args.lun_etiket:
        # İnceleme 2026-12-07: önek eşleşmesi i_asmbak/i_asm_old'u da alıyordu; yalnız <önek><sayı> ve --adet şart; host zpool'u hariç
        if not args.adet:
            sys.exit("ÜRETİLMEDİ — --lun-etiket ile --adet N ver (kaç LUN eklenecek; kullanıcıdan)")
        def sira(l):
            e = fmt[l].get("etiket") or ""
            return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", e)]
        desen = re.compile(re.escape(args.lun_etiket) + r"\d+$")
        secim = sorted((l for l in fmt if desen.match(fmt[l].get("etiket") or "")), key=sira)
        bos = [l for l in secim if l not in lun_hacim and l not in pool]
        if not bos:
            sys.exit("ÜRETİLMEDİ — format'ta etiketi '%s<sayı>' olan boş LUN yok" % args.lun_etiket)
        if len(bos) < args.adet:
            sys.exit("ÜRETİLMEDİ — %d LUN istendi, etiketi '%s<sayı>' olan boş LUN %d: %s" % (
                args.adet, args.lun_etiket, len(bos), ", ".join("%s (%s)" % (l, fmt[l].get("etiket")) for l in bos)))
        return bos[:args.adet]
    out = []
    for x in [y for y in (args.lun or "").split(",") if y]:
        if x in fmt:
            out.append(x)
            continue
        es = [l for l in fmt if l.upper().endswith(x.upper()) or re.sub(r"d\d+$", "", l).upper().endswith(x.upper())]
        if len(es) != 1:
            sys.exit("ÜRETİLMEDİ — '%s' format'ta %s: %s" % (x, "bulunamadı" if not es else "birden çok LUN'a uyuyor",
                                                            ", ".join(es) or "-"))
        out.append(es[0])
    if len(set(out)) != len(out):  # inceleme 2026-12-07: AA61 + A61 aynı LUN → misafirde iki disk
        sys.exit("ÜRETİLMEDİ — aynı LUN iki kez verildi: %s" % ", ".join(sorted({l for l in out if out.count(l) > 1})))
    return out


def uret(args, fmt, lun_hacim, vdslar, vdisk, pool=frozenset()):
    ldomlar = [x for x in args.ekle.split(",") if x]
    lunlar = lun_coz(args, fmt, lun_hacim, pool)
    if not lunlar or args.ilk_id is None:
        sys.exit("--ekle için --lun (ya da --lun-etiket) ve --ilk-id gerekli")
    vds = args.vds or (vdslar[0] if len(vdslar) == 1 else None)
    if not vds:
        sys.exit("vds adı belirlenemedi (%s) — --vds ver" % (", ".join(vdslar) or "ldm çıktısında VDS yok"))
    hata = [l for l in lunlar if l not in fmt] + [l for l in lunlar if l in lun_hacim] + [l for l in lunlar if l in pool]
    if hata:
        sys.exit("ÜRETİLMEDİ — format'ta olmayan, zaten vdsdev'de ya da host zpool'unda kullanılan LUN: %s" % ", ".join(hata))
    kullanilan = {(l, i) for (l, _a, _h, i) in vdisk}
    cakisan = ["%s id=%d" % (l, args.ilk_id + k) for l in ldomlar for k in range(len(lunlar)) if (l, args.ilk_id + k) in kullanilan]
    if cakisan:
        sys.exit("ÜRETİLMEDİ — id dolu: %s (sıradaki boş id'yi tablodan al)" % ", ".join(cakisan))
    if args.etiket and len("%s%d" % (args.etiket, args.ilk_id + len(lunlar) - 1)) > 8:
        sys.exit("etiket 8 karakteri aşıyor (format volname sınırı): %s…" % args.etiket)
    sahip = args.sahip or ("grid:oinstall" if len(ldomlar) > 1 else "oracle:dba")
    print("\n== ÜRETİLEN KOMUTLAR — ÇALIŞTIRILMADI. Önce tek LUN, ölç, sonra kalanlar. (%s: %s)" % (
        "RAC — aynı LUN her düğüme aynı id ile" if len(ldomlar) > 1 else "tek LDOM", ", ".join(ldomlar)))
    if args.ref_lun:
        ref = fmt.get(args.ref_lun, {})
        print("\n# 1) etiket/slice (host) — referans: %s · her LUN ayrı ONAY ister (kilit)" % args.ref_lun)
        for k, lun in enumerate(lunlar):
            if "gib" in ref and "gib" in fmt[lun] and abs(ref["gib"] - fmt[lun]["gib"]) > 0.01:
                print("# ATLANDI %s: boyut referanstan farklı (%.1f ≠ %.1f GiB) — VTOC kopyalanamaz" % (lun, fmt[lun]["gib"], ref["gib"]))
                continue
            ad = ("%s%d" % (args.etiket, args.ilk_id + k)) if args.etiket else None
            print("prtvtoc /dev/rdsk/%ss2 | fmthard -s -%s /dev/rdsk/%ss2" % (args.ref_lun, (" -n %s" % ad) if ad else "", lun))
        print("# doğrula: prtvtoc /dev/rdsk/<lun>s2 ; echo | format | grep <lun>")
    print("\n# 2) host'a ekle (canlı — LDOM kapanmaz)")
    if len(ldomlar) > 1:
        print("# RAC: aynı LUN aynı vds'ten ikinci kez export ediliyor — Oracle VM Server for SPARC 2.2 kılavuzu bunun için ikinci\n"
              "# add-vdsdev'de -f ister; -f'nin anlamı sürüme göre değişir → `ldm -V` + `man ldm` ile teyit et, hata alırsan DUR, sor.")
    for l in ldomlar:
        taban = re.sub(r"-ldom$", "", l)
        for k, lun in enumerate(lunlar):
            print("# %s · format etiketi: %s" % (lun, fmt[lun].get("etiket") or "-"))
            print("ldm add-vdsdev /dev/dsk/%ss2 %s_%s%d@%s" % (lun, taban, args.onek, args.ilk_id + k, vds))
        for k, lun in enumerate(lunlar):
            h = "%s_%s%d" % (taban, args.onek, args.ilk_id + k)
            print("ldm add-vdisk id=%d %s %s@%s %s" % (args.ilk_id + k, h, h, vds, l))
    print("\n# 3) her misafirde (%s; misafir denetleyicisi %s — `echo | format` ile doğrula)" % (sahip, args.misafir_ctrl))
    for k in range(len(lunlar)):
        print("chown %s /dev/rdsk/%sd%ds6" % (sahip, args.misafir_ctrl, args.ilk_id + k))
    for k in range(len(lunlar)):
        print("chmod 660 /dev/rdsk/%sd%ds6" % (args.misafir_ctrl, args.ilk_id + k))
    print("ls -lL /dev/rdsk/%sd*s6" % args.misafir_ctrl)
    print("\n# 4) host: ldm ls -o disk <ldom> ile doğrula; sonra kalıcı kayıt: ldm add-spconfig <YYYYMMDDHHMM>")


def main(argv):
    ap = argparse.ArgumentParser(description="Solaris LDOM disk özeti ve LUN ekleme komutları (yalnız okur, üretir)")
    ap.add_argument("girdi", help="'komut' | '-' (stdin) | dosya")
    ap.add_argument("--path", type=int, default=4, help="beklenen path sayısı (Alp: kurumda 4)")
    ap.add_argument("--ekle", help="LDOM adı(ları), virgüllü — RAC'ta iki düğüm")
    ap.add_argument("--lun", help="eklenecek LUN(lar), virgüllü: tam ad (c0t…d0) ya da format'ta tek eşleşen son ek (A61)")
    ap.add_argument("--lun-etiket", dest="lun_etiket", help="format etiketi <önek><sayı> olan boş LUN'lar (ör. i_asm → i_asm3), etiket sırasıyla; --adet şart")
    ap.add_argument("--adet", type=int, help="--lun-etiket ile kaç LUN (kullanıcının söylediği sayı)")
    ap.add_argument("--onek", default="asm", help="hacim adı öneki (notlarda: asm, tidata)")
    ap.add_argument("--ilk-id", type=int, dest="ilk_id")
    ap.add_argument("--vds", help="vds adı (tek vds varsa çıktıdan alınır)")
    ap.add_argument("--sahip", help="misafirde sahip (varsayılan RAC grid:oinstall, tek oracle:dba)")
    ap.add_argument("--misafir-ctrl", dest="misafir_ctrl", default="c1", help="misafirde denetleyici (notlarda c1)")
    ap.add_argument("--ref-lun", dest="ref_lun", help="etiket/slice'ı kopyalanacak, aynı boyutlu hazır LUN")
    ap.add_argument("--etiket", help="volname öneki, en çok 8 karakter toplam (notlarda i_asm)")
    args = ap.parse_args(argv)
    if args.girdi == "komut":
        print(KOMUT)
        return 0
    metin = sys.stdin.read() if args.girdi == "-" else open(args.girdi).read()
    ozet(metin, args)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

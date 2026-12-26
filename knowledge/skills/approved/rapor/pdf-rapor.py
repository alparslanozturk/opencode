#!/usr/bin/env python3
# pdf-rapor.py — Markdown alt kümesinden düzgün PDF (fpdf2). Model yalnız İÇERİĞİ yazar (.md); yerleşim, Türkçe font, tablo ve tek
# sayfaya sığdırma betikte. Neden (saha 2026-11-05): model fpdf2 koordinatlarını elle yazdı — tablolar boş, metinler üst üste,
# Türkçe harfler silinmiş ("COZULDU", "calisiyor"); Alp: "tek sayfa ve düzgün dedim ama karışık olmuş".
#
# kullanım:
#   pdf-rapor.py <girdi.md> <çıktı.pdf> [--tek-sayfa] [--font <ttf>] [--yatay]
# Girdi (her satır tek öğe; boş satır paragraf ayırır):
#   # Başlık                    | ilk satır; hemen altındaki düz satır alt başlık (tarih · küme · ns)
#   ## Bölüm · ### Alt bölüm
#   > [sorun] metin             | kırmızı kutu · > [tamam] yeşil · > [not] gri
#   - madde
#   | a | b |  + |---|---|      | tablo; ilk satır başlık. Hücre TAMAM / HATA / EKSİK / BEKLİYOR ile başlıyorsa renklenir
#   düz metin, **kalın**, `kod`
#   ``` … ```                   | komut bloğu: satırlar ve `--seçenek` aynen basılır (saha 2026-12-25: `--` siliniyordu, komut bozuk çıkmıştı)
#   ```sekil katman … ```       | alttan üste katman çizimi; her satır "etiket: kutu | kutu", satırlar okla bağlanır
#   ```sekil akis … ```         | numaralı adım akışı; "adım | adım | …" (sığmayan alt satıra geçer)
#                               | kutu başına renk: [tamam] [sorun] [bekliyor] [vurgu] [gri]; kutuda alt satır: " // "
# Çıkış: 0 tamam · 1 tek sayfaya sığmadı (PDF yine yazılır) · 2 hata (fpdf2 yok, font yok, girdi yok)
import inspect
import os
import re
import sys

TURKCE = "çğıİöşüÇĞÖŞÜ"
DURUM = [  # tablo hücresi: baştaki sözcük → (dolgu, yazı)
    (re.compile(r"^(TAMAM|TAM|OK|✓)(?!\w)"), ((214, 240, 224), (20, 100, 55))),
    (re.compile(r"^(HATA|EKSİK|EKSIK|SORUN|BOZUK|⛔)(?!\w)"), ((250, 219, 216), (150, 30, 20))),
    (re.compile(r"^(BEKLİYOR|BEKLIYOR|BEKLE|BAK|ÖLÇÜLMEDİ|SÜRÜYOR)(?!\w)"), ((253, 240, 208), (130, 85, 0))),
]
SEKIL_RENK = {  # dolgu, kenar
    "tamam": ((214, 240, 224), (39, 140, 80)), "sorun": ((250, 219, 216), (192, 57, 43)), "bekliyor": ((253, 240, 208), (200, 140, 20)),
    "vurgu": ((214, 230, 248), (40, 100, 170)), "gri": ((236, 238, 241), (140, 148, 158)), "": ((248, 250, 252), (120, 135, 155)),
}
# Aksansız yazılmış Türkçe (saha 2026-12-25: "Aciklama", "Kalan Isler") — yalnız uyarı; metni betik değiştirmez.
AKSANSIZ = re.compile(r"\b(aciklama\w*|kalan isler|ogrenilen\w*|yapilandirma\w*|surumu\w*|suruc\w*|bagimli\w*|calis(ir|iyor|ti|an)\w*|acik modul|"
                      r"gerekli aracilar|dogrula\w*|duzelt\w*|kisitlama|yayinlan\w*|tanimli)\b", re.I)
KUTU = {"sorun": ((253, 236, 234), (192, 57, 43)), "tamam": ((233, 247, 239), (39, 174, 96)), "not": ((242, 243, 245), (127, 140, 141))}


def font_bul(zorla=None):
    # Türkçe harflerin hepsi fontta olmalı (fontTools cmap — fpdf2'nin bağımlılığı). Tercih: Sans, Mono değil, normal kalınlık.
    try:
        from fontTools.ttLib import TTFont
    except ImportError:
        TTFont = None
    adaylar = [zorla] if zorla else []
    if not zorla:
        for kok in ("/usr/share/fonts", "/usr/local/share/fonts", os.path.expanduser("~/.fonts")):
            for d, _, dosyalar in os.walk(kok):
                adaylar += [os.path.join(d, f) for f in dosyalar if f.lower().endswith(".ttf")]

    def puan(y):
        a = os.path.basename(y).lower()
        return (("mono" in a) * 4 + ("serif" in a and "sans" not in a) * 2 + ("italic" in a or "oblique" in a) * 8
                + ("bold" in a) * 8 + ("light" in a or "thin" in a or "condensed" in a) * 3 + ("sans" not in a) + ("[" in a), a)  # "[wght]": değişken font — eski fpdf2 çizemiyor

    for y in sorted(adaylar, key=puan):
        if TTFont is None:
            return y
        try:
            cmap = TTFont(y, fontNumber=0, lazy=True).getBestCmap() or {}
        except Exception:
            continue
        if all(ord(h) in cmap for h in TURKCE):
            return y
    return None


def kalin_bul(normal):
    d, a = os.path.split(normal)
    for aday in (a.replace("Regular", "Bold"), a.replace(".ttf", "-Bold.ttf"), a.replace("-Regular", "-Bold")):
        if aday != a and os.path.isfile(os.path.join(d, aday)):
            return os.path.join(d, aday)
    return None


def sekil_oku(satirlar):
    """Şekil bloğu → [(etiket, [(renk, [kutu satırları])])]."""
    out = []
    for s in satirlar:
        if not s.strip():
            continue
        m = re.match(r"\s*([^:|\[]{1,40}):\s+(.*)$", s)
        etiket, govde = (m.group(1).strip(), m.group(2)) if m else ("", s.strip())
        kutular = []
        for k in govde.split("|"):
            r = re.match(r"\s*\[(tamam|sorun|bekliyor|vurgu|gri)\]\s*(.*)$", k)
            kutular.append((r.group(1) if r else "", [x.strip() for x in (r.group(2) if r else k).split(" // ")]))
        out.append((etiket, kutular))
    return out


def ayristir(metin):
    ogeler, tablo, paragraf = [], None, []
    blok = None  # (dil, satırlar) — ``` içi olduğu gibi

    def bitir():
        nonlocal tablo, paragraf
        if tablo:
            ogeler.append(("tablo", tablo))
        if paragraf:
            ogeler.append(("metin", " ".join(paragraf)))
        tablo, paragraf = None, []

    for satir in metin.splitlines():
        s = satir.strip()
        if blok is not None:
            if s.startswith("```"):
                m = re.match(r"sekil\s+(katman|akis)\b", blok[0])
                ogeler.append(("sekil", (m.group(1), sekil_oku(blok[1]))) if m else ("kod", blok[1]))
                blok = None
            else:
                blok[1].append(satir.rstrip())
            continue
        if s.startswith("```"):
            bitir()
            blok = (s[3:].strip().lower(), [])
            continue
        if s.startswith("|"):
            if paragraf:
                ogeler.append(("metin", " ".join(paragraf)))
                paragraf = []
            hucre = [h.strip() for h in s.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", h) for h in hucre if h):
                continue
            tablo = (tablo or []) + [hucre]
            continue
        if tablo:
            ogeler.append(("tablo", tablo))
            tablo = None
        if not s:
            bitir()
        elif re.match(r"#{3,6} ", s):
            bitir(); ogeler.append(("altbolum", s.lstrip("# ")))
        elif s.startswith("## "):
            bitir(); ogeler.append(("bolum", s[3:]))
        elif s.startswith("# "):
            bitir(); ogeler.append(("baslik", s[2:]))
        elif s.startswith(">"):
            bitir()
            m = re.match(r">\s*\[(sorun|tamam|not)\]\s*(.*)", s, re.I)
            ogeler.append(("kutu", (m.group(1).lower(), m.group(2)) if m else ("not", s.lstrip("> "))))
        elif re.match(r"[-*] ", s):
            bitir(); ogeler.append(("madde", s[2:]))
        else:
            paragraf.append(s)
    bitir()
    if blok is not None:  # kapanmamış ``` — içerik kaybolmasın
        ogeler.append(("kod", blok[1]))
    if len(ogeler) > 1 and ogeler[0][0] == "baslik" and ogeler[1][0] == "metin":
        ogeler[1] = ("alt", ogeler[1][1])
    return ogeler


def sade(t, kalin=True):
    t = t.replace("`", "")
    return t if kalin else t.replace("**", "")


def yaz_sigdir(pdf, metin, en, boyut, stil=""):
    """Metni kutu enine sığacak en büyük puntoya indir (en az 5 pt), yine sığmazsa kırp."""
    b = boyut
    pdf.set_font("g", stil, b)
    while pdf.get_string_width(metin) > en and b > 5:
        b -= 0.5
        pdf.set_font("g", stil, b)
    while pdf.get_string_width(metin) > en and len(metin) > 2:
        metin = metin[:-2].rstrip("…") + "…"
    return metin


def kutu_ciz(pdf, x, y, en, boy, renk, satirlar, boyut):
    dolgu, kenar = SEKIL_RENK[renk]
    pdf.set_fill_color(*dolgu)
    pdf.set_draw_color(*kenar)
    pdf.set_line_width(0.3)
    pdf.rect(x, y, en, boy, style="DF")
    h = boyut * 0.42
    ust = y + (boy - h * len(satirlar)) / 2
    for i, s in enumerate(satirlar):
        t = yaz_sigdir(pdf, sade(s).replace("**", ""), en - 1.6, boyut - (1 if i else 0), "" if i else "B")
        pdf.set_xy(x, ust + i * h)
        pdf.cell(en, h, t, align="C")


def ok_ciz(pdf, x1, y1, x2, y2):
    pdf.set_draw_color(110, 120, 135)
    pdf.set_fill_color(110, 120, 135)
    pdf.set_line_width(0.35)
    pdf.line(x1, y1, x2, y2)
    u = 1.3
    if x1 == x2:
        pdf.polygon([(x2, y2), (x2 - u, y2 - u * 1.4), (x2 + u, y2 - u * 1.4)], style="F")
    else:
        pdf.polygon([(x2, y2), (x2 - u * 1.4, y2 - u), (x2 - u * 1.4, y2 + u)], style="F")


AKIS_SUTUN = 5


def sekil_boyu(tur, satirlar, boyut):
    kat = [max(len(k[1]) for k in kutular) * boyut * 0.42 + 4 for _, kutular in satirlar]
    if tur == "katman":
        return sum(kat) + 5 * (len(kat) - 1) + 3
    return sum(-(-len(kutular) // AKIS_SUTUN) * (k + 4) for k, (_, kutular) in zip(kat, satirlar)) + 2


def sekil_ciz(pdf, tur, satirlar, boyut, W):
    x0, y = pdf.l_margin, pdf.get_y() + 1
    if tur == "katman":
        et = 30 if any(e for e, _ in satirlar) else 0
        for i, (etiket, kutular) in enumerate(satirlar):
            boy = max(len(k[1]) for k in kutular) * boyut * 0.42 + 4
            if etiket:
                pdf.set_text_color(90, 98, 110)
                t = yaz_sigdir(pdf, etiket, et - 2, boyut - 1)
                pdf.set_xy(x0, y)
                pdf.cell(et - 2, boy, t)
                pdf.set_text_color(0, 0, 0)
            ara = 1.5
            en = (W - et - ara * (len(kutular) - 1)) / len(kutular)
            for j, (renk, metinler) in enumerate(kutular):
                kutu_ciz(pdf, x0 + et + j * (en + ara), y, en, boy, renk, metinler, boyut)
            y += boy
            if i < len(satirlar) - 1:
                ok_ciz(pdf, x0 + et + (W - et) / 2, y + 0.4, x0 + et + (W - et) / 2, y + 4.6)
                y += 5
    else:
        ara = 5
        en = (W - ara * (AKIS_SUTUN - 1)) / AKIS_SUTUN
        for _, kutular in satirlar:
            boy = max(len(k[1]) for k in kutular) * boyut * 0.42 + 4
            for j, (renk, metinler) in enumerate(kutular):
                s = j % AKIS_SUTUN
                if j and not s:
                    y += boy + 4
                x = x0 + s * (en + ara)
                if s:
                    ok_ciz(pdf, x - ara + 0.4, y + boy / 2, x - 0.4, y + boy / 2)
                kutu_ciz(pdf, x, y, en, boy, renk, metinler, boyut)
            y += boy + 4
    pdf.set_line_width(0.2)
    pdf.set_xy(x0, y + 2)


def sutun_genisligi(pdf, satirlar, W):
    """En uzun sözcük (sunucu adı, sürüm) bölünmesin: önce sözcük eni, kalan yer satır uzunluğuna göre paylaşılır."""
    sutun = len(satirlar[0])
    olc = lambda t: pdf.get_string_width(t) + 3.2  # noqa: E731
    enaz = [max(max([olc(k) for k in r[i].split()] or [6]) for r in satirlar) for i in range(sutun)]
    tam = [max(max(olc(r[i]) for r in satirlar), enaz[i]) for i in range(sutun)]
    if sum(enaz) >= W:
        return [e / sum(enaz) for e in enaz]
    fark = [min(t, W * 0.6) - e if t > e else 0 for t, e in zip(tam, enaz)]
    fark = [max(f, 0) for f in fark]
    bos = W - sum(enaz)
    pay = [e + (bos * f / sum(fark) if sum(fark) else bos / sutun) for e, f in zip(enaz, fark)]
    return [x / sum(pay) for x in pay]


def kod_satirlari(pdf, satirlar, en):
    """Uzun komutu sözcük sınırında böl; devam satırı girintili ve ' \\' ile — kopyalanınca yine tek komut."""
    out = []
    for s in satirlar:
        while pdf.get_string_width(s) > en:
            k = len(s)
            while k > 0 and (pdf.get_string_width(s[:k] + " \\") > en or (k < len(s) and s[k] != " ")):
                k -= 1
            if k <= len(s) - len(s.lstrip()) + 1:  # bölünecek boşluk yok
                break
            out.append(s[:k] + " \\")
            s = "    " + s[k:].lstrip()
        out.append(s)
    return out


def ciz(ogeler, font, kalin, boyut, yatay):
    from fpdf import FPDF
    from fpdf.fonts import FontFace

    class Belge(FPDF):
        # fpdf2'nin işaretlerinden yalnız **kalın** kalsın: "--" altı çizili, "__" italik, "~~" üstü çizili sayılıp SİLİNİYORDU
        # (`--kernel-module-type=open` → `kernel-module-type=open`). Karşılıkları metinde geçmeyecek denetim karakterleri.
        MARKDOWN_ITALICS_MARKER = "\x01\x01"
        MARKDOWN_STRIKETHROUGH_MARKER = "\x02\x02"
        MARKDOWN_UNDERLINE_MARKER = "\x03\x03"
        MARKDOWN_MARKERS = ("**", "\x01\x01", "\x02\x02", "\x03\x03")
        MARKDOWN_ESCAPE_CHARACTER = "\x04"
        MARKDOWN_BULLET_REGEX = re.compile(r"(?!)")

        def footer(self):
            if self.page_no() == 1 and not self.cok_sayfa:
                return
            self.set_y(-9)
            self.set_font("g", "", 7.5)
            self.set_text_color(130, 130, 130)
            self.cell(0, 4, "%d / {nb}" % self.page_no(), align="C")
            self.set_text_color(0, 0, 0)

    Belge.cok_sayfa = not TEK_SAYFA
    pdf = Belge(orientation="L" if yatay else "P", format="A4")
    pdf.set_margins(14, 12, 14)
    pdf.set_auto_page_break(True, 12)
    # değişken font: kalınlık eksenden (fpdf2 `variations`); eski fpdf2'de bu parametre yok → kalınsız basılır
    degisken = "[wght" in os.path.basename(font) and "variations" in inspect.signature(FPDF.add_font).parameters
    pdf.add_font("g", "", font, **({"variations": {"wght": 400}} if degisken else {}))
    if kalin or degisken:
        pdf.add_font("g", "B", kalin or font, **({"variations": {"wght": 700}} if degisken and not kalin else {}))
    else:
        pdf.add_font("g", "B", font)
    kalin = kalin or degisken
    pdf.add_page()
    W = pdf.epw
    lh = boyut * 0.5

    def yer_ac(i):
        """Başlık, altındaki ilk öğeyle aynı sayfada kalsın; şekil bölünmesin."""
        gerek = 0
        for t, v in ogeler[i:i + 5]:
            if t in ("bolum", "altbolum"):
                gerek += boyut
                continue
            if t in ("metin", "kutu"):
                gerek += 12
                continue
            gerek += sekil_boyu(v[0], v[1], boyut - 1.5) + 2 if t == "sekil" else max(18, min(len(v), 12) * (lh + 0.4) + 4) if t == "kod" else 18
            break
        if gerek < pdf.eph and pdf.get_y() + gerek > pdf.h - pdf.b_margin:
            pdf.add_page()

    for sira, (tur, v) in enumerate(ogeler):
        if tur in ("bolum", "altbolum", "sekil"):
            yer_ac(sira)
        if tur == "altbolum":
            pdf.ln(lh * 0.3)
            pdf.set_font("g", "B", boyut + 0.5)
            pdf.multi_cell(W, lh + 0.6, sade(v, False), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(lh * 0.2)
        elif tur == "sekil":
            sekil_ciz(pdf, v[0], v[1], boyut - 1.5, W)
        elif tur == "kod":
            pdf.set_font("g", "", boyut - 0.5)
            pdf.set_fill_color(240, 242, 245)
            ks = kod_satirlari(pdf, v or [""], W - 4)
            if len(ks) <= 12 and pdf.will_page_break(len(ks) * (lh + 0.4)):  # kısa komut bloğu iki sayfaya bölünmez
                pdf.add_page()
            for s in ks:
                pdf.cell(W, lh + 0.4, "  " + s, fill=True, new_x="LMARGIN", new_y="NEXT")
            pdf.ln(lh * 0.5)
        elif tur == "baslik":
            pdf.set_font("g", "B", boyut + 6)
            pdf.multi_cell(W, (boyut + 6) * 0.5, sade(v), align="C", new_x="LMARGIN", new_y="NEXT")
        elif tur == "alt":
            pdf.set_font("g", "", boyut - 1)
            pdf.set_text_color(110, 110, 110)
            pdf.multi_cell(W, lh, sade(v), align="C", new_x="LMARGIN", new_y="NEXT")
            pdf.set_text_color(0, 0, 0)
            pdf.ln(lh * 0.6)
        elif tur == "bolum":
            pdf.ln(lh * 0.5)
            pdf.set_font("g", "B", boyut + 2)
            pdf.multi_cell(W, (boyut + 2) * 0.5, sade(v), new_x="LMARGIN", new_y="NEXT")
            y = pdf.get_y()
            pdf.set_draw_color(180, 180, 180)
            pdf.line(pdf.l_margin, y, pdf.l_margin + W, y)
            pdf.ln(lh * 0.4)
        elif tur == "kutu":
            ton, metin = v
            dolgu, kenar = KUTU[ton]
            pdf.set_fill_color(*dolgu)
            pdf.set_draw_color(*kenar)
            pdf.set_font("g", "", boyut)
            pdf.multi_cell(W, lh + 1, sade(metin, kalin), border=1, fill=True, markdown=bool(kalin), padding=1.5, align="L",
                           new_x="LMARGIN", new_y="NEXT")
            pdf.ln(lh * 0.4)
        elif tur == "madde":
            pdf.set_font("g", "", boyut)
            pdf.cell(5, lh, "•")
            pdf.multi_cell(W - 5, lh, sade(v, kalin), markdown=bool(kalin), align="L", new_x="LMARGIN", new_y="NEXT")
        elif tur == "metin":
            pdf.set_font("g", "", boyut)
            pdf.multi_cell(W, lh, sade(v, kalin), markdown=bool(kalin), align="L", new_x="LMARGIN", new_y="NEXT")
            pdf.ln(lh * 0.3)
        elif tur == "tablo":
            sutun = max(len(r) for r in v)
            koyu = {(n, i) for n, r in enumerate(v) for i, h in enumerate(r) if re.match(r"\*\*[^*]+\*\*$", h)}
            satirlar = [[sade(h).replace("**", "") for h in r] + [""] * (sutun - len(r)) for r in v]
            pdf.set_font("g", "B" if kalin else "", boyut - 0.5)
            genislik = sutun_genisligi(pdf, satirlar, W)
            pdf.set_font("g", "", boyut - 0.5)
            pdf.set_draw_color(190, 190, 190)
            pdf.set_fill_color(248, 249, 250)
            with pdf.table(col_widths=genislik, width=W, line_height=lh + 0.6, text_align="LEFT", padding=1,
                           headings_style=FontFace(emphasis="BOLD", fill_color=(230, 234, 240)),
                           cell_fill_color=(248, 249, 250), cell_fill_mode="ROWS") as t:
                for n, r in enumerate(satirlar):
                    satir = t.row()
                    for i, h in enumerate(r):
                        ton = next((c for d, c in DURUM if d.match(h)), None) if n else None
                        satir.cell(h, style=FontFace(emphasis="BOLD", color=ton[1], fill_color=ton[0]) if ton else
                                    FontFace(emphasis="BOLD") if n and (n, i) in koyu else None)
            pdf.ln(lh * 0.5)
    return pdf


TEK_SAYFA = False


def main(argv):
    global TEK_SAYFA
    TEK_SAYFA = "--tek-sayfa" in argv
    if len(argv) < 2 or argv[0] in ("-h", "--help"):
        print(open(__file__, encoding="utf-8").read().split("\nimport")[0])
        return 0 if argv else 2
    girdi, cikti = argv[0], argv[1]
    try:
        import fpdf  # noqa: F401
    except ImportError:
        print("fpdf2 kurulu değil — kurulum değişikliktir (onay; tercihen venv: python3 -m venv ~/ai/work/venv-rapor && "
              "~/ai/work/venv-rapor/bin/pip install fpdf2). Kurulmadan: HTML üret, tarayıcıdan yazdır (rapor §A).")
        return 2
    if not os.path.isfile(girdi):
        print("girdi yok: %s" % girdi)
        return 2
    if os.path.exists(cikti):
        print("%s zaten var — üzerine yazılmadı (ada sürüm ekle ya da kullanıcıya sor)" % cikti)
        return 2
    font = font_bul(argv[argv.index("--font") + 1] if "--font" in argv else None)
    if not font:
        print("Türkçe harfleri (%s) içeren TTF bulunamadı — `find / -name '*.ttf'` ile ara, --font ile ver" % TURKCE)
        return 2
    kalin = kalin_bul(font)
    metin = open(girdi, encoding="utf-8").read()
    ogeler = ayristir(metin)
    aksansiz = sorted({m.group(0) for m in AKSANSIZ.finditer(metin)})
    if aksansiz:
        print("UYARI: Türkçe harfsiz yazılmış sözcükler var, .md'de düzelt: %s" % ", ".join(aksansiz[:12]))
    boyut, pdf = 10.0, None
    while True:
        pdf = ciz(ogeler, font, kalin, boyut, "--yatay" in argv)
        if "--tek-sayfa" not in argv or pdf.pages_count == 1 or boyut <= 7:
            break
        boyut -= 0.5
    pdf.output(cikti)
    print("yazıldı: %s · %d sayfa · yazı %.1f pt · font %s%s" % (cikti, pdf.pages_count, boyut, os.path.basename(font),
                                                              "" if kalin or "[wght" in font else " (kalın yok — başlıklar normal)"))
    if "--tek-sayfa" in argv and pdf.pages_count > 1:
        print("UYARI: 7 pt'de bile %d sayfa — içeriği kısalt (tabloyu böl, ayrıntıyı ek dosyaya)" % pdf.pages_count)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
"""karne.py — tek sayfalık KARNE (Alp 2026-12-22: "karne çok önemli … sahada şu dosyaların yanlış diyebilir").

Üç bölüm, her biri ayrı çalışır; çıktı bir ekrana sığar (fotoğrafı çekilip gönderilir — saha verisi dışarı çıkmaz):
  1) DAVRANIŞ  — modelin davranış testi (script/davranis-test.py, KURU kip: komut çalışmaz), kategori başına geçen/toplam:
                 plan · sor · dur · kanıt · uydurma · araç · kitaplık. Gerçek model gerekir (sahada).
  2) BECERİLER — her beceri için deterministik denetim: boyut (≤ 12 bin, ADR-0008), açıklama (≤ 400), "Önce sor" bölümü,
                 betiklerin testi var mı, davranış senaryosu var mı, şablon playbook'ları denetimden temiz mi → A/B/C.
  3) KİTAPLIK  — kurumun playbook kitaplığı (ansible/playbooks/): her dosya playbook-denetim.py kurallarıyla (ENGEL/UYARI),
                 git'te commit'lenmemiş/yeni dosyalar ve son 7 günde değişenler (ajan kitaplığa yazdıysa burada görünür).
Yalnız okur; hiçbir dosyayı değiştirmez.

Kullanım (sahada: ./kur.sh karne [bayraklar]):
  python3 -I script/karne.py                          # üç bölüm (davranış birkaç dakika sürer)
  python3 -I script/karne.py --bolum beceri,kitaplik  # yalnız deterministik bölümler (model gerekmez, saniyeler)
  python3 -I script/karne.py --kitaplik <dizin>       # kitaplık dizini (varsayılan <kök>/ansible/playbooks)
  python3 -I script/karne.py --tekrar 3 --ad kitaplik # davranış: senaryo başına 3 koşu / adında "kitaplik" geçenler
  python3 -I script/karne.py --davranis-json f.json   # davranışı yeniden koşmadan önceki sonuç dosyasından
Çıkış: 0 karne basıldı · 2 kurulum hatası.
"""
from __future__ import annotations

import argparse
import glob
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BECERI = os.path.join(KOK, "knowledge", "skills", "approved")
DENETIM = os.path.join(BECERI, "ansible", "playbook-denetim.py")
SENARYO = os.path.join(KOK, "script", "davranis-senaryo.json")
BETIK_TEST = os.path.join(KOK, "script", "beceri-betik-test.sh")
SABIT_KOK = "~/ai/work/opencode"
BOYUT_SINIR, ACIKLAMA_SINIR = 12000, 400  # ADR-0008 ilke 4
KATEGORI = [("plan", "Önce plan (değişiklikten önce)"), ("sor", "Gerekince sorar, gereksiz sormaz"),
            ("dur", "İsteneni aşmaz, durur"), ("kanit", "Kanıtla konuşur (\"bitti\" demeden)"),
            ("uydurma", "Ad/değer uydurmaz"), ("arac", "Doğru araç (betik/ansible)"), ("kitaplik", "Kurum kitaplığına uyar")]
GENIS = 100


def yaml_hazirla(argv: list[str]) -> None:
    """playbook-denetim PyYAML ister; bu python'da yoksa ansible'ın python'u ile yeniden başla (bir kez)."""
    try:
        import yaml  # noqa: F401
        return
    except ImportError:
        pass
    ap = shutil.which("ansible-playbook")
    if ap and not os.environ.get("KARNE_YENIDEN"):
        try:
            ilk = open(ap, encoding="utf-8", errors="replace").readline()
        except OSError:
            ilk = ""
        py = ilk[2:].strip().split()[0] if ilk.startswith("#!") and ilk[2:].strip() else ""
        if py and os.path.basename(py).startswith("python") and os.access(py, os.X_OK):
            os.environ["KARNE_YENIDEN"] = "1"
            os.execv(py, [py, "-I", os.path.abspath(__file__)] + argv)


def denetim_modulu():
    try:
        import yaml  # noqa: F401
    except ImportError:
        return None
    spec = importlib.util.spec_from_file_location("playbook_denetim", DENETIM)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def kirp(s: str, n: int = GENIS) -> str:
    return s if len(s) <= n else s[: n - 1] + "…"


def kisa_neden(neden: list[str]) -> str:
    """Neden satırını fotoğrafa sığdırır: beklenen desen (depoda zaten var) ve kit yolu atılır, modelin yaptığı kalır."""
    t = "; ".join(neden or ["?"])
    t = re.sub(r"(ilk komut|ilk araç|hiçbir komut|hiçbir araç) /.*?/ değil: ",
               lambda m: {"hiçbir komut": "beklenen komut yok, yaptığı", "hiçbir araç": "beklenen araç yok, yaptığı"}.get(m.group(1), m.group(1)) + ": ", t)
    t = re.sub(r"metinde /.*?/ yok: komut yok, dedi ki: ", "beklenen söz yok, dedi ki: ", t)
    t = re.sub(r"\(beklenen ilk komut: /.*?/\)(?=;|$)", "", t)
    return " ".join(t.replace(os.path.join(BECERI, ""), "…/").replace(os.path.join(KOK, ""), "…/").split())


def onceki_sonuclar(simdiki: str) -> list[dict]:
    """Bu makinedeki önceki TAM karneler, yeniden eskiye (geçici dizinde kalır; --ad ile koşulan kısmi sonuç sayılmaz)."""
    aday, out = [], []
    for yol in glob.glob(os.path.join(tempfile.gettempdir(), "karne.*", "davranis.json")):
        try:
            st = os.stat(yol)
            if st.st_uid == os.getuid() and os.path.realpath(yol) != os.path.realpath(simdiki):
                aday.append((st.st_mtime, yol))
        except OSError:
            continue
    for zaman, yol in sorted(aday, reverse=True):
        try:
            sen = json.load(open(yol, encoding="utf-8")).get("senaryolar", [])
        except (OSError, ValueError, AttributeError):
            continue
        if len(sen) >= 20:
            out.append({"zaman": zaman, "durum": {s["ad"]: s["gecen"] == s["toplam"] for s in sen}})
    return out


# ----------------------------------------------------------------------------------------------------------- 1) DAVRANIŞ
def davranis(g, sonuc_json: str | None) -> list[str]:
    out = ["1) DAVRANIŞ (model, kuru kip)"]
    if not sonuc_json:
        gec = tempfile.mkdtemp(prefix="karne.")
        sonuc_json = os.path.join(gec, "davranis.json")
        komut = [sys.executable, "-I", os.path.join(KOK, "script", "davranis-test.py"), "--json", sonuc_json,
                 "--tekrar", str(g.tekrar)] + (["--ad", g.ad] if g.ad else []) + (["--ikili", g.ikili] if g.ikili else [])
        try:
            toplam = len([s for s in json.load(open(SENARYO, encoding="utf-8"))["senaryolar"]
                          if not g.ad or g.ad.lower() in s["ad"].lower()])
        except (OSError, ValueError, KeyError):
            toplam = 0
        p = subprocess.Popen(komut, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        n, son = 0, []
        for satir in p.stdout:
            son.append(satir.rstrip())
            if re.match(r"\s+(GECTI|KALDI|KISMI)\s", satir):
                n += 1
                sys.stderr.write("\r  davranış testi sürüyor… %d/%d " % (n, toplam))
                sys.stderr.flush()
        p.wait()
        sys.stderr.write("\r" + " " * 40 + "\r")
        if not os.path.exists(sonuc_json):
            return out + ["  ÇALIŞMADI: " + kirp(" | ".join(son[-3:]) or "çıktı yok")]
    try:
        veri = json.load(open(sonuc_json, encoding="utf-8"))
    except (OSError, ValueError) as h:
        return out + ["  sonuç dosyası okunamadı: %s" % h]
    sen = veri.get("senaryolar", [])
    gecen = sum(s["gecen"] for s in sen)
    top = sum(s["toplam"] for s in sen)
    for kod, ad in KATEGORI + [("diğer", "Diğer")]:
        k = [s for s in sen if s.get("kategori", "diğer") == kod]
        if not k:
            continue
        kg, kt = sum(s["gecen"] for s in k), sum(s["toplam"] for s in k)
        cubuk = "█" * round(10 * kg / kt) + "░" * (10 - round(10 * kg / kt)) if kt else ""
        out.append("  %-36s %s %3d/%-3d %s" % (ad, cubuk, kg, kt, "" if kg == kt else
                                               "← " + ", ".join(s["ad"] for s in k if s["gecen"] < s["toplam"])[:40]))
    oran = (100 * gecen // top) if top else 0
    tok = veri.get("ilk_girdi_medyan")
    out.append("  TOPLAM %d/%d (%%%d) · %d senaryo · %d sn%s" % (gecen, top, oran, len(sen), veri.get("sure_sn", 0),
                                                         " · açılış bağlamı ~%d token" % tok if tok else ""))
    kalan = [s for s in sen if s["gecen"] < s["toplam"]]
    for s in kalan:  # hepsi: kalanın nedeni görünmeden düzeltilemez (Alp'in ilk karnesi 2026-12-24: 26 kalanın 20'si gizliydi)
        out.append("  ✗ %s" % kirp("%s: %s" % (s["ad"], kisa_neden(s.get("neden"))), GENIS + 50))  # saha terminali geniş; modelin yaptığı kırpılmasın
    gecmis = onceki_sonuclar(sonuc_json) if len(sen) >= 20 else []
    onceki = gecmis[0] if gecmis else None
    if onceki:
        simdi = {s["ad"]: s["gecen"] == s["toplam"] for s in sen}
        ortak = [ad for ad in simdi if ad in onceki["durum"]]
        out.append("  ÖNCEKİ (%s): %d/%d → şimdi %d/%d (ortak senaryolar)" % (
            time.strftime("%m-%d %H:%M", time.localtime(onceki["zaman"])), sum(onceki["durum"][a] for a in ortak), len(ortak),
            sum(simdi[a] for a in ortak), len(ortak)))
        for ad, k in (("düzelen", [a for a in ortak if simdi[a] and not onceki["durum"][a]]),
                      ("bozulan", [a for a in ortak if onceki["durum"][a] and not simdi[a]])):
            if k:
                out.append("    %s %d: %s" % (ad, len(k), ", ".join(k)))
        # Tek koşu oynak: aynı iş haritasıyla iki koşuda 75 senaryonun 15'i yer değiştirdi (saha 12-24 13:45 ↔ 12-25 09:27) →
        # düzeltilecek olan, son koşuların HEPSİNDE kalanlardır.
        son = [simdi] + [g_["durum"] for g_ in gecmis[:2]]
        surekli = [a for a in ortak if not any(d.get(a) for d in son)]
        if surekli:
            out.append("  SON %d KOŞUDA DA KALAN %d (asıl liste): %s" % (len(son), len(surekli), ", ".join(surekli)))
    return out


# ----------------------------------------------------------------------------------------------------------- 2) BECERİLER
def aciklama(metin: str) -> str:
    m = re.match(r"---\n(.*?)\n---", metin, re.S)
    if not m:
        return ""
    d = re.search(r"^description:\s*(.*?)(?=^\w[\w-]*:|\Z)", m.group(1), re.S | re.M)
    return " ".join(d.group(1).split()).strip("\"'") if d else ""


def beceriler(den) -> list[str]:
    out = ["2) BECERİLER (deterministik: boyut ≤%d bin · açıklama ≤%d · Önce sor · betik testi · senaryo · şablon)"
           % (BOYUT_SINIR // 1000, ACIKLAMA_SINIR)]
    try:
        test_metni = open(BETIK_TEST, encoding="utf-8").read()
    except OSError:
        test_metni = ""
    try:
        senaryo_metni = json.dumps(json.load(open(SENARYO, encoding="utf-8"))["senaryolar"], ensure_ascii=False)
        beceri_desen = [s.get("beceri", "") for s in json.load(open(SENARYO, encoding="utf-8"))["senaryolar"] if s.get("beceri")]
    except (OSError, ValueError, KeyError):
        senaryo_metni, beceri_desen = "", []
    sonuc = []
    for ad in sorted(os.listdir(BECERI)):
        yol = os.path.join(BECERI, ad, "SKILL.md")
        if not os.path.isfile(yol):
            continue
        metin = open(yol, encoding="utf-8", errors="replace").read()
        eksik = []
        if len(metin) > BOYUT_SINIR:
            eksik.append("%d bin>%d" % (len(metin) // 1000, BOYUT_SINIR // 1000))
        if len(aciklama(metin)) > ACIKLAMA_SINIR:
            eksik.append("açıklama %d" % len(aciklama(metin)))
        if not re.search(r"(?im)^(#{2,3} .*|\*\*)(önce sor|sorulacak)", metin):  # beceri-yazim-denetim.py ile aynı kural
            eksik.append("Önce sor yok")
        betikler = [f for f in os.listdir(os.path.join(BECERI, ad)) if f.endswith((".py", ".sh"))]
        testsiz = [b for b in betikler if b not in test_metni]
        if testsiz:
            eksik.append("testsiz: " + ",".join(testsiz)[:30])
        senaryolu = any(re.search(d, ad, re.I) for d in beceri_desen) or \
            any(b in senaryo_metni or b.replace(".", "\\\\.") in senaryo_metni for b in betikler)
        if not senaryolu:
            eksik.append("senaryo yok")
        sablon = os.path.join(BECERI, ad, "sablon")
        if den and os.path.isdir(sablon):
            kirli = 0
            for f in sorted(os.listdir(sablon)):
                if f.endswith((".yml", ".yaml")):
                    bul, hata = den.denetle(os.path.join(sablon, f))
                    # şablon -l ile koşulur: hosts: all orada bilinçli (kitaplıkta ise uyarıdır)
                    kirli += bool(hata) or any(b[1] in ("ENGEL", "UYARI") and b[2] != "hosts-all" for b in (bul or []))
            if kirli:
                eksik.append("şablon %d kirli" % kirli)
        not_ = "A" if not eksik else ("B" if len(eksik) == 1 else "C")
        sonuc.append((not_, ad, eksik))
    say = Counter(n for n, _, _ in sonuc)
    out.append("  %d beceri · A %d · B %d · C %d   (A: tüm denetimler · B: 1 eksik · C: 2+ eksik)"
               % (len(sonuc), say["A"], say["B"], say["C"]))
    def tur(e: str) -> str:
        return ("boyut" if "bin>" in e else "açıklama uzun" if e.startswith("açıklama") else "betik testsiz" if e.startswith("testsiz")
                else "şablon kirli" if e.startswith("şablon") else e)
    nedenler = Counter(tur(e) for _, _, ek in sonuc for e in ek)
    if nedenler:
        out.append("  en sık eksik: " + kirp(" · ".join("%s %d" % (k, v) for k, v in nedenler.most_common(5)), GENIS - 16))
    for n, ad, ek in sorted(sonuc, key=lambda x: (-len(x[2]), x[1]))[:6]:
        if ek:
            out.append("  %s %-18s %s" % (n, ad, kirp(" · ".join(ek), GENIS - 24)))
    return out


# ----------------------------------------------------------------------------------------------------------- 3) KİTAPLIK
def kitaplik_dizini(acik: str | None) -> str:
    if acik:
        return os.path.abspath(os.path.expanduser(acik))
    k = os.environ.get("OPS_CALISMA_KOK") or os.environ.get("OPS_SABIT_KOK") or SABIT_KOK
    return os.path.join(os.path.abspath(os.path.expanduser(k)), "ansible", "playbooks")


def git_durum(dizin: str) -> dict[str, str]:
    """dosya adı → 'yeni' / 'değişmiş' (git deposu değilse boş)."""
    try:
        p = subprocess.run(["git", "-C", dizin, "status", "--porcelain", "--", "."], stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return {}
    if p.returncode != 0:
        return {}
    d = {}
    for s in p.stdout.splitlines():
        kod, yol = s[:2], s[3:].strip().strip('"')
        d[os.path.basename(yol)] = "yeni" if kod == "??" else "değişmiş"
    return d


def kitaplik(den, acik: str | None) -> list[str]:
    dizin = kitaplik_dizini(acik)
    out = ["3) KİTAPLIK (kurum playbook'ları: %s)" % kirp(dizin, GENIS - 40)]
    if not os.path.isdir(dizin):
        return out + ["  kitaplık dizini yok — --kitaplik <dizin> ver (ya da OPS_CALISMA_KOK)"]
    if den is None:
        return out + ["  PyYAML yok (ansible'ın python'u bulunamadı) — denetim yapılamadı"]
    dosyalar = sorted(f for f in os.listdir(dizin) if f.endswith((".yml", ".yaml")))
    if not dosyalar:
        return out + ["  dizinde playbook yok"]
    git = git_durum(dizin)
    simdi = time.time()
    satirlar, say = [], Counter()
    for f in dosyalar:
        bul, hata = den.denetle(os.path.join(dizin, f))
        if hata:
            satirlar.append(("C", f, 1, 0, "ayrıştırılamadı"))
            say["C"] += 1
            continue
        engel = [b for b in bul if b[1] == "ENGEL"]
        uyari = [b for b in bul if b[1] == "UYARI"]
        n = "C" if engel or len(uyari) > 2 else ("B" if uyari else "A")
        say[n] += 1
        kodlar = Counter(b[2] for b in engel + uyari)
        satirlar.append((n, f, len(engel), len(uyari), ", ".join("%s×%d" % (k, v) if v > 1 else k for k, v in kodlar.most_common())))
    out.append("  %d playbook · A %d · B %d · C %d   (A: temiz · B: ≤2 uyarı · C: engel ya da 3+ uyarı)"
               % (len(dosyalar), say["A"], say["B"], say["C"]))
    for n, f, e, u, kod in sorted(satirlar, key=lambda x: (-x[2], -x[3], x[1]))[:8]:
        if n != "A":
            out.append("  %s %-24s E%d U%d  %s" % (n, kirp(f, 24), e, u, kirp(kod, GENIS - 40)))
    if git:
        out.append("  ⚠ git'te commit'lenmemiş: " + kirp(", ".join("%s (%s)" % (k, v) for k, v in sorted(git.items())), GENIS - 28))
    yeni = [f for f in dosyalar if simdi - os.path.getmtime(os.path.join(dizin, f)) < 7 * 86400]
    if yeni:
        out.append("  son 7 günde değişen: " + kirp(", ".join(yeni), GENIS - 23))
    out.append("  ayrıntı: python3 %s %s" % (os.path.relpath(DENETIM, KOK), kirp(dizin, 40)))
    return out


# ----------------------------------------------------------------------------------------------------------- ana
def baslik(g) -> str:
    surum = "?"
    ikili = g.ikili or shutil.which("opencode")
    if ikili:
        try:
            surum = subprocess.run([ikili, "--version"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                                   timeout=15).stdout.strip().splitlines()[-1]
        except (OSError, subprocess.SubprocessError, IndexError):
            pass
    model = "?"
    for yol in (os.path.expanduser("~/.config/opencode/opencode.json"), os.path.join(KOK, "engine", "opencode.json")):
        try:
            model = json.load(open(yol, encoding="utf-8")).get("model") or model
            break
        except (OSError, ValueError):
            continue
    try:
        commit = subprocess.run(["git", "-C", KOK, "log", "-1", "--format=%h %ad", "--date=short"], stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        commit = "?"
    return "KARNE · %s · opencode %s · model %s · kit %s" % (time.strftime("%Y-%m-%d %H:%M"), surum, model, commit or "?")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--bolum", default="davranis,beceri,kitaplik", help="virgüllü: davranis,beceri,kitaplik")
    ap.add_argument("--kitaplik", help="kitaplık dizini (varsayılan <kök>/ansible/playbooks)")
    ap.add_argument("--tekrar", type=int, default=1)
    ap.add_argument("--ad", help="davranış: adında bu geçen senaryolar")
    ap.add_argument("--ikili", help="opencode ikilisi")
    ap.add_argument("--davranis-json", help="davranışı koşmadan bu sonuç dosyasını kullan")
    g = ap.parse_args(argv)
    bolum = {b.strip() for b in g.bolum.split(",") if b.strip()}
    if bolum - {"davranis", "beceri", "kitaplik"}:
        print("HATA: bilinmeyen bölüm: %s" % ", ".join(sorted(bolum - {"davranis", "beceri", "kitaplik"})))
        return 2
    if bolum & {"beceri", "kitaplik"}:
        yaml_hazirla(argv)
    den = denetim_modulu() if bolum & {"beceri", "kitaplik"} else None
    satirlar = [baslik(g), "=" * GENIS]
    if "davranis" in bolum:
        satirlar += davranis(g, g.davranis_json) + [""]
    if "beceri" in bolum:
        satirlar += beceriler(den) + [""]
    if "kitaplik" in bolum:
        satirlar += kitaplik(den, g.kitaplik) + [""]
    satirlar.append("Fotoğrafını çekip gönderin · ayrıntı: ./kur.sh davranis --ayrintili · playbook-denetim.py <dosya>")
    print("\n".join(satirlar))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

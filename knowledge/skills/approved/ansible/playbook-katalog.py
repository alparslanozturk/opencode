#!/usr/bin/env python3
# playbook-katalog.py — kurumun playbook kitaplığını (ansible/playbooks/) tek tabloda gösterir; yalnız okur.
# Alp (2026-12-01): "elimizde bir playbook listesi var … oraya bakıp adam ne yapmaya çalışıyor (IPA'ya kaydettirecek, subs yapacak)
# anlayıp o playbook'u kullanabilir … güncel hep kitaplıkta duracak; kopyaladıysan bir dahaki sefere değişiklik var mı kontrol etmen lazım."
# Kitaplık esastır: işi görüyorsa YERİNDE koşulur (işin hosts.ini'si ile); kopya/yeni yazılan tek kullanımlıktır (--fark ile karşılaştır).
#
#   playbook-katalog.py                         kitaplığın tamamı: dosya · ne yapar · hosts · görev · dışarıdan değişken
#   playbook-katalog.py --ara ipa ntp           dosya adı / play adı / görev adlarında arar (büyük-küçük harf, Türkçe i/ı duyarsız)
#   playbook-katalog.py --envanter dn/31234/hosts.ini [--ara …]   her playbook'un hosts: deseni bu envanterde neye denk gelir
#   playbook-katalog.py --fark dn/31234/04-subs.yaml              iş dizinindeki kopya ↔ kitaplıktaki güncel (unified diff)
#   --dizin <yol>                               kitaplık dizini (varsayılan <kök>/ansible/playbooks; kök: OPS_CALISMA_KOK ya da ~/ai/work/opencode)
import difflib
import fnmatch
import os
import re
import sys

SABIT_KOK = "~/ai/work/opencode"
KULLANIM = """kullanım:
  playbook-katalog.py [--ara <sözcük>…] [--envanter <iş>/hosts.ini] [--dizin <kitaplık>]
  playbook-katalog.py --fark <iş dizinindeki kopya.yaml> [--dizin <kitaplık>]"""

# Ansible'ın kendi değişkenleri ve Jinja sözcükleri — "dışarıdan gelen değişken" sayılmaz
YERLESIK = {
    "item", "omit", "true", "false", "none", "true", "hostvars", "groups", "group_names", "inventory_hostname",
    "inventory_hostname_short", "play_hosts", "ansible_play_hosts", "ansible_play_batch", "playbook_dir", "role_path",
    "inventory_dir", "inventory_file", "lookup", "query", "q", "range", "loop", "not", "and", "or", "in", "is", "if", "else",
    "environment", "vars", "now", "undef",
}


def kok():
    o = os.environ.get("OPS_CALISMA_KOK")
    if o:
        return os.path.abspath(os.path.expanduser(o))
    s = os.path.abspath(os.path.expanduser(os.environ.get("OPS_SABIT_KOK") or SABIT_KOK))
    return s if os.path.isdir(s) else os.getcwd()


def kucuk(s):
    return s.replace("İ", "i").replace("I", "ı").lower().replace("ı", "i")


def oku(yol):
    with open(yol, encoding="utf-8", errors="replace") as f:
        return f.read()


def coz(yol):
    """Tek playbook dosyasından katalog satırı (YAML kütüphanesi gerekmez — satır düzeyinde, kaba ama kaynağa sadık)."""
    m = oku(yol)
    satirlar = m.splitlines()
    play = ""
    hosts = []
    gorev = []
    tanimli = set()
    sorar = []
    dosyalar = []
    blok = None  # vars / vars_prompt / vars_files
    blok_girinti = 0
    for s in satirlar:
        if not s.strip() or s.lstrip().startswith("#"):
            continue
        g = len(s) - len(s.lstrip(" "))
        t = s.strip()
        if blok and (g < blok_girinti or (g == blok_girinti and not t.startswith("- "))):
            blok = None
        mh = re.match(r"^-?\s*hosts:\s*(.+?)\s*$", t)
        if mh and g <= 2:
            hosts.append(mh.group(1).strip("'\""))
            continue
        mn = re.match(r"^-?\s*name:\s*(.+?)\s*$", t)
        if mn and (g == 0 or (g == 2 and not t.startswith("-") and not gorev and blok is None)):
            if not play:
                play = mn.group(1).strip("'\"")
            continue
        mb = re.match(r"^(vars|vars_prompt|vars_files):\s*$", t)
        if mb:
            blok, blok_girinti = mb.group(1), g
            continue
        if blok == "vars":
            mk = re.match(r"^([A-Za-z_][A-Za-z0-9_]*):", t)
            if mk and g > blok_girinti:
                tanimli.add(mk.group(1))
                continue
        if blok == "vars_prompt":
            mk = re.match(r"^-?\s*name:\s*['\"]?([A-Za-z_][A-Za-z0-9_]*)", t)
            if mk:
                sorar.append(mk.group(1))
                tanimli.add(mk.group(1))
                continue
        if blok == "vars_files":
            mk = re.match(r"^-\s*(.+?)\s*$", t)
            if mk:
                dosyalar.append(mk.group(1).strip("'\""))
                continue
        mt = re.match(r"^-\s+name:\s*(.+?)\s*$", t)
        if mt:
            gorev.append(mt.group(1).strip("'\""))
        for r in re.finditer(r"^(?:-\s+)?(?:register|loop_var):\s*([A-Za-z_][A-Za-z0-9_]*)", t):
            tanimli.add(r.group(1))
        ms = re.match(r"^([A-Za-z_][A-Za-z0-9_]*):", t)
        if ms and g >= 6 and _set_fact_icinde(satirlar, s):
            tanimli.add(ms.group(1))
    kullanilan = []
    for jm in re.finditer(r"\{\{-?\s*([A-Za-z_][A-Za-z0-9_]*)", m):
        kullanilan.append(jm.group(1))
    for jm in re.finditer(r"^\s*(?:when|until|that|failed_when|changed_when):\s*(?:-\s*)?([A-Za-z_][A-Za-z0-9_]*)", m, re.M):
        kullanilan.append(jm.group(1))
    disari = []
    for v in kullanilan:
        if v in tanimli or v in YERLESIK or v.startswith("ansible_") or v in disari:
            continue
        disari.append(v)
    return {
        "dosya": os.path.basename(yol), "play": play, "hosts": hosts, "gorev": gorev, "disari": disari,
        "sorar": sorar, "vars_files": dosyalar,
    }


def _set_fact_icinde(satirlar, hedef):
    i = satirlar.index(hedef)
    g = len(hedef) - len(hedef.lstrip(" "))
    for j in range(i - 1, -1, -1):
        s = satirlar[j]
        if not s.strip():
            continue
        gj = len(s) - len(s.lstrip(" "))
        if gj < g:
            return bool(re.match(r"^\s*(?:-\s+)?(?:ansible\.builtin\.)?set_fact:\s*$", s))
    return False


def envanter(yol):
    """INI: grup → host listesi (children özyinelemeli). Ana envanterle aynı kurallar değil, yalnız hosts: eşleşmesi için."""
    gruplar, cocuk, hepsi = {}, {}, []
    grup, tur = "ungrouped", "host"
    for s in oku(yol).splitlines():
        t = s.split("#", 1)[0].split(";", 1)[0].strip() if not s.strip().startswith("[") else s.strip()
        if not t:
            continue
        mg = re.match(r"^\[([^\]:]+)(?::(\w+))?\]$", t)
        if mg:
            grup, tur = mg.group(1), (mg.group(2) or "host")
            gruplar.setdefault(grup, [])
            continue
        ad = t.split()[0]
        if tur == "host":
            gruplar.setdefault(grup, []).append(ad)
            if ad not in hepsi:
                hepsi.append(ad)
        elif tur == "children":
            cocuk.setdefault(grup, []).append(ad)

    def uyeler(g, gorulen=()):
        if g in gorulen:
            return []
        out = list(gruplar.get(g, []))
        for c in cocuk.get(g, []):
            out += uyeler(c, gorulen + (g,))
        return out

    return {g: sorted(set(uyeler(g))) for g in set(gruplar) | set(cocuk)}, hepsi


def eslesme(desen, gruplar, hepsi):
    if "{{" in desen:
        return None, "değişkenli (-e ile verilir) — --list-hosts ile gör"
    sec = set()
    for p in re.split(r"[,:]", desen):
        p = p.strip()
        if not p:
            continue
        cikar = p.startswith("!")
        kesisim = p.startswith("&")
        p = p.lstrip("!&")
        if p in ("all", "*"):
            u = set(hepsi)
        elif p in gruplar:
            u = set(gruplar[p])
        else:
            u = {h for h in hepsi if fnmatch.fnmatch(h, p)} | {h for g in gruplar if fnmatch.fnmatch(g, p) for h in gruplar[g]}
        if cikar:
            sec -= u
        elif kesisim:
            sec &= u
        else:
            sec |= u
    return sorted(sec), ""


def kitaplik(dizin):
    if not os.path.isdir(dizin):
        sys.exit("kitaplık dizini yok: %s (--dizin ile ver ya da çalışma kökünü OPS_CALISMA_KOK ile)" % dizin)
    return sorted(os.path.join(dizin, f) for f in os.listdir(dizin) if re.search(r"\.ya?ml$", f) and os.path.isfile(os.path.join(dizin, f)))


def kisalt(s, n):
    return s if len(s) <= n else s[: n - 1] + "…"


def main(argv):
    if "-h" in argv or "--help" in argv:
        print(KULLANIM)
        return 0
    dizin = os.path.join(kok(), "ansible", "playbooks")
    ara, inv, fark = [], None, None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--dizin":
            dizin = os.path.expanduser(argv[i + 1]); i += 2; continue
        if a == "--envanter":
            inv = argv[i + 1]; i += 2; continue
        if a == "--fark":
            fark = argv[i + 1]; i += 2; continue
        if a == "--ara":
            i += 1
            while i < len(argv) and not argv[i].startswith("--"):
                ara.append(kucuk(argv[i])); i += 1
            continue
        sys.exit("bilinmeyen argüman: %s\n%s" % (a, KULLANIM))

    if fark:
        if not os.path.isfile(fark):
            sys.exit("kopya dosyası yok: %s" % fark)
        ad = os.path.basename(fark)
        yalin = re.sub(r"^\d+-", "", ad)
        aday = [k for k in kitaplik(dizin) if os.path.basename(k) == ad] or \
               [k for k in kitaplik(dizin) if re.sub(r"^\d+-", "", os.path.basename(k)) == yalin]
        if not aday:
            print("KİTAPLIKTA KARŞILIĞI YOK: %s — iş için yazılmış (tek kullanımlık); kitaplığa almak kullanıcının kararı" % ad)
            return 0
        k = aday[0]
        fl = list(difflib.unified_diff(oku(k).splitlines(), oku(fark).splitlines(), "kitaplık/" + os.path.basename(k), "kopya/" + ad, lineterm=""))
        if not fl:
            print("AYNI: %s = %s (kopya güncel)" % (fark, k))
        else:
            print("FARKLI: kopya ↔ kitaplık (%s) — kitaplık güncel olandır; kopyayı yeniden kullanmadan önce farkı kullanıcıya göster" % k)
            print("\n".join(fl))
        return 0

    gruplar, hepsi = ({}, [])
    if inv:
        if not os.path.isfile(inv):
            sys.exit("envanter yok: %s (önce is-envanter.py)" % inv)
        gruplar, hepsi = envanter(inv)

    satir = []
    for yol in kitaplik(dizin):
        try:
            c = coz(yol)
        except (OSError, ValueError, UnicodeError) as e:
            satir.append({"dosya": os.path.basename(yol), "hata": str(e)})
            continue
        if ara:
            metin = kucuk(" ".join([c["dosya"], c["play"]] + c["gorev"]))
            if not all(w in metin for w in ara):
                continue
        satir.append(c)

    print("KİTAPLIK %s · %d playbook%s" % (dizin, len(satir), (" · arama: " + " ".join(ara)) if ara else ""))
    if inv:
        print("ENVANTER %s · %d host · gruplar: %s" % (inv, len(hepsi), ", ".join(sorted(g for g in gruplar if gruplar[g])) or "—"))
    print("%-32s  %-38s  %-22s  %5s  %s" % ("DOSYA", "NE YAPAR (play adı)", "HOSTS", "GÖREV", "DIŞARIDAN DEĞİŞKEN"))
    for c in satir:
        if "hata" in c:
            print("%-32s  OKUNAMADI: %s" % (c["dosya"], c["hata"]))
            continue
        d = ", ".join(c["disari"]) or "—"
        if c["sorar"]:
            d += "  · SORAR: " + ", ".join(c["sorar"])
        if c["vars_files"]:
            d += "  · vars_files: " + ", ".join(c["vars_files"])
        print("%-32s  %-38s  %-22s  %5d  %s" % (kisalt(c["dosya"], 32), kisalt(c["play"] or "—", 38),
                                               kisalt(",".join(c["hosts"]) or "—", 22), len(c["gorev"]), d))
        if inv:
            for h in c["hosts"] or ["?"]:
                hs, neden = eslesme(h, gruplar, hepsi) if h != "?" else (None, "hosts: yok")
                if hs is None:
                    print("    ↳ hosts '%s': %s" % (h, neden))
                elif hs:
                    print("    ↳ hosts '%s' bu envanterde → %d host: %s" % (h, len(hs), kisalt(" ".join(hs), 90)))
                else:
                    print("    ↳ hosts '%s' bu envanterde → 0 host — grup yok: is-envanter.py <etiket> <sunucu> --ad %s (ya da hosts: all olan playbook)" % (h, h))
    print()
    print("Kullan: kitaplıktaki YERİNDE — ansible-playbook -i <iş>/hosts.ini %s/<dosya> [-l <sunucu>] --list-hosts → hedefi göster → \"yap\" → aynı komut --list-hosts'suz." % dizin)
    print("Değişken: -e ile ver (kitaplık dosyasına yazma). Kopya/yeni playbook tek kullanımlık; yeniden kullanmadan önce --fark.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

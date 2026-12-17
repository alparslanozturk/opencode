#!/usr/bin/env python3
# idm-port.py — IdM istemcisinin (SSSD) ulaşması gereken uçları KEŞFEDER, port denemesini erisim-kural.py'ye kural dosyası olarak
# verir ve güvenlik onayı / FW talebi için "kaynak · hedef · port" tablosunu GERÇEK ÇIKTIDAN basar.
# Neden (Alp, 2026-12-17): istemci sunucularda "User not known" — bir kısmı FW kuralı eksikliği. Hangi IdM sunucusuna, hangi AD DC'ye,
# hangi porttan erişmesi gerektiği elle yazılınca eksik/yanlış oluyor; liste sunucunun kendi SSSD/IPA ayarından ve DNS'ten çıkar.
#
# Gereken uçlar (kaynak: Red Hat RHEL 10 "Port requirements for IdM" — istemcide GİDEN yön; "Ports required for communication
# between IdM and AD" istemci tablosu; KB 357673):
#   IdM sunucuları : 80/tcp 443/tcp (HTTP/HTTPS) · 389/tcp 636/tcp (LDAP/LDAPS) · 88/tcp+udp (Kerberos) · 464/tcp+udp (kpasswd)
#   AD DC'leri     : 88/tcp+udp (trust'ta AD kullanıcısının Kerberos kimlik doğrulaması — istemci AD DC'ye doğrudan gider)
#   DNS sunucuları : 53/tcp+udp (SRV keşfi, ad çözme; RH tablosunda DNS "isteğe bağlı" — burada çözücü /etc/resolv.conf'tan)
# UDP bash /dev/tcp ile ölçülemez: tabloda "UDP — ölçülmedi" yazar, talebe TCP ikiziyle birlikte girer. NTP (123/udp) kapsam dışı.
#
# kullanım (üç adım, hepsi salt-okunur):
#   idm-port.py kesif <istemci-deseni> -i <hosts.ini> [--ad <ad-alanı>]… [--dizin isler/cikti/idm/kesif]   → ansible komutunu basar
#   idm-port.py kurallar [--dizin isler/cikti/idm/kesif] [--cikti isler/cikti/idm/kurallar.txt]           → erisim-kural.py kural dosyası
#   (erisim-kural.py komut/ozet <kurallar> -i <hosts.ini> --dizin isler/cikti/idm/kural)                     → TCP denemesi
#   idm-port.py talep [--dizin isler/cikti/idm/kesif] [--sonuc isler/cikti/idm/kural] [--hepsi]           → kaynak·hedef·port tablosu
# Çıkış: 0 eksik yok · 1 açık olmayan/ölçülemeyen var · 2 kullanım/okuma hatası.
import json
import os
import re
import shlex
import sys

UCLAR = {  # rol → [(port, proto, amaç)]
    "idm": [("80", "tcp", "HTTP (OCSP/CRL, ipa)"), ("443", "tcp", "HTTPS (ipa API, certmonger)"),
            ("389", "tcp", "LDAP (SSSD kimlik)"), ("636", "tcp", "LDAPS"),
            ("88", "tcp", "Kerberos"), ("88", "udp", "Kerberos"), ("464", "tcp", "kpasswd"), ("464", "udp", "kpasswd")],
    "ad": [("88", "tcp", "Kerberos (AD kullanıcısı, trust)"), ("88", "udp", "Kerberos (AD kullanıcısı, trust)")],
    "dns": [("53", "tcp", "DNS"), ("53", "udp", "DNS")],
}
KURAL_ON = {"idm": "i", "ad": "a", "dns": "d"}
VARSAYILAN_KESIF = "isler/cikti/idm/kesif"
VARSAYILAN_SONUC = "isler/cikti/idm/kural"
AD_DESEN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.-]*$")

# getent anahtarsız kalırsa tüm /etc/hosts'u sayar → hiç çözülmeyen yok.invalid anahtarı hep verilir (RFC 6761 .invalid)
# döngü yok, değişken ataması yok: kilit uzakta salt-okunur tanısın (sed -n, getent, sssctl domain-status/list)
IDM_ALAN = "$(sed -n 's/^domain *= *//p' /etc/ipa/default.conf)"
STREAM = r"sed -n 's/^\([0-9.]*\)  *STREAM *\(.*\)$/{on} \1 \2/p'"


def kesif_betigi(adlar):
    p = [
        'echo "KAYNAK $(hostname -f) $(hostname -I | cut -d" " -f1)"',
        'echo "IDM %s"' % IDM_ALAN,
        "grep -hE '^[[:space:]]*(ipa_server|ipa_backup_server)[[:space:]]*=' /etc/sssd/sssd.conf /etc/sssd/conf.d/*.conf 2>/dev/null"
        " | sed 's/^/SSSD /'",
        "sed -n 's/^server *= */IPASRV /p' /etc/ipa/default.conf",
        "sssctl domain-list 2>/dev/null | sed 's/^/DOMAIN /'",
        "sssctl domain-status \"%s\" -r 2>&1 | sed 's/^/DURUM /'" % IDM_ALAN,
        "getent ahostsv4 yok.invalid $(sssctl domain-status \"%s\" -r 2>/dev/null | sed -n 's/^- //p') $(sed -n 's/^server *= *//p' "
        "/etc/ipa/default.conf) | %s" % (IDM_ALAN, STREAM.format(on="IDMIP")),
        "sed -n 's/^nameserver */DNS /p' /etc/resolv.conf",
    ]
    for ad in adlar:
        p.append("sssctl domain-status %s -r 2>&1 | sed 's/^/ADDURUM %s /'" % (ad, ad))
        p.append("getent ahostsv4 %s | %s" % (ad, STREAM.format(on="ADIP " + ad)))
    return "; ".join(p)


def tree_oku(dizin):
    # ansible -t çıktısı: dosya adı = envanter adı, içerik JSON (stdout / unreachable)
    out = {}
    if not os.path.isdir(dizin):
        return out
    for h in sorted(os.listdir(dizin)):
        try:
            out[h] = json.load(open(os.path.join(dizin, h), encoding="utf-8"))
        except (ValueError, OSError):
            out[h] = None
    return out


def kesif_coz(veri):
    k = {"kaynak_ad": "", "kaynak_ip": "", "idm": "", "domainler": [], "durum": [], "sunucu_ad": [],
         "idm_ip": [], "ad_ip": {}, "ad_durum": {}, "dns": []}
    son_ad = {}
    for s in (veri.get("stdout") or "").splitlines():
        p = s.split()
        if not p:
            continue
        t = p[0]
        if t == "KAYNAK" and len(p) >= 3:
            k["kaynak_ad"], k["kaynak_ip"] = p[1], p[2]
        elif t == "IDM" and len(p) >= 2:
            k["idm"] = p[1]
        elif t == "DOMAIN" and len(p) >= 2:
            k["domainler"].append(p[1])
        elif t == "DURUM":
            k["durum"].append(" ".join(p[1:]))
            if len(p) >= 3 and p[1] == "-":
                k["sunucu_ad"].append(p[2])
        elif t in ("SSSD", "IPASRV"):
            deger = s.split("=", 1)[1] if "=" in s else " ".join(p[1:])
            for x in re.split(r"[,\s]+", deger):
                if x and x != "_srv_":
                    k["sunucu_ad"].append(x)
        elif t == "IDMIP" and len(p) >= 2:
            ad = p[2] if len(p) >= 3 else son_ad.get("idm", "")
            son_ad["idm"] = ad
            if (p[1], ad) not in k["idm_ip"]:
                k["idm_ip"].append((p[1], ad))
        elif t == "ADIP" and len(p) >= 3:
            k["ad_ip"].setdefault(p[1], [])
            if p[2] not in k["ad_ip"][p[1]]:
                k["ad_ip"][p[1]].append(p[2])
        elif t == "ADDURUM" and len(p) >= 3:
            k["ad_durum"].setdefault(p[1], []).append(" ".join(p[2:]))
        elif t == "DNS" and len(p) >= 2 and p[1] not in k["dns"]:
            k["dns"].append(p[1])
    # aynı IP birden çok adla (ipa_server + default.conf) gelirse tek satır; ad boşsa sonradan gelen ad
    tek = {}
    for ip, ad in k["idm_ip"]:
        if ip not in tek or not tek[ip]:
            tek[ip] = ad
    k["idm_ip"] = sorted(tek.items())
    return k


def kesif_hepsi(dizin):
    out, hata = {}, []
    for h, v in tree_oku(dizin).items():
        if v is None:
            hata.append("%s: çıktı okunamadı" % h)
        elif v.get("unreachable"):
            hata.append("%s: erişilemedi — %s" % (h, ((v.get("msg") or "").strip().splitlines() or ["?"])[-1][:70]))
        else:
            k = kesif_coz(v)
            if k["idm"]:
                out[h] = k
            else:
                hata.append("%s: /etc/ipa/default.conf'ta domain yok — IdM istemcisi değil ya da çıkarılmış (sssd.conf.deleted? §3c)" % h)
    return out, hata


def eksik_ad(k):
    # sssd'nin bildiği trust alanları (IdM alanı dışındakiler) için AD DC listesi alınmadıysa
    return [d for d in k["domainler"] if d != k["idm"] and d not in k["ad_ip"]]


def hedefler(k):
    out = []  # (rol, ip, etiket)
    for ip, ad in k["idm_ip"]:
        out.append(("idm", ip, ad or "IdM sunucusu"))
    for alan, ipler in sorted(k["ad_ip"].items()):
        for ip in ipler:
            out.append(("ad", ip, "AD DC (%s)" % alan))
    for ip in k["dns"]:
        out.append(("dns", ip, "DNS çözücü"))
    return out


def kurallar(dizin, cikti):
    veri, hata = kesif_hepsi(dizin)
    for x in hata:
        print("UYARI " + x)
    if not veri:
        print("kesif çıktısı yok: %s — önce 'idm-port.py kesif' komutunu çalıştır" % dizin)
        return 2
    satir, eksik = [], set()
    for n, (h, k) in enumerate(sorted(veri.items()), 1):
        hd = hedefler(k)
        for rol in ("idm", "ad", "dns"):
            ipler = [ip for r, ip, _ in hd if r == rol]
            portlar = sorted({pt for pt, pr, _ in UCLAR[rol] if pr == "tcp"}, key=int)
            if ipler:
                satir.append("%s%d %s %s %s" % (KURAL_ON[rol], n, h, ",".join(ipler), ",".join(portlar)))
        if not k["idm_ip"]:
            print("UYARI %s: IdM sunucusu bulunamadı (sssctl domain-status -r boş, ipa_server ad çözülmedi)" % h)
        eksik.update(eksik_ad(k))
    os.makedirs(os.path.dirname(cikti) or ".", exist_ok=True)
    with open(cikti, "w", encoding="utf-8") as f:
        f.write("# idm-port.py kurallar — kaynak: %s (sunucunun kendi SSSD/IPA ayarı + DNS); yalnız TCP (UDP ölçülemez)\n" % dizin)
        f.write("\n".join(satir) + "\n")
    print("yazıldı: %s (%d kural)" % (cikti, len(satir)))
    if eksik:
        print("UYARI trust alanı var ama AD DC listesi yok: %s — kesif'i '--ad %s' ile yeniden çalıştır"
              % (", ".join(sorted(eksik)), " --ad ".join(sorted(eksik))))
    ek = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "filo-kontrol", "erisim-kural.py"))
    print("sonraki: python3 %s komut %s -i <hosts.ini> --dizin %s" % (ek, cikti, VARSAYILAN_SONUC))
    return 0


ETIKET = {"ACIK": "AÇIK", "RED": "RED (port dinlemiyor)", "ZAMAN_ASIMI": "ZAMAN AŞIMI", "DNS_YOK": "DNS YOK"}


def sonuc_oku(sonuc_dizin):
    # erisim-kural.py tree'si: <sonuc>/<kural>/<host> — stdout satırları "K <hedef> <port> <SONUÇ>"
    out = {}
    if not os.path.isdir(sonuc_dizin):
        return out
    for kural in os.listdir(sonuc_dizin):
        for h, v in tree_oku(os.path.join(sonuc_dizin, kural)).items():
            if not v:
                continue
            if v.get("unreachable"):
                out[(h, "*", "*")] = "KAYNAĞA ERİŞİLEMEDİ"
                continue
            for s in (v.get("stdout") or "").splitlines():
                p = s.split(None, 4)
                if len(p) >= 4 and p[0] == "K":
                    out[(h, p[1], p[2])] = ETIKET.get(p[3], "HATA " + (p[4] if len(p) > 4 else p[3]))
    return out


def talep(dizin, sonuc_dizin, hepsi):
    veri, hata = kesif_hepsi(dizin)
    for x in hata:
        print("UYARI " + x)
    if not veri:
        print("kesif çıktısı yok: %s" % dizin)
        return 2
    sonuc = sonuc_oku(sonuc_dizin)
    if not sonuc:
        print("UYARI deneme sonucu yok (%s) — tablo yalnız gereken uçları gösterir, durum 'ölçülmedi'" % sonuc_dizin)
    satirlar, sinif, grup = [], {"talep": 0, "olcum": 0, "diger": 0}, {}
    for h, k in sorted(veri.items()):
        for rol, ip, etiket in hedefler(k):
            tcp = {pt: sonuc.get((h, ip, pt)) or sonuc.get((h, "*", "*")) for pt, pr, _ in UCLAR[rol] if pr == "tcp"}
            for pt, pr, amac in UCLAR[rol]:
                ikiz = tcp.get(pt)
                if pr == "tcp":
                    d = ikiz or "ölçülmedi"
                    c = None if d == "AÇIK" else "talep" if d == "ZAMAN AŞIMI" else "olcum" if d == "ölçülmedi" else "diger"
                else:  # UDP ölçülemez: TCP ikizinin sınıfını izler (FW talebinde ikisi birlikte yazılır)
                    d = "UDP — ölçülmedi" + ("" if ikiz == "AÇIK" else " (TCP: %s)" % (ikiz or "ölçülmedi"))
                    c = None if ikiz == "AÇIK" else "talep" if ikiz == "ZAMAN AŞIMI" else "olcum" if not ikiz else "diger"
                if c:
                    sinif[c] += 1
                if c == "talep":
                    grup.setdefault((k["kaynak_ip"] or h, ip, etiket), []).append("%s/%s" % (pt, pr))
                if hepsi or c:
                    satirlar.append((k["kaynak_ip"] or h, h, ip, etiket, "%s/%s" % (pt, pr), amac, d))
    print("== IdM istemcisi erişim tablosu — kesif: %s · deneme: %s" % (dizin, sonuc_dizin))
    print("   kaynak: Red Hat 'Port requirements for IdM' (istemci giden) + 'Ports required for communication between IdM and AD'")
    print("%-15s %-22s %-15s %-28s %-8s %-32s %s" % ("kaynak IP", "kaynak", "hedef IP", "hedef", "port", "amaç", "durum"))
    for x in satirlar:
        print("%-15s %-22s %-15s %-28s %-8s %-32s %s" % x)
    for h, k in sorted(veri.items()):
        if eksik_ad(k):
            print("UYARI %s: trust alanı %s için AD DC listesi yok — tablo eksik (kesif --ad)" % (h, ", ".join(eksik_ad(k))))
    if grup:
        print("\n== FW talebi (güvenlik onayı) — kaynak · hedef · port; yalnız ZAMAN AŞIMI olanlar ve UDP ikizleri")
        print("%-15s %-15s %-28s %s" % ("kaynak", "hedef", "hedef adı", "port"))
        for (kip, hip, et), pl in sorted(grup.items()):
            print("%-15s %-15s %-28s %s" % (kip, hip, et, ", ".join(pl)))
    print("\n== talep: %d · önce ölç (deneme sonucu yok): %d · FW dışı (RED = servis dinlemiyor, DNS YOK, kaynağa erişilemedi): %d"
          % (sinif["talep"], sinif["olcum"], sinif["diger"]))
    if not any(sinif.values()):
        print("   eksik yok — tüm TCP uçları açık; UDP ölçülmedi (TCP ikizi açık)")
    return 1 if any(sinif.values()) else 0


def main(argv):
    if not argv or argv[0] not in ("kesif", "kurallar", "talep"):
        print(open(__file__, encoding="utf-8").read().split("\nimport")[0])
        return 2
    mod, kalan = argv[0], argv[1:]
    secim = {"-i": None, "--dizin": VARSAYILAN_KESIF, "--cikti": "isler/cikti/idm/kurallar.txt", "--sonuc": VARSAYILAN_SONUC}
    adlar, konum, hepsi = [], [], False
    i = 0
    while i < len(kalan):
        a = kalan[i]
        if a == "--hepsi":
            hepsi = True
            i += 1
        elif a == "--ad" and i + 1 < len(kalan):
            if not AD_DESEN.match(kalan[i + 1]):
                print("geçersiz alan adı: %s" % kalan[i + 1])
                return 2
            adlar.append(kalan[i + 1])
            i += 2
        elif a in secim and i + 1 < len(kalan):
            secim[a] = kalan[i + 1]
            i += 2
        elif not a.startswith("-"):
            konum.append(a)
            i += 1
        else:
            print("bilinmeyen argüman: %s" % a)
            return 2
    if mod == "kesif":
        if len(konum) != 1 or not secim["-i"]:
            print("kullanım: idm-port.py kesif <istemci-deseni> -i <hosts.ini> [--ad <ad-alanı>]… [--dizin %s]" % VARSAYILAN_KESIF)
            return 2
        print("# salt-okunur: SSSD/IPA ayarı, sssctl domain-status -r, getent, resolv.conf — hiçbir şey değişmez")
        print("ansible %s -i %s -m shell -a %s -f 20 -T 10 --task-timeout 60 -t %s" % (
            shlex.quote(konum[0]), shlex.quote(secim["-i"]), shlex.quote(kesif_betigi(adlar)), shlex.quote(secim["--dizin"])))
        print("python3 %s kurallar --dizin %s" % (shlex.quote(os.path.abspath(__file__)), shlex.quote(secim["--dizin"])))
        return 0
    if mod == "kurallar":
        return kurallar(secim["--dizin"], secim["--cikti"])
    return talep(secim["--dizin"], secim["--sonuc"], hepsi)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

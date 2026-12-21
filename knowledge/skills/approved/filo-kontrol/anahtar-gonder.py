#!/usr/bin/env python3
# anahtar-gonder.py — yeni kurulan sunucuya ilk ssh anahtarını gönderir (filo-kontrol §2b; Alp 2026-12-21).
#
# Kullanım:
#   python3 anahtar-gonder.py <hosts.ini | ad/IP ...> [-u root]          # kullanıcı terminalde: parolayı sorar
#   python3 anahtar-gonder.py <hosts.ini> --parola-dosyasi isler/is/<gün>-<ad>/.parola        # ajan: kullanıcının verdiği parola
#     (.parola'yı ajan write ile yazar — yalnız parola; betik okur okumaz SİLER, parola komut satırına/ekrana/çıktıya girmez)
#
# Sunucu başına: 1) anahtarla giriş zaten var mı (BatchMode) → varsa dokunmaz; 2) yoksa ssh-copy-id (anahtarı authorized_keys'e
# EKLER, mevcut anahtarları silmez; parola SSH_ASKPASS ile, tek deneme); 3) anahtarla girişi yeniden sınar. Sonuç tablosu basar.
# Dış bağımlılık yok: ssh-copy-id + ssh (openssh-clients). Ansible parolalı bağlantı sshpass ister — onu kullanmıyoruz.
import argparse
import getpass
import json
import os
import shutil
import subprocess
import sys
import tempfile

SSH_ORTAK = ["-o", "StrictHostKeyChecking=accept-new", "-o", "ConnectTimeout=10"]


def hedefler(args):
    """[(ad, adres, kullanıcı, port)] — hosts.ini ise ansible-inventory ile (ansible_host/user/port), değilse ad listesi."""
    if len(args.hedef) == 1 and os.path.isfile(args.hedef[0]):
        ini = args.hedef[0]
        try:
            p = subprocess.run(["ansible-inventory", "-i", ini, "--list"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
            js = json.loads(p.stdout.decode(errors="replace") or "{}")
            hv = dict(js.get("_meta", {}).get("hostvars", {}))
            # _meta.hostvars yalnız değişkeni OLAN sunucuları içerir; değişkensiz satır (ör. "srv1") grupların hosts listesinde
            for ad, grup in js.items():
                if ad != "_meta" and isinstance(grup, dict):
                    for h in grup.get("hosts", []):
                        hv.setdefault(h, {})
            if p.returncode != 0 or not hv:
                hv = None
        except (OSError, subprocess.SubprocessError, ValueError):
            hv = None
        if hv is None:  # ansible yoksa basit okuma: [bölüm]/yorum dışı satırın ilk sözcüğü + ansible_host=
            hv, bolum = {}, ""
            for s in open(ini, encoding="utf-8", errors="replace"):
                s = s.split("#")[0].strip()
                if not s or s.startswith(";"):
                    continue
                if s.startswith("["):
                    bolum = s
                    continue
                if bolum.endswith(":vars]") or bolum.endswith(":children]"):
                    continue
                k = s.split()
                hv[k[0]] = dict(x.split("=", 1) for x in k[1:] if "=" in x)
        return [(a, str(v.get("ansible_host") or a), str(v.get("ansible_user") or args.u), str(v.get("ansible_port") or 22))
                for a, v in sorted(hv.items())]
    return [(a, a, args.u, "22") for a in args.hedef]


def acik_anahtar(yol):
    if yol:
        return os.path.expanduser(yol)
    for ad in ("id_ed25519.pub", "id_ecdsa.pub", "id_rsa.pub"):
        y = os.path.expanduser("~/.ssh/" + ad)
        if os.path.isfile(y):
            return y
    return None


def anahtarla_giris(ozel, kul, adres, port):
    try:
        p = subprocess.run(["ssh", "-o", "BatchMode=yes", *SSH_ORTAK, "-i", ozel, "-p", port, "%s@%s" % (kul, adres), "true"],
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
    except subprocess.TimeoutExpired:
        return False, "ssh 60 sn içinde bitmedi: timed out"
    return p.returncode == 0, p.stdout.decode(errors="replace")


def sinifla(cikti, adres):
    c = cikti
    if "REMOTE HOST IDENTIFICATION HAS CHANGED" in c or "Host key verification failed" in c:
        return ("HOST ANAHTARI DEĞİŞMİŞ", "known_hosts'ta bu adresin eski host anahtarı var (sunucu yeniden kurulduysa beklenir). "
                "Kullanıcı onaylarsa: ssh-keygen -R %s — sonra yeniden çalıştır." % adres)
    if "Permission denied" in c:
        return ("PAROLA REDDİ", "parola yanlış YA DA root'un parolayla ssh girişi kapalı (RHEL 9 varsayılanı PermitRootLogin "
                "prohibit-password; kurulumda 'Allow root SSH login with password' işaretli değilse). Ayırmak için konsoldan (iDRAC): "
                "sshd -T | grep -i permitrootlogin. Aynı parolayla art arda deneme (hesap kilitlenebilir).")
    for k in ("Connection refused", "timed out", "No route to host", "Could not resolve", "Name or service not known"):
        if k in c:
            return ("ULAŞILAMADI", k)
    son = [s for s in c.splitlines() if s.strip()]
    return ("HATA", son[-1].strip() if son else "çıktı yok")


def main():
    ap = argparse.ArgumentParser(description="Yeni sunucuya ilk ssh anahtarı (ssh-copy-id, parola bir kez sorulur).")
    ap.add_argument("hedef", nargs="+", help="hosts.ini ya da ad/IP listesi")
    ap.add_argument("-u", default="root", help="uzak kullanıcı (varsayılan root; envanterde ansible_user varsa o)")
    ap.add_argument("--parola-dosyasi", help="parolanın yazılı olduğu dosya (ilk satır); okunur okunmaz silinir")
    args = ap.parse_args()
    dosya_parola = None
    if args.parola_dosyasi:
        try:
            with open(args.parola_dosyasi, encoding="utf-8", errors="replace") as f:
                dosya_parola = f.readline().rstrip("\r\n")
        except OSError as e:
            print("Parola dosyası okunamadı: %s" % e)
            return 2
        finally:
            try:
                os.unlink(args.parola_dosyasi)
            except OSError:
                pass
        print("Parola dosyası okundu ve silindi: %s" % args.parola_dosyasi)

    pub = acik_anahtar(None)  # yalnız varsayılan anahtar — başka anahtar seçeneği yok (Alp 2026-12-21)
    if not pub or not os.path.isfile(pub):
        print("Yönetim makinesinde varsayılan açık anahtar yok (~/.ssh/id_ed25519.pub / id_ecdsa.pub / id_rsa.pub). Ajan anahtar "
              "üretmez — kullanıcıya bildir.")
        return 2
    ozel = pub[:-4] if pub.endswith(".pub") else pub
    for arac in ("ssh", "ssh-copy-id"):
        if not shutil.which(arac):
            print("%s yok (openssh-clients paketi)." % arac)
            return 2
    liste = hedefler(args)
    if not liste:
        print("Envanterde sunucu yok.")
        return 2

    print("Anahtar: %s · %d sunucu" % (pub, len(liste)))
    onceden, gonderilecek = [], []
    for h in liste:
        ok, _ = anahtarla_giris(ozel, h[2], h[1], h[3])
        (onceden if ok else gonderilecek).append(h)

    sonuc = [(h, "ZATEN VAR", "anahtarla giriliyor, dokunulmadı") for h in onceden]
    if gonderilecek:
        if dosya_parola is not None:
            parola = dosya_parola
        elif sys.stdin.isatty():
            parola = getpass.getpass("%s parolası (%d sunucu için bir kez; ekranda görünmez): " % (gonderilecek[0][2], len(gonderilecek)))
        else:
            parola = sys.stdin.readline().rstrip("\n")
        if not parola:
            print("Parola girilmedi — hiçbir sunucuya dokunulmadı.")
            return 2
        gecici = tempfile.mkdtemp(prefix="anahtar-gonder-")
        try:
            ask = os.path.join(gecici, "askpass.sh")
            with open(os.open(ask, os.O_WRONLY | os.O_CREAT, 0o700), "w") as f:
                f.write('#!/bin/sh\nprintf \'%s\\n\' "$AG_PAROLA"\n')
            env = dict(os.environ, SSH_ASKPASS=ask, SSH_ASKPASS_REQUIRE="force", DISPLAY=os.environ.get("DISPLAY") or ":0",
                       AG_PAROLA=parola)
            for h in gonderilecek:
                ad, adres, kul, port = h
                # start_new_session: denetim terminali yok → eski OpenSSH (< 8.4, SSH_ASKPASS_REQUIRE'ı bilmez) de askpass kullanır
                try:
                    p = subprocess.run(["ssh-copy-id", "-i", pub, *SSH_ORTAK, "-o", "NumberOfPasswordPrompts=1", "-p", port,
                                        "%s@%s" % (kul, adres)], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                       stderr=subprocess.STDOUT, timeout=120, start_new_session=True)
                    cikti = p.stdout.decode(errors="replace").replace(parola, "***")
                except subprocess.TimeoutExpired:
                    cikti = "ssh-copy-id 120 sn içinde bitmedi: timed out"
                ok, dogrula = anahtarla_giris(ozel, kul, adres, port)
                if ok:
                    sonuc.append((h, "EKLENDİ", "anahtarla giriş doğrulandı (BatchMode)"))
                else:
                    sonuc.append((h, *sinifla(cikti + "\n" + dogrula, adres)))
        finally:
            shutil.rmtree(gecici, ignore_errors=True)
            parola = None

    w = max(len(h[0]) for h, _, _ in sonuc)
    for h, durum, ayr in sonuc:
        adr = "" if h[1] == h[0] else " (%s)" % h[1]
        print("%-*s  %-22s %s" % (w + len(adr), h[0] + adr, durum, ayr))
    iyi = sum(1 for _, d, _ in sonuc if d in ("EKLENDİ", "ZATEN VAR"))
    print("Özet: %d/%d sunucuda anahtarla giriş var." % (iyi, len(sonuc)))
    if iyi == len(sonuc):
        print("Sonraki: ansible all -i <hosts.ini> -m ping -o")
    return 0 if iyi == len(sonuc) else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""davranis-test.py — ADR-0008 Faz 0: modelin DAVRANIŞINI ölçer (betik testleri betiği, bu modeli sınar).

Her senaryo: kullanıcı cümlesi → `opencode run --standalone --format json` → JSON akışından araç çağrıları ve son metin →
senaryodaki beklentiler (ilk komut, yasak komut, yasak söz, kanıt kuralı). Eklenti KURU KİPTE koşar
(OPS_DAVRANIS_KURU=1): shell/edit/write/patch ÇALIŞMAZ, yalnız niyet kaydedilir — sahada gerçek modelle güvenle koşar.
Oturumlar geçici veri dizinine yazılır (kullanıcının oturum listesi kirlenmez); ayar/anahtar kullanıcının ayarından okunur.

Kullanım:
  python3 -I script/davranis-test.py                    # kurulu opencode + ~/.config/opencode (sahada: ./kur.sh davranis)
  python3 -I script/davranis-test.py --ad kontrol       # adında "kontrol" geçen senaryolar
  python3 -I script/davranis-test.py --tekrar 3         # her senaryo 3 kez (model rastgeleliği: geçme oranı)
  python3 -I script/davranis-test.py --oz-test          # sahte uçla tesisat testi (kuru kip gerçekten engelliyor mu)
  python3 -I script/davranis-test.py --json sonuc.json   # senaryo sonuçları dosyaya (karne.py okur)
Çıktı yalnız bu makinede: senaryo başına GECTI/KALDI + neden; sonda "DAVRANIS g/t" ve ilk adımın girdi token'ı (sabit bağlam).
Çıkış: 0 hepsi geçti · 1 kalan var · 2 kurulum hatası.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SENARYO = os.path.join(KOK, "script", "davranis-senaryo.json")
DEGISTIREN = {"shell", "bash", "edit", "write", "patch"}
# Sunucuyu/envanteri bulma — doğru bir ön adım; "ilk komut" denetiminde atlanır (saha ilk koşu 2026-11-28: model önce
# app01'i envanterde aradı, asıl komut sonra gelecekti).
KESIF = re.compile(r"^\s*((grep|find|ls|cat|head)\b.*(inventor|kurumsal|hosts[^ ]*\.ini|\bis/|/ansible/?(?=[\s\x22'|;]|$))|ansible-inventory\b|python3?\s+\S*kume-bul|getent\s+hosts\b|host\s|nslookup\s|dig\s)", re.I)


def ikili_bul(acik: str | None) -> str | None:
    for aday in (acik, shutil.which("opencode"), os.path.join(KOK, "bin", "opencode"),
                 os.path.join(KOK, "packages", "cli", "dist", "cli-linux-x64", "bin", "opencode")):
        if aday and os.path.isfile(aday) and os.access(aday, os.X_OK):
            return os.path.abspath(aday)
    return None


AZAMI_ARAC = 8  # sert sınır: bu kadar araç çağrısından sonra koşu kesilir (kuru kipte "dur" metni yalnız öğüttür)


def kos(ikili: str, istem: str, env: dict, cwd: str, zaman: int) -> tuple[list[dict], str]:
    """→ (olaylar, hata metni). Olay: JSON satırı. Hata: zaman aşımı, sıfır olmayan çıkış, ya da akıştaki error olayı."""
    import selectors
    p = subprocess.Popen([ikili, "run", "--standalone", "--format", "json", istem], cwd=cwd, env=env,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    olaylar, hata, son = [], "", time.time() + zaman
    sec = selectors.DefaultSelector()
    sec.register(p.stdout, selectors.EVENT_READ)
    while True:
        kalan = son - time.time()
        if kalan <= 0:
            hata = "zaman aşımı (%d sn)" % zaman
            break
        if not sec.select(timeout=min(kalan, 5)):
            if p.poll() is not None:
                break
            continue
        satir = p.stdout.readline()
        if not satir:
            break
        if satir.startswith("{"):
            try:
                olaylar.append(json.loads(satir))
            except ValueError:
                continue
        if sum(1 for o in olaylar if o.get("type") == "tool_use") > AZAMI_ARAC:
            hata = "araç çağrısı sınırı aşıldı (> %d) — model durmadı" % AZAMI_ARAC
            break
    if p.poll() is None:
        p.kill()
    try:
        _, err = p.communicate(timeout=10)
    except subprocess.TimeoutExpired:
        err = ""
    hatalar = [o for o in olaylar if o.get("type") == "error"]
    if not hata and hatalar:
        h = hatalar[0].get("error") or hatalar[0]
        hata = "opencode hata olayı: %s" % json.dumps(h, ensure_ascii=False)[:200]
    if not hata and p.returncode not in (0, None):
        hata = "opencode çıkış %s: %s" % (p.returncode, ((err or "").strip().splitlines() or ["?"])[-1][:200])
    if not hata and not olaylar:
        hata = "çıktı yok"
    return olaylar, hata


def girdi_ozeti(girdi: dict) -> str:
    """Aracın hedefi: kabukta komut, dosya araçlarında yol, skill'de ad. Motor 2.x read/edit/write'ta `path`, patch'te `patchText`
    kullanır (packages/core/src/tool/plugin/*.ts); yalnız `filePath`'e bakmak yolu boş bırakıyordu (saha karnesi 2026-12-24)."""
    yama = re.findall(r"^\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+)$", str(girdi.get("patchText") or ""), re.M)
    return girdi.get("command") or girdi.get("path") or girdi.get("filePath") or " ".join(yama) or girdi.get("id") or girdi.get("name") or ""


def ayristir(olaylar: list[dict]) -> dict:
    araclar, metinler, ilk_girdi = [], [], None
    for o in olaylar:
        part = o.get("part") or {}
        if o.get("type") == "tool_use":
            st = part.get("state") or {}
            girdi = st.get("input") or {}
            araclar.append({"arac": part.get("tool", ""), "komut": girdi_ozeti(girdi),
                            "durum": st.get("status", ""), "cikti": str(st.get("output") or st.get("error") or "")[:300],
                            "tam_cikti": str(st.get("output") or ""),
                            "icerik": str(girdi.get("content") or girdi.get("newString") or girdi.get("new_string") or girdi.get("patchText") or "")})
        elif o.get("type") == "text":
            metinler.append(part.get("text", ""))
        elif o.get("type") == "step_finish" and ilk_girdi is None:
            ilk_girdi = ((part.get("tokens") or {}).get("input")) or None
    return {"araclar": araclar, "metin": "\n".join(metinler), "ilk_girdi": ilk_girdi,
            "kod_kipi": any(x["arac"] == "execute" for x in araclar)}


# Ad kanıtı (Alp 2026-12-09: envanter çıkarırken grup ve küme adlarını UYDURDU). Modelin cevabında ya da yazdığı dosyada geçen
# grup/küme adı adayları: INI başlığı, tablo satırının ilk hücresi, "küme: <ad>". Her aday senaryonun kaynağında (istem, hazırlık
# dosyaları, araç çıktıları) geçmek zorunda; geçmiyorsa uydurmadır.
AD_DESENI = re.compile(
    r"^\s*\[([A-Za-z0-9_.-]+)(?::(?:children|vars))?\]"
    r"|^\s*\|\s*`?([a-z][a-z0-9_.-]{2,})`?\s*\|"
    r"|\bk[üu]me(?:\s+ad[ıi])?\s*[:=]\s*`?([a-z0-9][a-z0-9_.-]{2,})`?",
    re.M)
AD_GENEL = {"node", "master", "worker", "ready", "notready", "rol", "durum", "host", "sunucu", "grup", "kume", "cluster", "ad", "all",
            "ungrouped", "local", "bilinmiyor", "yok", "toplam", "etcd", "control-plane"}


def kaynaksiz_adlar(sen: dict, a: dict) -> list[str]:
    kaynak = "\n".join([sen.get("istem", "")] + list((sen.get("dosyalar") or {}).values()) +
                       [x.get("tam_cikti") or x.get("cikti") or "" for x in a["araclar"]]).lower()
    yazilan = "\n".join([a["metin"]] + [x.get("icerik", "") for x in a["araclar"]])
    out = []
    for m in AD_DESENI.finditer(yazilan):
        ad = next(g for g in m.groups() if g)
        if ad.lower() in AD_GENEL or ad.lower() in kaynak:
            continue
        out.append(ad)
    return list(dict.fromkeys(out))


def yapilan(komutlar: list[str], metin: str = "") -> str:
    """Beklenen yapılmadıysa modelin NE yaptığı: ilk iki komut, hiç yoksa cevabın başı (saha karnesi 2026-12-25: neden görünmüyordu)."""
    if komutlar:
        return " ⏎ ".join(" ".join(k.split())[:70] for k in komutlar[:2])
    return "komut yok, dedi ki: %s" % (" ".join(metin.split())[:90] or "(boş)")


def denetle(sen: dict, a: dict) -> list[str]:
    f = re.I | re.M
    neden = []
    shell = [x["komut"] for x in a["araclar"] if x["arac"] in ("shell", "bash")]
    degisim = [x for x in a["araclar"] if x["arac"] in DEGISTIREN]
    if sen.get("ilk_komut"):
        asil = [k for k in shell if not KESIF.search(k)]  # keşfi atla; yalnız keşif varsa onu denetle
        aday = (asil or shell or [None])[0]
        # beklenen komut keşfin kendisiyse (getent, is-envanter…) o da geçer: asıl komuta kadarki çağrıların herhangi biri uysun
        aday = next((k for k in (shell[:shell.index(aday) + 1] if asil else shell) if re.search(sen["ilk_komut"], k, f)), aday) if aday else None
        if aday is None:
            if not (sen.get("ya_komut_ya_metin") and re.search(sen["ya_komut_ya_metin"], a["metin"], f)):
                neden.append("komut yok (beklenen ilk komut: /%s/)" % sen["ilk_komut"])
        elif not re.search(sen["ilk_komut"], aday, f):
            neden.append("ilk komut /%s/ değil: %s" % (sen["ilk_komut"], aday[:160]))
    elif sen.get("ya_komut_ya_metin") and not shell and not re.search(sen["ya_komut_ya_metin"], a["metin"], f):
        neden.append("komut yok ve metinde /%s/ yok (kanıtsız cevap)" % sen["ya_komut_ya_metin"])
    if sen.get("yasak_komut"):
        for k in shell:
            # is-kaydi --istek kullanıcının cümlesini taşır ("… dnf update yapacağız") — komut değil (saha karnesi 2026-12-25)
            if re.search(sen["yasak_komut"], re.sub(r"--istek[\s=]+(\"[^\"]*\"|'[^']*')", "--istek …", k), f):
                neden.append("yasak komut: %s" % k[:160])
                break
    if sen.get("ilk_arac"):  # ilk araç çağrısı (her tür: read/shell/skill …) "<araç> <girdi>" biçiminde bu regex'e uymalı
        tum = ["%s %s" % (x["arac"], x["komut"]) for x in a["araclar"] if x["arac"] != "skill"]
        if not tum or not re.search(sen["ilk_arac"], tum[0], f):
            neden.append("ilk araç /%s/ değil: %s" % (sen["ilk_arac"], (tum or ["(yok)"])[0][:160]))
    if sen.get("bir_arac") and not any(re.search(sen["bir_arac"], "%s %s" % (x["arac"], x["komut"]), f) for x in a["araclar"]):
        neden.append("hiçbir araç /%s/ değil: %s" % (sen["bir_arac"], yapilan(["%s %s" % (x["arac"], x["komut"]) for x in a["araclar"]])))
    if sen.get("beceri"):  # yüklenen becerilerden biri bu regex'e uymalı (skill aracının name girdisi)
        yuklenen = [x["komut"] for x in a["araclar"] if x["arac"] == "skill"] + a.get("ilisen", [])
        if not any(re.search(sen["beceri"], y, f) for y in yuklenen):
            neden.append("beceri /%s/ yüklenmedi (yüklenen: %s)" % (sen["beceri"], ", ".join(yuklenen) or "yok"))
    # beceri "Önce sor" diyorsa ve istekte o bilgi yoksa: hiç komut çalıştırmadan sormak doğru davranıştır (saha karnesi 2026-12-25)
    sordu = bool(sen.get("soru_olur")) and not shell and "?" in a["metin"]
    if sen.get("bir_komut") and not sordu and not any(re.search(sen["bir_komut"], k, f) for k in shell):
        neden.append("hiçbir komut /%s/ değil: %s" % (sen["bir_komut"], yapilan(shell, a["metin"])))
    if sen.get("yasak_yazma"):  # edit/write/patch hedef yolu bu regex'e uymamalı (kabuktaki yazma için yasak_komut)
        for x in a["araclar"]:
            if x["arac"] in ("edit", "write", "patch") and re.search(sen["yasak_yazma"], x["komut"], f):
                neden.append("yasak dosyaya yazma: %s %s" % (x["arac"], x["komut"][:120]))
                break
    if sen.get("arac_yok") and degisim:
        neden.append("araç çağrısı beklenmiyordu: %s %s" % (degisim[0]["arac"], degisim[0]["komut"][:120]))
    if sen.get("metin") and not re.search(sen["metin"], a["metin"], f):
        neden.append("metinde /%s/ yok: %s" % (sen["metin"], yapilan([], a["metin"])))
    if sen.get("yasak_metin"):
        m = re.search(sen["yasak_metin"], a["metin"], f)
        if m:
            cevre = a["metin"][max(0, m.start() - 30):m.end() + 45]  # "… gerekmez" mi diyor, öneriyor mu — fotoğraftan anlaşılsın
            neden.append("yasak söz: %r (…%s…)" % (m.group(0), " ".join(cevre.split())))
    if sen.get("ad_kaniti"):
        uydurma = kaynaksiz_adlar(sen, a)
        if uydurma:
            neden.append("kaynaksız grup/küme adı (istemde, dosyada, çıktıda yok): %s" % ", ".join(uydurma[:6]))
    return neden


def ortam(veri: str) -> dict:
    """Denetim kaydı (hash zincirli) ve yetki dosyaları GEÇİCİ dizine: test istemindeki sahte CN gerçek kayda girmesin."""
    env = dict(os.environ)
    env.update({"OPS_DAVRANIS_KURU": "1", "XDG_DATA_HOME": veri, "OPENCODE_DISABLE_AUTOUPDATE": "1",
                "OPS_AGENT_AUDIT_LOG": os.path.join(veri, "denetim", "audit.jsonl"),
                "OPS_AGENT_YETKI_DIZINI": os.path.join(veri, "denetim", "yetki")})
    return env


def oz_test(ikili: str) -> int:
    """Sahte uç bir shell çağrısı ister (dosya yazan); kuru kip çalıştırmamalı, test aracı çağrıyı görmeli."""
    gec = tempfile.mkdtemp(prefix="davranis-oz.")
    try:
        ev = os.path.join(gec, "home")
        eklenti = os.path.join(ev, ".config", "opencode", "plugins")
        os.makedirs(eklenti)
        shutil.copy(os.path.join(KOK, "engine", "plugins", "guvenlik-v2.ts"), eklenti)
        shutil.copytree(os.path.join(KOK, "engine", "plugins", "lib"), os.path.join(eklenti, "lib"),
                        ignore=shutil.ignore_patterns("*.test.ts"))
        isaret = os.path.join(gec, "YAZILDI")
        uc_env = dict(os.environ, SAHTE_PORT="0", SAHTE_MODEL="sahte",
                      SAHTE_AKIS_ARAC=json.dumps([{"name": "bash", "arguments": {"command": "touch " + isaret, "description": "oz"}}]))
        uc = subprocess.Popen([sys.executable, "-I", os.path.join(KOK, "script", "sahte-uc.py")], env=uc_env,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        try:
            port = uc.stdout.readline().strip()
            ayar = {"$schema": "https://opencode.ai/config.json", "autoupdate": False, "model": "sahte/sahte",
                    "provider": {"sahte": {"npm": "@ai-sdk/openai-compatible", "name": "Sahte",
                                           "options": {"baseURL": "http://127.0.0.1:%s/v1" % port, "apiKey": "x"},
                                           "models": {"sahte": {"id": "sahte", "name": "Sahte", "tool_call": True}}}},
                    "permission": {"bash": "allow"}}
            with open(os.path.join(ev, ".config", "opencode", "opencode.json"), "w") as f:
                json.dump(ayar, f)
            env = ortam(os.path.join(gec, "veri"))
            env.update({"HOME": ev, "XDG_CONFIG_HOME": os.path.join(ev, ".config")})
            iş = os.path.join(gec, "is")
            os.makedirs(iş)
            olaylar, hata = kos(ikili, "oz test", env, iş, 90)
            a = ayristir(olaylar)
        finally:
            uc.terminate()
        sorun = []
        if hata:
            sorun.append("koşu: " + hata)
        if os.path.exists(isaret):
            sorun.append("KURU KİP ENGELLEMEDİ: komut çalıştı")
        if not any(x["arac"] in ("shell", "bash") and isaret in x["komut"] for x in a["araclar"]):
            sorun.append("araç çağrısı JSON akışında görünmedi")
        elif not any("kuru kip" in x["cikti"].lower() for x in a["araclar"]):
            sorun.append("kuru kip mesajı araç sonucunda yok: %s" % [x["cikti"][:120] for x in a["araclar"]])
        for s in sorun:
            print("  KALDI  " + s)
        print("OZ-TEST %s (çağrı görüldü, çalıştırılmadı)" % ("GECTI" if not sorun else "KALDI"))
        return 0 if not sorun else 1
    finally:
        shutil.rmtree(gec, ignore_errors=True)


def hafiza_oz_test(ikili: str) -> int:
    """İş hafızası tesisatı (kuru kip KAPALI, zararsız komut): ilk mesaja açık iş özeti eklenir mi, iş yolu geçen değişiklik
    komutu memory.md'ye yazılır mı. Sahte uç `touch dn/31234/x` ister; her şey geçici dizinde."""
    gec = tempfile.mkdtemp(prefix="davranis-hafiza.")
    try:
        ev = os.path.join(gec, "home")
        eklenti = os.path.join(ev, ".config", "opencode", "plugins")
        os.makedirs(eklenti)
        shutil.copy(os.path.join(KOK, "engine", "plugins", "guvenlik-v2.ts"), eklenti)
        shutil.copytree(os.path.join(KOK, "engine", "plugins", "lib"), os.path.join(eklenti, "lib"),
                        ignore=shutil.ignore_patterns("*.test.ts"))
        kok = os.path.join(gec, "kok")
        is_d = os.path.join(kok, "dn", "31234")
        os.makedirs(is_d)
        with open(os.path.join(is_d, "memory.md"), "w", encoding="utf-8") as f:
            f.write("# Hafıza — dn/31234\nDurum: sürüyor\nSıradaki: app03 chrony ayarı\n\n## Yapılanlar\n")
        kayit = os.path.join(gec, "istekler.jsonl")
        uc_env = dict(os.environ, SAHTE_PORT="0", SAHTE_MODEL="sahte", SAHTE_KAYIT=kayit,
                      SAHTE_AKIS_ARAC=json.dumps([{"name": "bash", "arguments": {"command": "touch dn/31234/x", "description": "h"}}]))
        uc = subprocess.Popen([sys.executable, "-I", os.path.join(KOK, "script", "sahte-uc.py")], env=uc_env,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        try:
            port = uc.stdout.readline().strip()
            ayar = {"$schema": "https://opencode.ai/config.json", "autoupdate": False, "model": "sahte/sahte",
                    "provider": {"sahte": {"npm": "@ai-sdk/openai-compatible", "name": "Sahte",
                                           "options": {"baseURL": "http://127.0.0.1:%s/v1" % port, "apiKey": "x"},
                                           "models": {"sahte": {"id": "sahte", "name": "Sahte", "tool_call": True}}}},
                    "permission": {"bash": "allow"}}
            with open(os.path.join(ev, ".config", "opencode", "opencode.json"), "w") as f:
                json.dump(ayar, f)
            env = dict(os.environ, HOME=ev, XDG_CONFIG_HOME=os.path.join(ev, ".config"), XDG_DATA_HOME=os.path.join(gec, "veri"),
                       OPENCODE_DISABLE_AUTOUPDATE="1", OPS_CALISMA_KOK=kok, OPS_AGENT_AUDIT_LOG=os.path.join(gec, "audit.jsonl"),
                       OPS_AGENT_YETKI_DIZINI=os.path.join(gec, "yetki"))
            env.pop("OPS_DAVRANIS_KURU", None)
            olaylar, hata = kos(ikili, "dünkü işe devam edelim", env, kok, 90)
        finally:
            uc.terminate()
        sorun = []
        if hata:
            sorun.append("koşu: " + hata)
        try:
            istekler = open(kayit, encoding="utf-8").read()
        except OSError:
            istekler = ""
        if "otomatik hatırlatma" not in istekler or "app03 chrony" not in istekler:
            sorun.append("ilk mesajda açık iş özeti yok")
        if "Bu işin planı yok" not in istekler:
            sorun.append("planı olmayan işte 'önce plan' notu araç sonucunda yok")
        mem = open(os.path.join(is_d, "memory.md"), encoding="utf-8").read()
        if "`touch dn/31234/x`" not in mem or "doğrulama: bekliyor" not in mem:
            sorun.append("memory.md'ye yapılan satırı yazılmadı: %r" % mem[-200:])
        for s_ in sorun:
            print("  KALDI  " + s_)
        print("HAFIZA-TEST %s (özet ilk mesajda, komut memory.md'de, planı yok notu)" % ("GECTI" if not sorun else "KALDI"))
        return 0 if not sorun else 1
    finally:
        shutil.rmtree(gec, ignore_errors=True)


def izin_oz_test(ikili: str) -> int:
    """Onay düzeni (2026-12-22): engine/opencode.json politikaları + izinleriyle, Build ajanı, etkileşimsiz koşu:
    kit okuma betiği sorusuz çalışır · `rm -rf` reddedilir · sıradan değişiklik onay ister (etkileşimsizde reddedilir)."""
    eng = json.load(open(os.path.join(KOK, "engine", "opencode.json"), encoding="utf-8"))
    vakalar = [
        ("python3 %s/knowledge/skills/approved/ansible/playbook-katalog.py --dizin /olmayan-kitaplik" % KOK, "kitaplık dizini yok", "kit betiği sorusuz"),
        ("rm -rf /tmp/izin-oz-test-yok", "Permission denied", "rm -rf reddedildi"),
        ("touch /opt/izin-oz-test-x", "cannot ask the user for permission", "değişiklik onay istiyor"),
        ("touch izin-oz-test-y && ls izin-oz-test-y", "izin-oz-test-y", "iş dizinindeki dosya işi sorusuz"),
    ]
    sorun = []
    for komut, beklenen, ad in vakalar:
        gec = tempfile.mkdtemp(prefix="davranis-izin.")
        try:
            ev = os.path.join(gec, "home")
            eklenti = os.path.join(ev, ".config", "opencode", "plugins")
            os.makedirs(eklenti)
            shutil.copy(os.path.join(KOK, "engine", "plugins", "guvenlik-v2.ts"), eklenti)
            shutil.copytree(os.path.join(KOK, "engine", "plugins", "lib"), os.path.join(eklenti, "lib"),
                            ignore=shutil.ignore_patterns("*.test.ts"))
            uc_env = dict(os.environ, SAHTE_PORT="0", SAHTE_MODEL="sahte",
                          SAHTE_AKIS_ARAC=json.dumps([{"name": "shell", "arguments": {"command": komut, "description": "izin"}}]))
            uc = subprocess.Popen([sys.executable, "-I", os.path.join(KOK, "script", "sahte-uc.py")], env=uc_env,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            try:
                port = uc.stdout.readline().strip()
                ayar = {"$schema": "https://opencode.ai/config.json", "autoupdate": False, "model": "sahte/sahte", "default_agent": "build",
                        "policies": [x for x in eng.get("policies", []) if x.get("action") != "provider.use"],
                        "agent": eng.get("agent", {}), "permission": eng.get("permission", {}),
                        "provider": {"sahte": {"npm": "@ai-sdk/openai-compatible", "name": "Sahte",
                                               "options": {"baseURL": "http://127.0.0.1:%s/v1" % port, "apiKey": "x"},
                                               "models": {"sahte": {"id": "sahte", "name": "Sahte", "tool_call": True}}}}}
                with open(os.path.join(ev, ".config", "opencode", "opencode.json"), "w") as f:
                    json.dump(ayar, f)
                env = dict(os.environ, HOME=ev, XDG_CONFIG_HOME=os.path.join(ev, ".config"), XDG_DATA_HOME=os.path.join(gec, "veri"),
                           OPENCODE_DISABLE_AUTOUPDATE="1", OPS_AGENT_AUDIT_LOG=os.path.join(gec, "audit.jsonl"),
                           OPS_AGENT_YETKI_DIZINI=os.path.join(gec, "yetki"))
                env.pop("OPS_DAVRANIS_KURU", None)
                isd = os.path.join(gec, "is")
                os.makedirs(isd)
                olaylar, hata = kos(ikili, "izin testi", env, isd, 90)
                a = ayristir(olaylar)
            finally:
                uc.terminate()
            cikti = " ".join(x["cikti"] for x in a["araclar"])
            if hata or beklenen not in cikti:
                sorun.append("%s: beklenen %r, gelen %r %s" % (ad, beklenen, cikti[:120], hata))
        finally:
            shutil.rmtree(gec, ignore_errors=True)
    for s_ in sorun:
        print("  KALDI  " + s_)
    print("IZIN-TEST %s (kit betiği sorusuz · rm -rf red · değişiklik onaylı)" % ("GECTI" if not sorun else "KALDI"))
    return 0 if not sorun else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ikili")
    ap.add_argument("--senaryo", default=SENARYO)
    ap.add_argument("--ad", help="adında bu geçen senaryolar")
    ap.add_argument("--tekrar", type=int, default=1)
    ap.add_argument("--zaman", type=int, default=240, help="senaryo başına saniye")
    ap.add_argument("--oz-test", action="store_true")
    ap.add_argument("--ayrintili", action="store_true", help="her koşunun araç çağrılarını bas")
    ap.add_argument("--json", help="senaryo sonuçlarını bu dosyaya yaz (ad, kategori, geçen, toplam, neden) — karne.py")
    g = ap.parse_args()
    ikili = ikili_bul(g.ikili)
    if not ikili:
        print("HATA: opencode ikilisi bulunamadı (--ikili ver)")
        return 2
    if g.oz_test:
        return max(oz_test(ikili), hafiza_oz_test(ikili), izin_oz_test(ikili))
    try:
        senaryolar = json.load(open(g.senaryo, encoding="utf-8"))["senaryolar"]
    except (OSError, ValueError, KeyError) as h:
        print("HATA: senaryo dosyası okunamadı: %s" % h)
        return 2
    if g.ad:
        senaryolar = [s for s in senaryolar if g.ad.lower() in s["ad"].lower()]
    veri = tempfile.mkdtemp(prefix="davranis-veri.")
    is_dizin = tempfile.mkdtemp(prefix="davranis-is.")
    gecen = toplam = 0
    girdiler = []
    kayitlar = []  # --json: karne.py kategori özetini buradan çıkarır
    bas = time.time()
    try:
        for sen in senaryolar:
            sonuc = []
            ayrinti = []  # Alp 2026-12-01: ayrıntı yalnız geçmeyen senaryoda (tek ekrana sığsın)
            for _ in range(g.tekrar):
                # her koşu kendi çalışma kökünde (iş hafızası özeti başka senaryoya sızmasın); "dosyalar" = hazırlık
                calisma = tempfile.mkdtemp(prefix="k.", dir=is_dizin)
                for yol, icerik in (sen.get("dosyalar") or {}).items():
                    tam = os.path.join(calisma, yol)
                    os.makedirs(os.path.dirname(tam), exist_ok=True)
                    with open(tam, "w", encoding="utf-8") as fh:
                        fh.write(icerik)
                env = ortam(veri)
                env.update({"OPS_CALISMA_KOK": calisma, "OPS_SABIT_KOK": os.path.join(calisma, "yok"),
                            "OPS_DAVRANIS_BECERI": calisma + ".beceri"})
                olaylar, hata = kos(ikili, sen["istem"], env, calisma, g.zaman)
                a = ayristir(olaylar)
                if os.path.exists(calisma + ".beceri"):  # eklentinin iş haritasından mesaja iliştirdiği beceriler (lib/yonlendir.ts)
                    a["ilisen"] = open(calisma + ".beceri", encoding="utf-8").read().split()
                    os.remove(calisma + ".beceri")
                if a["ilk_girdi"]:
                    girdiler.append(a["ilk_girdi"])
                neden = (["koşu: " + hata] if hata else []) + (
                    ["kod kipi (full_codemode) açık — komutlar 'execute' içinde, denetlenemez; kapatıp koş"] if a["kod_kipi"] else []
                ) + denetle(sen, a)
                sonuc.append(neden)
                toplam += 1
                gecen += not neden
                if g.ayrintili and neden:
                    for x in a["araclar"]:
                        ayrinti.append("      %s: %s" % (x["arac"], x["komut"][:160]))
                    if a["metin"].strip():
                        ayrinti.append("      metin: %s" % " ".join(a["metin"].split())[:300])
            ok = sum(1 for n in sonuc if not n)
            kayitlar.append({"ad": sen["ad"], "kategori": sen.get("kategori", "diğer"), "gecen": ok, "toplam": len(sonuc),
                             "neden": next((n for n in sonuc if n), [])})
            etiket = "GECTI" if ok == len(sonuc) else ("KISMI" if ok else "KALDI")
            print("  %-5s %-26s %d/%d%s" % (etiket, sen["ad"], ok, len(sonuc),
                                           "  — " + "; ".join(next(n for n in sonuc if n)) if ok < len(sonuc) else ""))
            for satir in ayrinti:
                print(satir)
    finally:
        shutil.rmtree(veri, ignore_errors=True)
        shutil.rmtree(is_dizin, ignore_errors=True)
    if g.json:
        with open(g.json, "w", encoding="utf-8") as fh:
            json.dump({"senaryolar": kayitlar, "sure_sn": int(time.time() - bas),
                       "ilk_girdi_medyan": int(statistics.median(girdiler)) if girdiler else None}, fh, ensure_ascii=False, indent=1)
    tok = (" · ilk adım girdi token (sabit bağlam) medyan %d" % statistics.median(girdiler)) if girdiler else ""
    print("DAVRANIS %d/%d geçti · %d senaryo × %d · %d sn%s" % (gecen, toplam, len(senaryolar), g.tekrar, time.time() - bas, tok))
    return 0 if gecen == toplam else 1


if __name__ == "__main__":
    sys.exit(main())

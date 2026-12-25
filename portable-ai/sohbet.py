#!/usr/bin/env python3
"""Terminalde sohbet ve hız ölçümü (ai.sh çağırır). Yalnız verilen yerel adrese bağlanır; konuşmayı diske yazmaz."""
import json
import os
import sys
import urllib.request

UC = sys.argv[1]
AC = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # kurum proxy'si yerel adrese karışmasın


def sor(mesajlar, **ek):
    """Cevabı geldikçe basar → (cevap, süreler)."""
    govde = dict({"messages": mesajlar, "stream": True, "timings_per_token": True}, **ek)
    ist = urllib.request.Request(UC + "/v1/chat/completions", json.dumps(govde).encode(), {"Content-Type": "application/json", "Authorization": "Bearer " + os.environ.get("PORTABLE_AI_ANAHTAR", "yerel")})
    cevap, sure, dusunuyor = [], {}, False
    with AC.open(ist, timeout=3600) as r:
        for ham in r:
            s = ham.decode("utf-8", "replace").strip()
            if not s.startswith("data: ") or s == "data: [DONE]":
                continue
            d = json.loads(s[6:])
            if "error" in d:
                raise OSError(d["error"].get("message", d["error"]))
            sure = d.get("timings") or sure
            delta = (d.get("choices") or [{}])[0].get("delta") or {}
            if delta.get("reasoning_content") and not dusunuyor:
                dusunuyor = True
                print("(düşünüyor…)", flush=True)
            if delta.get("content"):
                cevap.append(delta["content"])
                print(delta["content"], end="", flush=True)
    print()
    return "".join(cevap), sure


def hiz_yaz(t):
    if t:
        print("[okuma %.0f token/sn · yazma %.1f token/sn · %d token]" % (t.get("prompt_per_second") or 0, t.get("predicted_per_second") or 0, t.get("predicted_n") or 0))


def main():
    if "--hiz" in sys.argv:
        metin = "Sunucu kayıtlarını oku ve özetle. " * 150
        hiz_yaz(sor([{"role": "user", "content": metin + "\nLinux'ta disk doluluğunu nasıl izlerim, ayrıntılı anlat."}], max_tokens=300, cache_prompt=False)[1])
        return 0
    print("Sohbet — yeni konu: /yeni · çıkış: /cik ya da Ctrl+D · cevabı kesmek: Ctrl+C")
    gecmis = []
    while True:
        try:
            soru = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if soru in ("/cik", "/exit", "/q"):
            return 0
        if soru == "/yeni":
            gecmis = []
            print("yeni konu")
            continue
        if not soru:
            continue
        gecmis.append({"role": "user", "content": soru})
        try:
            cevap, t = sor(gecmis)
            gecmis.append({"role": "assistant", "content": cevap})
            hiz_yaz(t)
        except KeyboardInterrupt:
            gecmis.pop()
            print("\n(kesildi)")
        except OSError as h:
            gecmis.pop()
            print("HATA: %s" % h)


if __name__ == "__main__":
    sys.exit(main())

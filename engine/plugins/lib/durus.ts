// durus.ts — ajan durmadan hemen önce (motor kancası `experimental.idle`; Claude Code'daki Stop hook karşılığı) iki eksik aynı turda
// geri çevrilir; kullanıcının yeni mesaj yazması gerekmez:
//   1) değişiklik yaptı, doğrulamadı ("yaptım deyip yapmama")      2) komutu gösterdi, çalıştırmadı (Alp 2026-12-23)
// Kullanıcı mesajı başına en çok BİR kez (sonsuz döngü yok).
import { kesinOkuma } from "./kilit"
import { planModuKarari } from "./plan"

// Kullanıcı komutun METNİNİ istiyor ya da işi kendi yapacak → gösterip durmak doğru
const METIN_ISTEGI = /komut(u|unu|ları|larını|lar)?\s+(bir\s+daha\s+)?(ver|yaz|söyle|göster|at|paylaş|hazırla)|iki kom(u|ut)[a-zçğıöşü]*\s|nasıl\b|ne demek|açıkla|örnek|sadece (bilgi|söyle|göster|plan)|çalıştırma(?![a-zçğıöşü]*\s*lazım)|yapma\b|dokunma|elle\b|ben (yapar|kurar|çalıştır|dener)/i
const YAP_ISTEGI = /(^|[^a-zçğıöşü])(çalıştır|uygula|yap|kur|başlat|yükle|düzelt|ekle|kopyala|gönder)(?![a-zçğıöşü])/i

/** Cevap metninde gösterilen kabuk komutları: ``` blokları (dil bash/sh/boş) ve "$ " ile başlayan satırlar. */
export function gosterilenKomutlar(metin: string): string[] {
  const out: string[] = []
  for (const m of metin.matchAll(/```(\w*)\n([\s\S]*?)```/g))
    if (["", "bash", "sh", "shell", "console"].includes(m[1])) out.push(...m[2].split("\n"))
  for (const m of metin.matchAll(/^\s*\$ (.+)$/gm)) out.push(m[1])
  return [...new Set(out.map((x) => x.replace(/^\s*\$ /, "").trim()).filter((x) => x && !x.startsWith("#")))]
    // yer tutuculu (<sunucu>) komut çalıştırılamaz; kabuk komutuna benzemeyen satır (çıktı, YAML) elenir
    .filter((x) => !/<[^<>\s][^<>]*>/.test(x) && /^(sudo\s+)?(ssh|ansible|ansible-playbook|bash|python3?|systemctl|cat|ls|grep|df|rpm|dnf|kubectl|rsync|scp|nvidia-smi|mdadm|lsblk|journalctl|\.\/|\/)\S*\s/.test(x + " "))
}

/** Cevap bir komut bloğuyla BİTİYORSA o blok (saha 2026-12-24: önce ölçtü, sonra "Gösterelim:" deyip for döngüsünü yazdı ve durdu). */
export function sonBlok(metin: string): string | undefined {
  const m = /```(?:bash|sh|shell|console)?[^\S\n]*\n((?:(?!```)[\s\S])*?)```\s*$/.exec(metin)
  const b = m?.[1].trim()
  return b && !/<[^<>\s][^<>]*>/.test(b) ? b : undefined
}

const duz = (x: string) => x.replace(/\s+/g, " ").trim()

export interface Durum { calisan?: string[]; kullanici: string; cevap: string; arac: number; plan: boolean; dizin: string; degisiklik?: string }

export function durusNotu(d: Durum): { etiket: string; metin: string } | undefined {
  if (d.degisiklik) {
    const kisa = d.degisiklik.length > 160 ? d.degisiklik.slice(0, 159) + "…" : d.degisiklik
    return {
      etiket: "doğrulama isteniyor",
      metin: `[otomatik — kullanıcı yazmadı] Son değişiklikten (\`${kisa}\`) sonra doğrulama çalışmadı. Şimdi TEK salt-okunur komutla hedefte ölç ` +
        "(servis: systemctl is-active · paket: rpm -q · dosya: ilgili satır · kopya: sha256sum), sonucu bir cümleyle yaz. Ölçemiyorsan \"doğrulanmadı\" de. Yeni değişiklik yapma.",
    }
  }
  if (METIN_ISTEGI.test(d.kullanici)) return undefined
  const blok = sonBlok(d.cevap)
  // araç çalıştırdıysa yalnız cevabın SONUNDA duran, bu turda çalıştırılmamış okuma bloğu sayılır (özet içindeki komutlar değil)
  if (d.arac > 0 && (!blok || !kesinOkuma(blok, d.dizin) || (d.calisan ?? []).some((c) => duz(c) === duz(blok)))) return undefined
  const komutlar = d.arac > 0 ? [blok!] : [...(blok ? [blok] : []), ...gosterilenKomutlar(d.cevap)]
  if (!komutlar.length) return undefined
  const okuma = komutlar.find((k) => kesinOkuma(k, d.dizin) || planModuKarari(k, d.dizin) === undefined)
  if (okuma)
    return {
      etiket: "gösterilen okuma komutu çalıştırılıyor",
      metin: `[otomatik — kullanıcı yazmadı] Okuma komutunu yalnız gösterdin, çalıştırmadın (\`${okuma.slice(0, 160)}\`). Okuma onay istemez: aracı şimdi çağır, sonucu yaz.`,
    }
  if (!d.plan && YAP_ISTEGI.test(d.kullanici) && !/\?\s*$/.test(d.kullanici.trim()))
    return {
      etiket: "istenen işlem başlatılıyor",
      metin: "[otomatik — kullanıcı yazmadı] Kullanıcı bunu YAPMANI istedi; komutu yazıp bıraktın. Aracı çağır — değişiklikse onay ekranı zaten çıkar. Gerçekten eksik bilgi varsa tek soru sor.",
    }
  return undefined
}

/** Plan modunda onay cümlesi ("yap", "tamam uygula", "… ekle ve çalıştır") → Build'e geçilir; Tab gerekmez. İlk mesajda geçilmez (önce plan). */
export function onayCumlesi(metin: string): boolean {
  const t = metin.trim().toLowerCase()
  if (!t || t.length > 240 || t.includes("?")) return false
  return /^(tamam|evet|ok|okey|olur|peki|hadi)?[\s,.!]*(yap|uygula|başla|çalıştır|kur|devam( et)?|onaylıyorum|onay|onaylandı|hepsini yap)(?![a-zçğıöşü])/.test(t) ||
    /(^|[^a-zçğıöşü])(yap|uygula|çalıştır|kur|başlat|ekle|sil|düzelt|yükle)(\s+(tekrar|hadi|lütfen|artık))?[\s.!]*$/.test(t)
}

// plan.ts — Plan modu (Alp 2026-12-22: "bir şey istediğimde önce plan yapacaktı"). Varsayılan ajan opencode'un kendi
// "plan" ajanıdır (engine/opencode.json default_agent); upstream onda dosya yazmayı kapatır (core/src/plugin/plan.ts),
// kabuğu kapatmaz. Burada kabuk: OKUMA serbest (kesinOkuma — yerel/uzak salt-okunur komutlar, ansible ad-hoc okuma) ve
// kitin kendi okuma/plan betikleri serbest; geri kalan her komut ÇALIŞMAZ, model "planı yaz, Tab ile Build" mesajını görür.
// Kilit (kilit.ts) bundan sonra yine çalışır — plan modu ek bir kapıdır, kilidin yerine geçmez.
import { kesinOkuma } from "./kilit"

export const PLAN_AJANI = "plan"

// Kit betikleri (knowledge/skills/approved/…) yalnız okur ya da iş dizinine plan/envanter yazar. Sunucuya dokunanlar hariç:
// anahtar-gonder.py (ssh-copy-id), uygula.sh (playbook uygular; yalnız "kontrol" aşaması aşağıda ayrıca serbest).
const KIT_BETIK = /^(?:sudo\s+)?(?:python3?(?:\.\d+)?|bash|sh)\s+(?:-I\s+)?(\S*\/knowledge\/skills\/approved\/\S+\.(?:py|sh))(?:\s|$)/
const KIT_HARIC = /\/(anahtar-gonder\.py|uygula\.sh)$/
// Kuru koşu planın parçasıdır: hiçbir şey uygulamaz. `uygula.sh kontrol` ve ansible-playbook'un --check/--syntax-check/--list-* biçimi
// (2026-12-23: Plan modunda bunlar reddedilince model komutu yalnız gösterip duruyordu).
export const uygulaKontrol = (p: string) => /^\s*(?:bash\s+|sh\s+)?\S*\/ansible\/uygula\.sh\s+kontrol\s[^;&|<>`]*$/.test(p) && !/\$\(/.test(p)
const kuruKosu = (p: string) => uygulaKontrol(p) ||
  (/^\s*ansible-playbook\s/.test(p) && /\s(--check|-C|--syntax-check|--list-hosts|--list-tasks|--list-tags)(\s|$)/.test(p) && !/[>`]|\$\(/.test(p))

function parcalar(komut: string): string[] {
  // Tırnak içini koru, | && || ; ile böl (kaba ama güvenli tarafta: bölünemeyen tek parça kesinOkuma'ya gider)
  const out: string[] = []
  let cur = ""
  let q: string | null = null
  for (let i = 0; i < komut.length; i++) {
    const c = komut[i]
    if (q) {
      if (c === q) q = null
      cur += c
      continue
    }
    if (c === "'" || c === '"') {
      q = c
      cur += c
      continue
    }
    if (c === ";" || c === "|" || c === "&") {
      if (cur.trim()) out.push(cur.trim())
      cur = ""
      while (komut[i + 1] === "|" || komut[i + 1] === "&") i++
      continue
    }
    cur += c
  }
  if (cur.trim()) out.push(cur.trim())
  return out
}

function parcaSerbest(p: string, dizin: string): boolean {
  if (kesinOkuma(p, dizin) || kuruKosu(p)) return true
  const m = KIT_BETIK.exec(p)
  return Boolean(m && !KIT_HARIC.test(m[1]) && !/[>`]|\$\(/.test(p))
}

/** Plan modunda bu kabuk komutu çalışabilir mi → undefined = serbest; metin = reddetme mesajı. */
export function planModuKarari(komut: string, dizin: string): string | undefined {
  if (kesinOkuma(komut, dizin)) return undefined
  const p = parcalar(komut)
  if (p.length && p.every((x) => parcaSerbest(x, dizin))) return undefined
  return (
    "PLAN MODU: bu komut çalıştırılmadı (okuma değil). Plan modunda yalnız okunur ve plan yazılır. Şimdi: " +
    "1) planı yaz — ne yapılacak, hangi sunucuda, hangi kurum playbook'u (playbook-katalog), nasıl doğrulanacak; " +
    "değişiklik varsa uygula.sh sırası (kontrol → ilk → kalan); 2) kullanıcıya göster ve dur. " +
    "Kullanıcı \"yap\" deyince Build'e geçilir ve uygulanır. Aynı işi başka komutla DENEME."
  )
}

/** Okuma/doğrulama mı (true) yoksa değişiklik mi (false) — "kanıtsız bitti" izlemesi için (tamamlanan kabuk komutları).
 *  Okuma = plan modunda serbest olan her komut (kesinOkuma + kit okuma betikleri). uygula.sh ilk/kalan kendi doğrulamasını yapar. */
export function dogrulamaMi(komut: string, cikti: string, dizin: string): boolean {
  if (/\buygula\.sh\s+(ilk|kalan)\b/.test(komut)) return /DOĞRULAMA: GEÇTİ/.test(cikti)
  return planModuKarari(komut, dizin) === undefined || /\buygula\.sh\s+kontrol\b/.test(komut)
}

// Yazılımı başka sunucudan DOSYA KOPYALAYARAK "kurma" (saha 2026-12-23: B300'de sürücü kapalı modülle kuruldu; model iki kez H200'den
// /lib/modules, /usr/lib64/libnvidia*, /usr/bin/nvidia*, /lib/firmware kopyalamayı önerdi). Kopya; paket veritabanını, kurucunun kaydını
// (nvidia-installer), depmod/initramfs'i atlar — sistem tutarsız kalır. rsync/scp'de sunucu argümanı (host:…) varken sistem yazılım yolu.
const SISTEM_YOLU = /(^|[\s:'"])\/(lib|lib64|usr\/(bin|sbin|lib|lib64|libexec|share|local\/(bin|lib))|etc|boot|opt\/nvidia)(\/|\s|$)/
export function kopyaKurulumKarari(komut: string): string | undefined {
  if (!/(^|[\s;&|"'])(rsync|scp)\s/.test(komut)) return undefined
  const argv = komut.split(/\s+/)
  const uzak = argv.some((x) => /^[A-Za-z0-9_.@-]+:\S*/.test(x) && !/^[a-z]+:\/\//.test(x))
  if (!uzak || !argv.some((x) => SISTEM_YOLU.test(" " + x.replace(/^[A-Za-z0-9_.@-]+:/, "")))) return undefined
  return (
    "KOPYA İLE KURULUM YOK: sistem yazılımı (çekirdek modülü, kütüphane, /usr/bin, firmware, /etc) başka sunucudan dosya kopyalanarak " +
    "kurulmaz — paket veritabanı ve kurucu kaydı atlanır, sistem tutarsız kalır. Doğru yol: paket (dnf) ya da üreticinin kurucusu; yanlış " +
    "kurulduysa önce kurucunun kaldırma komutu, sonra doğru seçenekle yeniden kurulum. Çalışan sunucudan yalnız OKU (sürüm, seçenek, log). " +
    "Dosya dağıtımı (indirilen paket/.run) kontrol makinesinden /models gibi veri dizinine ansible copy/rsync ile."
  )
}


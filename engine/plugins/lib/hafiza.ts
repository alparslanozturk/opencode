// İş hafızası (Alp, 2026-11-29): her işin dizininde memory.md — Durum · Sıradaki · Yapılanlar.
// Eklenti iki iş yapar: (1) değişiklik komutu çalışınca işin memory.md'sine satır ekler (model unutsa da kayıt kalır);
// (2) oturumun ilk mesajına bitmemiş işlerin kısa özetini ekler (yeni oturum kaldığı yerden devam eder, bağlam küçük kalır).
// İş dizini düzeni rapor/is-kaydi.py ve ansible/is-envanter.py ile aynı: <kök>/dn/<numara>/ · <kök>/is/<YYYYMMDD>-<etiket>/.
import { appendFileSync, existsSync, readFileSync, readdirSync, statSync, writeFileSync } from "fs"
import { homedir } from "os"
import { basename, join, resolve } from "path"

export const HAFIZA = "memory.md"

/** Kök sırası is-kaydi.py calisma_koku() ile aynı (sade): OPS_CALISMA_KOK → ~/ai/work/opencode (varsa) → çalışma dizini. */
export function calismaKoku(calismaDizini: string, env: NodeJS.ProcessEnv = process.env): string {
  if (env.OPS_CALISMA_KOK) return resolve(env.OPS_CALISMA_KOK.replace(/^~(?=\/|$)/, homedir()))
  const sabit = resolve((env.OPS_SABIT_KOK ?? "~/ai/work/opencode").replace(/^~(?=\/|$)/, homedir()))
  return existsSync(sabit) ? sabit : calismaDizini
}

/**
 * opencode iş kökünün dışında açıldıysa ilk mesaja tek satır not (Alp, 2026-12-09: "başka dizinde açarsam ne değişir?").
 * Değişmeyen: iş dizinleri/hafıza (calismaKoku), yetki. Değişen: oturum listesi (proje kimliği git deposu yoksa dizin yolu —
 * packages/core/src/project.ts) ve kilidin serbest yazma alanı (çalışma dizini). Kök çalışma dizinini kapsıyorsa not yok.
 */
export function disDizinNotu(calismaDizini: string, kok: string): string {
  const cd = resolve(calismaDizini)
  const k = resolve(kok)
  if (cd === k || cd.startsWith(k + "/")) return ""
  return (
    `\n\n[otomatik not — kullanıcı yazmadı] opencode iş kökünün (${k}) dışında açıldı (${cd}). İş dizinleri, hafıza ve envanter ` +
    "yine kökten okunur; ama eski oturumlar bu dizinin listesinde görünmez ve kök altına yazmak onay ister. Kullanıcı farkında " +
    "değilse bir cümleyle söyle (kökte açmak için: cd " + k + " && opencode)."
  )
}

export function hafizaSablonu(ad: string): string {
  return [
    `# Hafıza — ${ad}`,
    "Durum: sürüyor",
    "Sıradaki: verilmedi",
    "",
    "<!-- Durum/Sıradaki: is-kaydi.py durum <iş> --sirada \"…\" [--bitti|--bekliyor] · doğrulama: --dogrulandi \"<komut → çıktı>\" -->",
    "<!-- Notlar ve öğrenilenler README.md'de (is-kaydi.py not). Yapılanlar'ı eklenti yazar. -->",
    "",
    "## Yapılanlar",
    "",
  ].join("\n")
}

/** İşlerin kökü (Alp, 2026-12-10): <çalışma kökü>/isler (dn/, is/, cikti/ altında). Taşınmamış eski düzende (kökte dn/ ya da is/ var,
 *  isler/ yok) çalışma kökünün kendisi — is-kaydi.py / is-envanter.py is_koku ile aynı kural. */
export function isKoku(kok: string): string {
  const d = join(kok, "isler")
  if (existsSync(d) || !["dn", "is"].some((x) => existsSync(join(kok, x)))) return d
  return kok
}

/** Metinde geçen iş yolu ([isler/]dn/<no> ya da [isler/]is/<gün>-<etiket>) → var olan iş dizini (mutlak). */
export function isYoluBul(metin: string, kok: string): string | undefined {
  const re = /(?:^|[\s'"=:(/])((?:dn\/\d{3,})|(?:is\/\d{8}-[A-Za-z0-9._-]+))(?=$|[\s'"/);|&])/g
  const isk = isKoku(kok)
  for (const m of metin.matchAll(re)) {
    const d = join(isk, m[1].replace(/[.]+$/, ""))
    if (existsSync(d) && statSync(d).isDirectory()) return d
  }
  return undefined
}

function zaman(t: Date): string {
  const p = (n: number) => String(n).padStart(2, "0")
  return `${t.getFullYear()}-${p(t.getMonth() + 1)}-${p(t.getDate())} ${p(t.getHours())}:${p(t.getMinutes())}`
}

/** memory.md'ye "Yapılanlar" satırı ekler (yoksa şablonla açar). */
export function yapilanEkle(isDizini: string, komut: string, basarili: boolean, simdi = new Date()): string {
  const yol = join(isDizini, HAFIZA)
  if (!existsSync(yol)) writeFileSync(yol, hafizaSablonu(basename(isDizini)))
  const tek = komut.replace(/\s+/g, " ").trim()
  const kisa = tek.length > 200 ? `${tek.slice(0, 200)} …` : tek
  const satir = `- ${zaman(simdi)}  \`${kisa.replace(/`/g, "'")}\`  · ${basarili ? "çalıştı" : "HATA"} · doğrulama: bekliyor\n`
  const eski = readFileSync(yol, "utf8")
  appendFileSync(yol, (eski.endsWith("\n") ? "" : "\n") + satir)
  return yol
}

export interface AcikIs {
  ad: string
  durum: string
  sirada: string
  degisti: number
}

/** Bitmemiş işler (son `gun` gün içinde memory.md'si değişen), en yeni önce, en çok `azami`. */
export function acikIsler(kok: string, simdi = Date.now(), gun = 14, azami = 5): AcikIs[] {
  const out: AcikIs[] = []
  for (const alt of ["dn", "is"]) {
    const ana = join(isKoku(kok), alt)
    let adlar: string[] = []
    try {
      adlar = readdirSync(ana)
    } catch {
      continue
    }
    for (const ad of adlar) {
      const yol = join(ana, ad, HAFIZA)
      try {
        const st = statSync(yol)
        if (simdi - st.mtimeMs > gun * 86400000) continue
        const m = readFileSync(yol, "utf8")
        const durum = (m.match(/^Durum:\s*(.*)$/m)?.[1] ?? "").trim()
        if (/^bitti\b/i.test(durum)) continue
        out.push({ ad: `${alt}/${ad}`, durum: durum || "?", sirada: (m.match(/^Sıradaki:\s*(.*)$/m)?.[1] ?? "").trim(), degisti: st.mtimeMs })
      } catch {
        continue
      }
    }
  }
  return out.sort((a, b) => b.degisti - a.degisti).slice(0, azami)
}

/** Oturumun ilk mesajına eklenen kısa hatırlatma (kullanıcıya da görünür — gizli değil). */
export function hatirlatma(isler: AcikIs[], kok: string): string {
  if (!isler.length) return ""
  const satirlar = isler.map((i) => `- ${i.ad} (${join(isKoku(kok), i.ad)}) · ${i.durum} · sıradaki: ${(i.sirada || "verilmedi").slice(0, 160)}`)
  return [
    "",
    "",
    `[hafıza — otomatik hatırlatma, kullanıcı yazmadı] Bitmemiş işler (${kok}):`,
    ...satirlar,
    "Kullanıcı bunlardan birine devam istiyorsa önce o işin memory.md'sini oku (is-kaydi.py durum <iş> — parantezdeki dizin geçerli, sabit yol varsayma); istemiyorsa bu listeyi yok say.",
  ].join("\n")
}

const DEVAM = /\b(devam|kald[ıi]ğ[ıi]m[ıi]z|kald[ıi]k|yar[ıi]m kal|nerede kald|s[üu]rd[üu]r)/i

/**
 * Oturumun ilk mesajına ne eklenir (Alp, 2026-12-04: başka işin listesi ilgisiz oturumda kafa karıştırdı — 40001'a devam ederken
 * yalnız dn/40002 göründü). Mesajda var olan bir iş geçiyorsa (dn/<numara> ya da is/<ad>) YALNIZ o iş: memory.md'si ya da "yok"
 * notu. İş geçmiyorsa liste yalnız "devam / kaldığımız yer" isteğinde. Diğer her ilk mesaj: ek yok.
 */
export function hafizaEki(kok: string, metin: string, simdi = Date.now()): string {
  const anilan: string[] = []
  // inceleme 2026-12-07: numara isYoluBul gibi \d{3,}; is/ etiketi büyük/küçük harf duyarsız ve sözcük sınırıyla ; tek sözcüklük etiket ("rhel") yalnız dizin adının tamamı anılınca
  for (const m of metin.matchAll(/(?<![\w])(\d{3,})(?![\w])/g)) if (existsSync(join(isKoku(kok), "dn", m[1]))) anilan.push(`dn/${m[1]}`)
  const kucuk = metin.toLocaleLowerCase("tr")
  try {
    for (const ad of readdirSync(join(isKoku(kok), "is"))) {
      const et = ad.slice(9).toLocaleLowerCase("tr")
      if (et.length < 4) continue
      const kac = et.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")
      if (new RegExp(`(^|[^\\p{L}\\p{N}])${kac}($|[^\\p{L}\\p{N}])`, "u").test(kucuk) && (et.includes("-") || /\d/.test(et) || kucuk.includes(ad.toLocaleLowerCase("tr"))))
        anilan.push(`is/${ad}`)
    }
  } catch {
    // is/ yok
  }
  const tek = [...new Set(anilan)].slice(0, 3)
  if (tek.length) {
    const satirlar = tek.map((ad) => {
      const dizin = join(isKoku(kok), ad)
      try {
        const m = readFileSync(join(dizin, HAFIZA), "utf8")
        const durum = (m.match(/^Durum:\s*(.*)$/m)?.[1] ?? "").trim() || "?"
        const sira = (m.match(/^Sıradaki:\s*(.*)$/m)?.[1] ?? "").trim() || "verilmedi"
        return `- ${ad} (${dizin}) · ${durum} · sıradaki: ${sira.slice(0, 160)}`
      } catch {
        return `- ${ad} (${dizin}) · memory.md yok — README.md ve logs/ oku; işe devam edilecekse \`is-kaydi.py ac\` ile hafızayı başlat`
      }
    })
    return [
      "",
      "",
      `[hafıza — otomatik hatırlatma, kullanıcı yazmadı] Mesajdaki iş:`,
      ...satirlar,
      "Devam ediliyorsa önce o işin memory.md'sini oku (is-kaydi.py durum <iş> — parantezdeki dizin geçerli); her adımdan sonra Sıradaki satırını güncelle.",
    ].join("\n")
  }
  return DEVAM.test(metin) ? hatirlatma(acikIsler(kok, simdi), kok) : ""
}

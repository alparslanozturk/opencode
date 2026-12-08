// itiraz.ts — "bilmiyorsan sor, uydurma" ilkesini metinden koda taşıyan iki görünür hatırlatma (Alp, 2026-12-08).
// Saha olayı: ajan ssh erişimini sshpass + tahmin ettiği parolayla denedi, "parola reddediliyor" dedi; kullanıcı "ben erişiyorum"
// deyince her seferinde yeni bir sebep uydurdu (DNS, IP/hostname), sonra sormadan hosts.ini'yi değiştirmeye kalktı; yarıda kesilen
// IPA/Satellite komutunun sonucunu da "✓" diye raporladı. Kural AGENTS.md'de vardı — uyulmadı. Bu yüzden:
//   (1) kullanıcı bir sonucu sorgularsa mesajın sonuna "önce komut + çıktı, tahmin ayrı, yeni sebep uydurma" notu eklenir;
//   (2) bir araç çağrısı kullanıcı tarafından kesildiyse (session.tool.failed, aborted) sonraki mesaja "çıktısı yok" notu eklenir.
// Notlar kullanıcıya da görünür (gizli talimat değil), kalıcı mesaja yazılır.

// Türkçe küçük harf + sadeleştirme (İ/ı, şapka)
const norm = (s: string) => s.toLocaleLowerCase("tr").replace(/â/g, "a").replace(/î/g, "i").replace(/û/g, "u")

const ITIRAZ_RE = new RegExp(
  [
    "yanl[ıi][sş]",
    "uydur",
    "yan[ıi]lt",
    "hatal[ıi] (bilgi|rapor|sonu[cç])",
    "hata yapt[ıi]n",
    "do[gğ]ru de[gğ]il",
    "[oö]yle de[gğ]il",
    "sorun o de[gğ]il",
    "emin misin",
    "nereden (buldun|[cç][ıi]kard[ıi]n|biliyorsun)",
    "neden .{0,60}(dedin|s[oö]yledin|yazd[ıi]n)",
    "ben (ssh )?(eri[sş]ebiliyorum|eri[sş]iyorum|ba[gğ]lanabiliyorum|ba[gğ]lan[ıi]yorum|giriyorum|girebiliyorum)",
  ].join("|"),
)

export function itirazVar(metin: string): boolean {
  return ITIRAZ_RE.test(norm(metin))
}

export const ITIRAZ_NOTU =
  "\n\n[otomatik hatırlatma — kullanıcı yazmadı] Kullanıcı bir sonucunu sorguluyor. Bu cevapta: 1) Önce o sonuca dayanak olan komutu " +
  "ve çıktısını AYNEN göster (yoksa \"çıktı yok, kanıtsız yazdım\" de). 2) Hangi sözün çıktıya dayanıyor, hangisi tahmin — ayır. " +
  "3) Yeni sebep uydurma; bilmiyorsan \"bilmiyorum\" de ve kullanıcıya sor (erişim yöntemi, parola, ortam bilgisi tahmin edilmez). " +
  "4) Bu cevapta değişiklik yapma (dosya/envanter dahil); düzeltme gerekiyorsa önce öner, onay bekle."

export function itirazEki(metin: string): string {
  return itirazVar(metin) ? ITIRAZ_NOTU : ""
}

/** Kesilen araç olayı: `session.tool.failed` + error.type "aborted" → { sessionID, mesaj } */
export function kesilenArac(event: unknown): { sessionID: string; mesaj: string } | undefined {
  if (typeof event !== "object" || event === null) return
  const v = event as { type?: unknown; data?: unknown }
  if (v.type !== "session.tool.failed" || typeof v.data !== "object" || v.data === null) return
  const d = v.data as { sessionID?: unknown; error?: { type?: unknown; message?: unknown } }
  if (typeof d.sessionID !== "string" || d.error?.type !== "aborted") return
  return { sessionID: d.sessionID, mesaj: typeof d.error.message === "string" ? d.error.message : "Tool execution interrupted" }
}

export function kesilenEki(mesajlar: string[]): string {
  if (!mesajlar.length) return ""
  return (
    `\n\n[otomatik hatırlatma — kullanıcı yazmadı] Önceki turda ${mesajlar.length} araç çağrısı kullanıcı tarafından KESİLDİ ` +
    `(${[...new Set(mesajlar)].join("; ")}). Kesilen çağrının çıktısı YOK: sonucunu yazma, "✓"/tablo üretme. Gerekiyorsa ` +
    "kullanıcıya yeniden çalıştırmayı sor — kesmesinin bir nedeni olabilir."
  )
}

// Döngü kesici (Alp, 2026-12-08). Saha: ajan "Bu çok uzun sürüyor… farklı bir yaklaşım deneyeyim" cümlesini tekrar ederek
// 41 dakika boyunca kullanıcıya dönmeden komut çalıştırdı. Kural AGENTS'ta vardı ("aynı başarısız adımı ikiden fazla deneme"),
// uyulmadı. Kullanıcıdan yeni mesaj gelmeden DONGU_ESIK'ten fazla bash çağrısı → çağrı reddedilir, model durum yazıp sorar.
// Sayaç kullanıcı mesajında (prompt kancası) sıfırlanır. Eşik: OPS_DONGU_ESIK (varsayılan 15).
export const DONGU_ESIK = (() => {
  const n = Number(process.env.OPS_DONGU_ESIK)
  return Number.isInteger(n) && n > 0 ? n : 15
})()

export function donguMesaji(n: number, esik = DONGU_ESIK): string {
  return (
    `[döngü kesici] Kullanıcıdan yeni mesaj gelmeden bu turda ${n}. komutu çağırdın (sınır ${esik}). Bu komut ÇALIŞTIRILMADI. ` +
    "Komut çalıştırmayı bırak ve kullanıcıya kısa yaz: 1) ne arıyordun, 2) hangi komut ne verdi (çıktıdan, aynen; çıktısı " +
    "olmayanı \"sonuç yok\" diye), 3) neyi bilmiyorsun / nerede takıldın, 4) nasıl devam edelim — sor. Aynı işi başka yoldan " +
    "deneme; kullanıcı cevap verince sayaç sıfırlanır."
  )
}

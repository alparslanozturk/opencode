// ipucu.ts — hata anında, aracın sonucunun altına tek satır yön: model hatayı gördüğü anda ne yapacağını okur (kural metnini hatırlaması
// gerekmez). Her satır sahada yaşanmış bir olaydan; yeni olay = yeni satır + test (knowledge/incidents). Genel açıklama buraya yazılmaz.
interface Ipucu { ad: string; desen: RegExp; not: string; komut?: RegExp }

const IPUCLARI: Ipucu[] = [
  { ad: "nvidia-acik-modul", desen: /requires use of the NVIDIA open kernel modules/i,
    not: "Kapalı modül kurulmuş; bu GPU yalnız açık modülle çalışır. Kaldır (--uninstall) → reboot → --kernel-module-type=open ile kur (rhel-gpu-surucu/run-kurulum.md)." },
  { ad: "nvidia-aygit-yok", desen: /No devices were found/i, komut: /nvidia-smi/,
    not: "Sıradaki ölçüm: `dmesg | grep -i nvrm | tail -5; modinfo nvidia | grep -i license` (kapalı/açık modül ayrımı)." },
  { ad: "pause-imaji", desen: /failed to get sandbox image/i,
    not: "Node pause imajını çekemiyor; GPU'lu GPU'suz bütün pod'lar bundan düşer, operator'ı kurcalama. Hatadaki SÜRÜMÜN AYNISI node'a offline yüklenir (3.10 ≠ 3.10.1); kalıcısı config şablonunda pinned_images satırı (rke2-gpu-kurulum §7)." },
  { ad: "arac-yok", desen: /command not found|exit(?:ed)?(?: with)?(?: code| status)?:? ?127\b|Extraction failed/i,
    not: "Büyük olasılıkla eksik bir araç. Disk/RAM/sinyal araştırmadan ÖNCE: betiğin kullandığı araçlar var mı — `command -v tar gzip xz zstd bzip2 awk sed`; hangi satırda düştüğü: `sh -x <betik> 2>&1 | tail -20`." },
  { ad: "bayrak-yok", desen: /unrecognized option|unknown option|invalid option|unknown flag|no such option|unrecognized arguments/i,
    not: "Bu bayrak yok — başka bir bayrak TAHMİN ETME. `<komut> --help 2>&1 | grep -i <sözcük>` ile gerçek adını oku, sonra dene." },
  { ad: "cdn-403", desen: /40[34][^\n]*cdn\.redhat\.com|cdn\.redhat\.com[^\n]*40[34]/i,
    not: "TLS değil, yarım Satellite kaydı (depo internete gidiyor). `subscription-manager identity; grep baseurl /etc/yum.repos.d/redhat.repo | head -2` (rhel-teslim §2)." },
  { ad: "erisim", desen: /Connection timed out|No route to host|UNREACHABLE!/,
    not: "Sunucuya ulaşılamadı: aynı komutu tekrarlama. Bu sunucuyu 'erişilemedi' diye ayır, diğerleriyle sürdür." },
  { ad: "cozulmedi", desen: /Could not resolve host(name)?|Name or service not known/i,
    not: "Ad çözülmüyor: `getent hosts <ad>`; envanterdeki adı/IP'yi kullan, ad uydurma." },
  { ad: "envanter-yok", desen: /Could not match supplied host pattern|no hosts matched|provided hosts list is empty/i,
    not: "Komut HİÇBİR sunucuda çalışmadı. `-i <iş>/hosts.ini` eksik ya da ad envanterde yok; düzelt, yeniden çalıştır." },
]

/** Çıktıdaki ilk bilinen hata → [ad, tek satır not]. Yalnız çıktının sonuna bakılır (uzun log ortasındaki eski hata sayılmaz). */
export function ipucuBul(komut: string, cikti: string): { ad: string; not: string } | undefined {
  // hata aranan komutun kendisi (grep "command not found" …) ipucu üretmesin
  if (/\b(grep|journalctl|rg)\b[^|;]*(not found|timed out|unknown option|resolve host)/i.test(komut)) return undefined
  const son = cikti.slice(-6000)
  const i = IPUCLARI.find((x) => x.desen.test(son) && (!x.komut || x.komut.test(komut)))
  return i && { ad: i.ad, not: `[ipucu] ${i.not}` }
}

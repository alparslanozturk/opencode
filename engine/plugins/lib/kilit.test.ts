// kilit.test.ts — çekirdeğin MOTORDAN BAĞIMSIZ olduğunu gösterir (ADR-0005): opencode kancası, eklenti
// yükleyicisi ya da audit dosyası yok; yalnız girdi → karar. 2.x adaptörü de aynı sözleşmeyi kullanacak.
// Davranışın 2.x adaptörü üzerinden geniş testi ../guvenlik-v2.test.ts'te.
import { describe, expect, test } from "bun:test"
import { aralikAc, bulguOnaysizKomut, kesinOkuma, kilitDenetle, onaysizYetki, yetkiAktif, yetkiSatirlariniOku, type Yetki } from "./kilit"

const workdir = "/tmp/kilit-cekirdek-proje"
const yetkiVer = (metin: string): Yetki => {
  const s = yetkiSatirlariniOku(metin)
  return { tur: s.tur ?? null, cn: s.cn ?? null, krizMetni: false, sunucular: s.sunucular ?? [], zaman: Date.now() }
}

describe("T30: kurulum beyanı harf duyarsız, doğal cümlede de tanınır", () => {
  const beyanlar = [
    "KURULUM",
    "kurulum",
    "Kurulum",
    "kurulum yapacağım",
    "Kurulum yapacağım",
    "KURULUM YAPACAĞIM",
    "bu makinelere kurulum yapacağım",
    "yeni kurulum",
    "Yeni Kurulum",
    "YENİ KURULUM",
    "- **Kurulum** yapıyorum",
    "tamam, kurulum.",
  ]
  for (const m of beyanlar)
    test(`beyan: "${m}"`, () => {
      expect(yetkiSatirlariniOku(`${m}\nsunucular: yeni01`).tur).toBe("KURULUM")
    })
  const degil = ["kurulumu kontrol et", "kurulumda hata var", "kurulum yapmayacağım", "Kurulum yapma", "kurulumcu", "ön-kurulumlar"]
  for (const m of degil)
    test(`beyan DEĞİL: "${m}"`, () => {
      expect(yetkiSatirlariniOku(m).tur).toBeUndefined()
    })
  test("CN ve sunucular satırı da harf duyarsız", () => {
    const s = yetkiSatirlariniOku("cn: chg0012345\nSUNUCULAR: Yeni01, YENI02")
    expect(s.tur).toBe("CN")
    expect(s.cn).toBe("CHG0012345")
    expect(s.sunucular).toEqual(["yeni01", "yeni02"])
  })
  test("kilit kalır: beyan var ama sunucu listesi yoksa değişiklik yine K1", () => {
    const y = yetkiVer("kurulum yapacağım")
    expect(yetkiAktif(y, Date.now())).toBe(false)
    expect(kilitDenetle("bash", { command: "ssh yeni01 'dnf -y install chrony'" }, workdir, y)?.kilit).toBe("K1")
    const y2 = yetkiVer("kurulum yapacağım\nsunucular: yeni01")
    expect(kilitDenetle("bash", { command: "ssh yeni01 'dnf -y install chrony'" }, workdir, y2)).toBeNull()
  })
})

describe("kilit çekirdeği (motordan bağımsız sözleşme)", () => {
  test("salt-okunur komut → karar yok", () => {
    expect(kilitDenetle("bash", { command: "ssh web01 uptime" }, workdir, undefined)).toBeNull()
  })
  test("yetkisiz değişiklik → K1, yetkiyle → serbest, listede olmayan → K1", () => {
    const k = kilitDenetle("bash", { command: "ssh web01 'systemctl restart x'" }, workdir, undefined)
    expect(k?.kilit).toBe("K1")
    const y = yetkiVer("CN: CHG0000100\nsunucular: web01")
    expect(yetkiAktif(y, Date.now())).toBe(true)
    expect(kilitDenetle("bash", { command: "ssh web01 'systemctl restart x'" }, workdir, y)).toBeNull()
    expect(kilitDenetle("bash", { command: "ssh web02 'systemctl restart x'" }, workdir, y)?.mesaj).toContain("web02")
  })
  test("yıkıcı komut yetkiyle de K5, öz-koruma K6", () => {
    const y = yetkiVer("CN: CHG0000101\nsunucular: localhost")
    expect(kilitDenetle("bash", { command: "rm -rf /" }, workdir, y)?.kilit).toBe("K5")
    expect(kilitDenetle("bash", { command: "sed -i s/a/b/ ~/.config/opencode/opencode.json" }, workdir, y)?.kilit).toBe("K6")
    expect(kilitDenetle("bash", { command: "cat ~/.config/opencode/opencode.json" }, workdir, y)).toBeNull()
  })
  test("bilinmeyen araç → karar yok (adaptör yalnız tanıdığı araçları sorar)", () => {
    expect(kilitDenetle("webfetch", { url: "https://x" }, workdir, undefined)).toBeNull()
  })
})

describe("G57: GPU/depolama denetim komutları uzakta salt-okunur, değiştirenler K1", () => {
  const okur = [
    `ssh h200 "nvidia-smi --query-gpu=index,name,power.draw --format=csv"`,
    `ssh h200 "nvidia-smi topo -m"`,
    `ssh h200 "nvidia-smi -q -d PERFORMANCE"`,
    `ssh h200 "nvidia-smi -q | grep -i -A3 fabric"`,
    `ssh h200 "nvidia-smi -i 0 --query-gpu=pci.bus_id --format=csv"`,
    `ssh h200 "nvidia-smi dmon -s pucm -c 10"`,
    `ssh h200 "mdadm --detail /dev/md0"`,
    `ssh h200 "nvme smart-log /dev/nvme0"`,
    `ssh h200 "xfs_info /models"`,
    `ssh h200 "cpupower frequency-info -p"`,
    `ssh w3 "/var/lib/rancher/rke2/bin/crictl ps"`,
    `ssh w3 "vmware-toolbox-cmd stat balloon"`,
  ]
  for (const c of okur) test(`serbest: ${c}`, () => expect(kilitDenetle("bash", { command: c }, workdir, undefined)).toBeNull())
  const degistirir = [
    `ssh h200 "nvidia-smi -pm 1"`,
    `ssh h200 "nvidia-smi -pl 500"`,
    `ssh h200 "nvidia-smi -i 0 -r"`,
    `ssh h200 "nvidia-smi --gpu-reset -i 0"`,
    `ssh h200 "nvidia-smi -mig 1"`,
    `ssh h200 "nvidia-smi -q -f /tmp/x"`,
    `ssh h200 "nvidia-smi mig -cgi 9"`,
    `ssh h200 "nvidia-smi nvlink -r"`,
    `ssh h200 "mdadm --fail /dev/md0 /dev/nvme1n1"`,
    `ssh h200 "nvme format /dev/nvme0"`,
    `ssh h200 "cpupower frequency-set -g performance"`,
    `ssh w3 "crictl rm abc"`,
  ]
  for (const c of degistirir) test(`K1: ${c}`, () => expect(kilitDenetle("bash", { command: c }, workdir, undefined)?.kilit).toBe("K1"))
})

describe("G58: etcdctl / ctr / containerd / json.tool okumaları serbest, değiştirenler K1", () => {
  const okur = [
    `ssh m1 "curl -sk https://r/v3/clusters | python3 -m json.tool | head -50"`,
    `ssh m1 "etcdctl --endpoints https://127.0.0.1:2379 --cacert /a --cert /b --key /c member list -w table"`,
    `ssh m1 "etcdctl endpoint status --cluster -w table"`,
    `ssh m1 "etcdctl get /registry/ --prefix --keys-only"`,
    `ssh m1 "etcdctl get /registry/secrets/default/x"`,
    `ssh m1 "ctr -n k8s.io containers ls"`,
    `ssh m1 "/var/lib/rancher/rke2/bin/containerd --version"`,
  ]
  for (const c of okur) test(`serbest: ${c}`, () => expect(kilitDenetle("bash", { command: c }, workdir, undefined)).toBeNull())
  const degistirir = [
    `ssh m1 "python3 -c 'import os'"`,
    `ssh m1 "python3 -m json.tool in.json out.json"`,
    `ssh m1 "etcdctl put a b"`,
    `ssh m1 "etcdctl defrag"`,
    `ssh m1 "etcdctl snapshot save /tmp/s"`,
    `ssh m1 "etcdctl member remove 123"`,
    `ssh m1 "ctr -n k8s.io images rm x"`,
    `ssh m1 "ctr -n k8s.io tasks kill x"`,
  ]
  for (const c of degistirir) test(`K1: ${c}`, () => expect(kilitDenetle("bash", { command: c }, workdir, undefined)?.kilit).toBe("K1"))
})

describe("G62: uzakta kabuk döngüsü/koşulu — sözdizimi serbest, gövde ayrıca incelenir", () => {
  test("for … openssl … done serbest", () =>
    expect(kilitDenetle("bash", { command: `ssh m1 'for f in /x/*.crt; do printf "%s " "$f"; openssl x509 -enddate -noout -in "$f"; done | sort'` }, workdir, undefined)).toBeNull())
  test("if … then cat … fi serbest", () =>
    expect(kilitDenetle("bash", { command: `ssh m1 'if [ -f x ]; then cat x; fi'` }, workdir, undefined)).toBeNull())
  test("while read … done serbest", () =>
    expect(kilitDenetle("bash", { command: `ssh m1 'while read l; do echo $l; done < /etc/hosts'` }, workdir, undefined)).toBeNull())
  test("döngü gövdesinde değişiklik → K1", () =>
    expect(kilitDenetle("bash", { command: `ssh m1 'for f in a b; do rm -f $f; done'` }, workdir, undefined)?.kilit).toBe("K1"))
})

describe("G67: okuma yanlış alarmları (beceri taraması) serbest, değiştirenler K1", () => {
  const okur = [
    `ssh m1 "/var/lib/rancher/rke2/bin/rke2 certificate check --output table"`,
    `ssh m1 "rke2 secrets-encrypt status"`,
    `ssh m1 "rke2 etcd-snapshot list"`,
    `ssh m1 "rke2 -v | head -1"`,
    `ssh sat "hammer --version"`,
    `ssh sat "hammer host list --search 'os = RedHat'"`,
    `ssh sat "hammer content-view version list --organization Kurum"`,
    `ssh sat "hammer host list --help"`,
    `ssh m1 "sshd -T | grep -i permitrootlogin"`,
    `ssh m1 "sshd -T -C user=root,host=x,addr=1.2.3.4"`,
    `ssh m1 "pidstat -u 1 3"`,
    `ssh m1 "fincore /var/log/messages"`,
    `ssh m1 "dnf check"`,
    `ssh m1 "dnf update --security --assumeno"`,
    `ssh m1 "docker system df"`,
    `ssh m1 "podman volume ls"`,
    `ssh m1 "subscription-manager repos --list-enabled"`,
    `ssh m1 "subscription-manager config"`,
    `ssh m1 "subscription-manager config --list | grep -i hostname"`,
    `ssh m1 "kubectl apply -f x.yaml --dry-run=server"`,
    `ssh m1 "perf report -i /tmp/perf.data --stdio"`,
    `ssh m1 "rtla --help"`,
    `ssh sat "command -v hammer && hammer --version"`,
    `ssh -G web01 | head -3`,
  ]
  for (const c of okur) test(`serbest: ${c}`, () => expect(kilitDenetle("bash", { command: c }, workdir, undefined)).toBeNull())
  const degistirir = [
    `ssh m1 "rke2 certificate rotate"`,
    `ssh m1 "rke2 etcd-snapshot save"`,
    `ssh m1 "rke2 etcd-snapshot prune --snapshot-retention 2"`,
    `ssh m1 "rke2 secrets-encrypt rotate-keys"`,
    `ssh m1 "rke2 token create"`,
    `ssh sat "hammer content-view publish --name x"`,
    `ssh sat "hammer host update --name x --lifecycle-environment Prod"`,
    `ssh sat "hammer repository synchronize --id 3"`,
    `ssh m1 "sshd"`,
    `ssh m1 "sshd -D"`,
    `ssh m1 "dnf update --security"`,
    `ssh m1 "dnf update --assumeno -y"`,
    `ssh m1 "docker system prune -f"`,
    `ssh m1 "podman volume rm x"`,
    `ssh m1 "subscription-manager repos --enable x"`,
    `ssh m1 "subscription-manager config --server.hostname=sat.ornek.local"`,
    `ssh m1 "subscription-manager register --org=O --activationkey=A"`,
    `ssh m1 "kubectl apply -f x.yaml"`,
    `ssh m1 "kubectl apply -f x.yaml --dry-run=none"`,
    `ssh m1 "perf record -o /tmp/p.data -a"`,
    `ssh m1 "ethtool -s eth0 speed 100"`,
    `ssh m1 "./kur.sh --help"`,
    `ssh m1 "shutdown -h"`,
    `ssh m1 "command rm -f /tmp/x"`,
    `ssh web01 'systemctl restart x'`,
  ]
  for (const c of degistirir) test(`K1: ${c}`, () => expect(kilitDenetle("bash", { command: c }, workdir, undefined)?.kilit).toBe("K1"))
})

describe("2026-10-24: IdM / CIS (OpenSCAP) / GPU sürücü okumaları serbest, kurulum ve düzeltme K1", () => {
  const okur = [
    `ssh idm01 "sssctl domain-status idm.ornek.local"`,
    `ssh idm01 "sssctl user-checks -s sshd ali@ornek.local"`,
    `ssh idm01 "sssctl user-checks -a acct -s sudo ali@ornek.local"`,
    `ssh idm01 "sssctl config-check"`,
    `ssh idm01 "ipa hbactest --user=ali@ornek.local --host=web01.idm.ornek.local --service=sshd"`,
    `ssh idm01 "ipa dns-update-system-records --dry-run"`,
    `ssh idm01 "ipa trust-show ornek.local"`,
    `ssh idm01 "ipa server-role-find --role 'AD trust controller'"`,
    `ssh idm01 "ipactl status"`,
    `ssh idm01 "ipa-healthcheck --failures-only"`,
    `ssh idm01 "ipa-cacert-manage list"`,
    `ssh idm01 "getcert list"`,
    `ssh idm01 "getcert list -d /etc/httpd/alias"`,
    `ssh idm01 "getcert list-cas"`,
    `ssh idm01 "ipa-crlgen-manage status"`,
    `ssh web01 "leapp --version"`,
    `ssh web01 "fips-mode-setup --check"`,
    `ssh web01 "cat /var/log/leapp/leapp-report.json"`,
    `ssh idm01 "ipa config-show | grep 'CA renewal'"`,
    `ssh idm01 "ipa topologysegment-find ca"`,
    `ssh idm01 "openssl s_client -connect idm01.idm.ornek.local:636 -showcerts </dev/null"`,
    `ssh web01 "oscap info /usr/share/xml/scap/ssg/content/ssg-rhel10-ds.xml"`,
    `ssh web01 "oscap xccdf eval --profile cis_server_l1 /usr/share/xml/scap/ssg/content/ssg-rhel10-ds.xml"`,
    `ssh web01 "oscap xccdf eval --profile cis --tailoring-file /tmp/t.xml /usr/share/xml/scap/ssg/content/ssg-rhel9-ds.xml | tail -5"`,
    `ssh gpu1 "dkms status"`,
    `ssh gpu1 "dnf module list nvidia-driver"`,
    `ssh gpu1 "dnf versionlock list"`,
    `ssh gpu1 "dnf nvidia-plugin"`,
    `ssh gpu1 "nvidia-ctk --version"`,
    `ssh gpu1 "nvidia-ctk cdi list"`,
    `ssh web01 "authselect current"`,
    `ssh web01 "sudo -l -U ali@ornek.local"`,
    `ssh web01 "sudo -l"`,
    `ssh idm01 "umask"`,
  ]
  for (const c of okur) test(`serbest: ${c}`, () => expect(kilitDenetle("bash", { command: c }, workdir, undefined)).toBeNull())
  const degistirir = [
    `ssh idm01 "sssctl cache-expire -E"`,
    `ssh idm01 "sssctl debug-level 6"`,
    `ssh idm01 "sssctl user-checks -a auth -s sshd ali"`,
    `ssh idm01 "ipa dns-update-system-records"`,
    `ssh idm01 "ipa hbacrule-disable allow_all"`,
    `ssh idm01 "ipa trust-add --type=ad ornek.local --admin x --password"`,
    `ssh idm01 "ipa-adtrust-install"`,
    `ssh idm01 "ipa-server-install --unattended"`,
    `ssh idm01 "ipa-server-certinstall -w /tmp/h.crt /tmp/h.key"`,
    `ssh idm01 "ipactl restart"`,
    `ssh idm01 "ipa-healthcheck --output-file /tmp/hc.json"`,
    `ssh idm01 "getcert resubmit -i 20261025000000"`,
    `ssh idm01 "getcert stop-tracking -i 20261025000000"`,
    `ssh idm01 "ipa-cacert-manage install /tmp/subca.crt"`,
    `ssh idm01 "ipa-cacert-manage delete 'CN=ESKI-SUBCA'"`,
    `ssh idm01 "ipa-certupdate"`,
    `ssh idm01 "ipa-crlgen-manage enable"`,
    `ssh web01 "leapp preupgrade --target 9.8"`,
    `ssh web01 "leapp answer --section check_vdo.confirm=True"`,
    `ssh web01 "leapp upgrade --target 9.8"`,
    `ssh web01 "fips-mode-setup --enable"`,
    `ssh idm01 "ipa config-mod --ca-renewal-master-server idm03.idm.ornek.local"`,
    `ssh idm01 "ipa topologysegment-add domain idm01-to-idm03 --leftnode=idm01.idm.ornek.local --rightnode=idm03.idm.ornek.local"`,
    `ssh web01 "oscap xccdf eval --remediate --profile cis /usr/share/xml/scap/ssg/content/ssg-rhel10-ds.xml"`,
    `ssh web01 "oscap xccdf eval --profile cis --report /tmp/r.html /usr/share/xml/scap/ssg/content/ssg-rhel10-ds.xml"`,
    `ssh gpu1 "dkms build -m nvidia/590.44.01 --force"`,
    `ssh gpu1 "dnf module enable nvidia-driver:580-open"`,
    `ssh gpu1 "dnf versionlock add nvidia*580*"`,
    `ssh gpu1 "nvidia-ctk runtime configure --runtime=containerd"`,
    `ssh web01 "authselect select sssd --force"`,
    `ssh web01 "sudo systemctl -l restart x"`,
    `ssh web01 "sudo -u ali rm -f /etc/x"`,
  ]
  for (const c of degistirir) test(`K1: ${c}`, () => expect(kilitDenetle("bash", { command: c }, workdir, undefined)?.kilit).toBe("K1"))
  test("kurulum araçları bilinen değiştirici: onay sorulur (2026-10-27: K1 = onay ekranı)", () => {
    for (const c of [`ssh idm01 "ipa-adtrust-install --netbios-name=IDM"`, `ssh idm01 "ipa-replica-install"`])
      expect(kilitDenetle("bash", { command: c }, workdir, undefined)?.sor).toBe(true)
  })
})

describe("G67: yetki serbest biçimde de anlaşılır (Alp: 'formatsız verdiğimde anlayabiliyor olması lazım')", () => {
  const oku = (m: string) => yetkiSatirlariniOku(m)
  test("eski biçim aynen", () => {
    const s = oku("CN: CHG0012345\nsunucular: web01, web02")
    expect(s.tur).toBe("CN")
    expect(s.cn).toBe("CHG0012345")
    expect(s.sunucular).toEqual(["web01", "web02"])
  })
  test("tek cümle: change numarası + sunucular", () => {
    const s = oku("CHG0012345 numaralı change ile stlrancherwor07, stlrancherwor08 ve stlrancherwor09 sunucularında çalışacağım")
    expect(s.tur).toBe("CN")
    expect(s.cn).toBe("CHG0012345")
    expect(s.sunucular).toEqual(["stlrancherwor07", "stlrancherwor08", "stlrancherwor09"])
  })
  test("'değişiklik numarası' + boşluklu liste, IP", () => {
    const s = oku("değişiklik numarası 4471230, sunucular 10.0.9.70 10.0.9.108")
    expect(s.cn).toBe("4471230")
    expect(s.sunucular).toEqual(["10.0.9.70", "10.0.9.108"])
  })
  test("CN satırı + alt alta maddeli liste (rakamsız ad dahil)", () => {
    const s = oku("Change: CRQ000123456\nŞu sunucular:\n- srvsatellite\n- splsonatype01\n* web01.kurum.local\n\nlütfen önce kontrol et")
    expect(s.cn).toBe("CRQ000123456")
    expect(s.sunucular).toEqual(["srvsatellite", "splsonatype01", "web01.kurum.local"])
  })
  test("iki change, iki grup sunucu → birleşik yetki", () => {
    const s = oku("CHG0000001: wor01 wor02 sunucuları\nCHG0000002 için db01 sunucusu")
    expect(s.cn).toBe("CHG0000001,CHG0000002")
    expect(s.sunucular).toEqual(["wor01", "wor02", "db01"])
  })
  test("hariç/dışında geçen satır EKLENMEZ, uyarı verir", () => {
    const s = oku("CHG0012345 ile web01 hariç tüm web sunucuları\nsunucular: web02, web03")
    expect(s.sunucular).toEqual(["web02", "web03"])
    expect(s.uyari).toContain("hariç")
  })
  test("CN beyanı olmayan sıradan soru yetki listesini DEĞİŞTİRMEZ", () => {
    const s = oku("web05 sunucusunda disk doldu, bakar mısın?")
    expect(s.tur).toBeUndefined()
    expect(s.sunucular).toBeUndefined()
  })
  test("KRİZ: yapıştırılan maildeki sunucu adları yetki açmaz, yalnız açık liste", () => {
    const mail = "KRİZ\nKonu: web07 ve web08 sunucularında servis kesintisi yaşanıyor, db03 sunucusu da etkilenmiş olabilir. ".repeat(2)
    expect(oku(mail).sunucular).toBeUndefined()
    expect(oku(mail + "\nsunucular: web07").sunucular).toEqual(["web07"])
  })
  test("sürüm, dosya adı, CN numarası sunucu sayılmaz", () => {
    const s = oku("CHG0099999 kapsamında rke2 sunucuları v1.33.13 sürümünden config.yaml ile wor10 node'una")
    expect(s.sunucular).toEqual(["wor10"])
  })
  test("kurulum + serbest liste", () => {
    const s = oku("yeni kurulum yapacağım, stlrancherwor15 ve stlrancherwor16 makinelerine")
    expect(s.tur).toBe("KURULUM")
    expect(s.sunucular).toEqual(["stlrancherwor15", "stlrancherwor16"])
  })
  test("uyarı K1 mesajında görünür", () => {
    const y = yetkiVer("CHG0012345 ile web01 hariç tüm sunucular")
    y.uyari = yetkiSatirlariniOku("CHG0012345 ile web01 hariç tüm sunucular").uyari
    expect(kilitDenetle("bash", { command: "ssh web01 'systemctl restart x'" }, workdir, y)?.mesaj).toContain("hariç")
  })
})

describe("G68: kilidin tanımadığı uzak komut engellenmez, kullanıcıya SORULUR", () => {
  const karar = (c: string, y?: Yetki) => kilitDenetle("bash", { command: c }, workdir, y)
  test("tanınmayan kurum aracı → sor", () => {
    const r = karar(`ssh m1 "seplpkg --platform rhel ls"`)
    expect(r?.kilit).toBe("K1")
    expect(r?.sor).toBe(true)
  })
  test("yerel betik / python betiği uzakta → sor", () => {
    expect(karar(`ssh m1 "/opt/kurum/bin/durum.sh"`)?.sor).toBe(true)
    expect(karar(`ssh m1 "python3 /opt/x/rapor.py"`)?.sor).toBe(true)
  })
  test("bilinen değiştirici → onay sorulur (2026-10-27)", () => {
    for (const c of [`ssh m1 "systemctl restart x"`, `ssh m1 "rm -f /etc/x"`, `ssh m1 "dnf -y install x"`, `ssh m1 "kubectl delete pod x"`,
      `ssh m1 "chronyc makestep"`, `ssh m1 "localectl set-locale LANG=C"`, `ssh m1 "mkfs.xfs /dev/sdb"`])
      expect(karar(c)?.sor).toBe(true)
  })
  test("belirsiz + bilinen değişiklik aynı komutta → onay (2026-10-27)", () => {
    const r = karar(`ssh m1 "durum-araci --x; systemctl restart y"`)
    expect(r?.kilit).toBe("K1")
    expect(r?.sor).toBe(true)
  })
  test("yetki var ve hedef listede → belirsiz de serbest", () => {
    const y = yetkiVer("CN: CHG0000777\nsunucular: m1")
    expect(karar(`ssh m1 "durum-araci --x"`, y)).toBeNull()
  })
  test("yetki var ama hedef listede yok → sor", () => {
    const y = yetkiVer("CN: CHG0000777\nsunucular: m1")
    expect(karar(`ssh m2 "durum-araci --x"`, y)?.sor).toBe(true)
  })
  test("K5 yıkıcı engel; awk system() onay sorar (2026-10-27)", () => {
    expect(karar("rm -rf /")?.kilit).toBe("K5")
    expect(karar(`ssh m1 "awk 'BEGIN{system(\\"id\\")}'"`)?.sor).toBe(true)
    expect(karar(`ssh m1 "awk 'BEGIN{system(\\"id\\")}'"`)?.kilit).toBe("K1")
  })
  test("okuma biçimleri hâlâ serbest: awk yazdırma, chronyc tracking, localectl status", () => {
    for (const c of [`ssh m1 "df -h | awk '{print \\$5}'"`, `ssh m1 "chronyc tracking"`, `ssh m1 "localectl status"`])
      expect(karar(c)).toBeNull()
  })
})

describe("G71: NFS/port teşhisi uzakta okuma — /dev/tcp soket yolu dosya değil", () => {
  const karar = (c: string) => kilitDenetle("bash", { command: c }, workdir, undefined)
  test("bash /dev/tcp port testi ve NFS sorguları serbest", () => {
    for (const c of [
      `ssh m1 "timeout 3 bash -c 'echo >/dev/tcp/nfs01/2049' && echo open || echo closed"`,
      `ssh m1 "timeout 3 bash -c 'exec 3<>/dev/tcp/nfs01/2049 && echo open && exec 3>&-'"`,
      `ssh m1 "echo x > /dev/udp/10.0.0.1/514"`,
      `ssh m1 "showmount -e nfs01; rpcinfo -p nfs01; rpcinfo -s nfs01"`,
      `ssh m1 "mount; mount -l; mount -t nfs,nfs4; findmnt -t nfs,nfs4; nfsstat -m; mountpoint /data; exportfs -v"`,
    ])
      expect(karar(c)).toBeNull()
  })
  test("gerçek bağlama/değişiklik hâlâ K1", () => {
    for (const c of [
      `ssh m1 "mount -t nfs nfs01:/x /mnt"`,
      `ssh m1 "mount -a"`,
      `ssh m1 "mount -o remount,rw /"`,
      `ssh m1 "rpcinfo -d 100003 3"`,
      `ssh m1 "nfsstat -z"`,
      `ssh m1 "exportfs -ra"`,
      `ssh m1 "echo x > /etc/hosts"`,
      `ssh m1 "exec 3<>/var/tmp/x"`,
    ]) {
      const r = karar(c)
      expect(r?.kilit).toBe("K1")
      expect(r?.sor).toBe(true)
    }
  })
})

describe("G73: KRİZ cümle içinde anlaşılır (Alp: 'kriz var deyince … kabul etmesi lazım, illa bir formatta değil')", () => {
  const oku = yetkiSatirlariniOku
  const beyan = ["kriz var", "Kriz var, hemen bakmamız lazım", "şu an KRİZ VAR", "krizdeyiz", "kriz durumundayız",
    "prod'da kriz yaşıyoruz", "acil kriz", "bu bir kriz.", "KRİZ", "kriz: wor14 düşüyor", "Kriz başladı"]
  for (const m of beyan) test(`beyan: "${m}"`, () => expect(oku(m).tur).toBe("KRIZ"))
  const degil = ["kriz yok", "kriz değil bu", "kriz bitti", "kriz mi var?", "geçen haftaki kriz raporunu incele",
    "krizi anlat", "kriz yönetimi dokümanı nerede", "krizin sebebi ne"]
  for (const m of degil) test(`beyan DEĞİL: "${m}"`, () => expect(oku(m).tur).toBeUndefined())
  test("CN aynı mesajdaysa CN geçerli (kriz sözü CN'yi ezmez)", () => {
    expect(oku("kriz var, CHG0012345 ile web01 sunucusunda").tur).toBe("CN")
  })
  test("kısa kriz cümlesindeki sunucular alınır", () => {
    const s = oku("kriz var, stlrancherwor07 ve stlrancherwor14'te xdr kapatılacak")
    expect(s.tur).toBe("KRIZ")
    expect(s.sunucular).toEqual(["stlrancherwor07", "stlrancherwor14"])
  })
  test("kriz cümlesinin altındaki alt alta liste alınır", () => {
    expect(oku("kriz var, şu makinelerde:\nwor07\nwor14").sunucular).toEqual(["wor07", "wor14"])
  })
  test("mail yapıştırılan mesajda serbest adlar alınmaz, kriz metni sayılır", () => {
    const mail = "kriz var\nKonu: web07 ve web08 sunucularında ödeme servisi kesintisi yaşanıyor; db03 sunucusu da etkilenmiş olabilir, toplantıda kararlaştırıldı."
    const s = oku(mail)
    expect(s.tur).toBe("KRIZ")
    expect(s.sunucular).toBeUndefined()
    expect(s.govde).toBeGreaterThanOrEqual(120)
  })
})

describe("G73: düz listeli for döngüsünde hedefler tek tek denetlenir", () => {
  const karar = (c: string, y?: Yetki) => kilitDenetle("bash", { command: c }, workdir, y)
  const dongu = `for ip in 10.0.0.7 10.0.0.8; do echo "=== $ip ==="; timeout 10 ssh -o ConnectTimeout=5 root@$ip "systemctl disable traps_pmd.service 2>&1; systemctl is-enabled traps_pmd.service"; done`
  test("yetki yok → K1, hedefler adıyla (belirsiz değil)", () => {
    const r = karar(dongu)
    expect(r?.kilit).toBe("K1")
    expect(r?.mesaj).toContain("10.0.0.7")
    expect(r?.mesaj).toContain("10.0.0.8")
    expect(r?.mesaj).not.toContain("hedefi belirlenemedi")
  })
  test("yetki listesi döngüdeki tüm hedefleri kapsıyorsa geçer, biri eksikse yalnız o söylenir", () => {
    expect(karar(dongu, yetkiVer("CN: CHG0000777\nsunucular: 10.0.0.7, 10.0.0.8"))).toBeNull()
    const r = karar(dongu, yetkiVer("CN: CHG0000777\nsunucular: 10.0.0.7"))
    expect(r?.mesaj).toContain("listede yok: 10.0.0.8")
  })
  test("okuma döngüsü serbest; liste değişken/komut ikamesiyse hedef belirsiz kalır", () => {
    expect(karar(`for h in m1 m2; do ssh $h "uptime"; done`)).toBeNull()
    expect(karar(`for h in $(cat liste); do ssh $h "systemctl restart x"; done`)?.mesaj).toContain("hedefi belirlenemedi")
    expect(karar(`for h in $HOSTS; do ssh $h "systemctl restart x"; done`)?.mesaj).toContain("hedefi belirlenemedi")
  })
})

describe("G73: aralık yazımı açılır (wor07-14, 10.0.0.127-134)", () => {
  test("ad ve IP aralığı", () => {
    expect(aralikAc("wor07-14")).toEqual(["wor07", "wor08", "wor09", "wor10", "wor11", "wor12", "wor13", "wor14"])
    expect(aralikAc("stlrancherwor07-stlrancherwor09")).toEqual(["stlrancherwor07", "stlrancherwor08", "stlrancherwor09"])
    expect(aralikAc("10.0.0.127-129")).toEqual(["10.0.0.127", "10.0.0.128", "10.0.0.129"])
  })
  test("aralık olmayanlar olduğu gibi", () => {
    for (const t of ["web-01", "wor14-10", "wor01-99999", "rke2-1", "10.0.0.1-300"]) expect(aralikAc(t)).toEqual([t])
  })
  test("kriz cümlesinde aralık", () => {
    expect(yetkiSatirlariniOku("kriz var, wor07-09 arası xdr kapatılacak").sunucular).toEqual(["wor07", "wor08", "wor09"])
    expect(yetkiSatirlariniOku("CHG0012345\nsunucular: 10.0.0.127-128").sunucular).toEqual(["10.0.0.127", "10.0.0.128"])
  })
})

describe("G74: envanter eşlemesi — ad, kısa ad, IP, grup (yetki verildiği anda)", () => {
  const { mkdtempSync, mkdirSync, writeFileSync } = require("fs") as typeof import("fs")
  const { tmpdir } = require("os") as typeof import("os")
  const { join } = require("path") as typeof import("path")
  const { yetkiIsle } = require("./denetim") as typeof import("./denetim")
  const dizin = mkdtempSync(join(tmpdir(), "envanter-"))
  mkdirSync(join(dizin, "ansible", "inventories"), { recursive: true })
  writeFileSync(join(dizin, "ansible", "inventories", "hosts-rke2.ini"), [
    "[rke-nonprod-test-workers]",
    "stlrancherwor07 ansible_host=10.0.9.127",
    "stlrancherwor08 ansible_host=10.0.9.128   # yorum",
    "stlrancherwor14 ansible_host=10.0.9.134",
    "[gpu-workers]",
    "sdlgpuh200w[1:2]",
    "gpuwor07 ansible_host=10.0.8.7",
    "[rke-nonprod-test:children]",
    "rke-nonprod-test-workers",
    "[rke-nonprod-test:vars]",
    "ansible_user=root",
  ].join("\n"))
  const ver = (metin: string) => {
    const m = new Map<string, Yetki>()
    yetkiIsle(m, "s", metin, Date.now(), dizin)
    return m.get("s")!
  }
  const karar = (c: string, y: Yetki) => kilitDenetle("bash", { command: c }, dizin, y)
  test("adla yetki → IP ile komut geçer", () => {
    const y = ver("kriz var, stlrancherwor07 ve stlrancherwor14'te xdr kapatılacak")
    expect(karar(`ssh root@10.0.9.127 "systemctl disable traps_pmd"`, y)).toBeNull()
    expect(karar(`ssh root@10.0.9.134 "systemctl disable traps_pmd"`, y)).toBeNull()
    expect(karar(`ssh root@10.0.9.128 "systemctl disable traps_pmd"`, y)?.mesaj).toContain("10.0.9.128")
  })
  test("IP ile yetki → adla komut geçer", () => {
    const y = ver("CHG0012345 ile 10.0.9.128 sunucusunda")
    expect(karar(`ssh stlrancherwor08 "systemctl restart x"`, y)).toBeNull()
  })
  test("kısa ad + aralık: wor07-08 → stlrancherwor07/08 (gpuwor07 değil — tek eşleşme şartı)", () => {
    const y = ver("kriz var, wor13-14 ve wor08 makinelerinde")
    expect(karar(`ssh 10.0.9.134 "systemctl restart x"`, y)).toBeNull()
    expect(karar(`ssh stlrancherwor08 "systemctl restart x"`, y)).toBeNull()
    expect(y.envanterNotu).toContain("wor13")
    const y2 = ver("kriz var, wor07 sunucusunda")
    expect(y2.envanterNotu).toContain("birden çok")
    expect(karar(`ssh 10.0.9.127 "systemctl restart x"`, y2)?.kilit).toBe("K1")
  })
  test("grup adı → üyeler (children dahil); for döngüsüyle IP'ler", () => {
    const y = ver("CHG0012345 sunucular: rke-nonprod-test")
    expect(karar(`for ip in 10.0.9.127 10.0.9.128 10.0.9.134; do ssh root@$ip "systemctl disable traps_pmd"; done`, y)).toBeNull()
    expect(karar(`ssh 10.0.8.7 "systemctl restart x"`, y)?.kilit).toBe("K1")
  })
  test("ansible aralık deseni açılır", () => {
    const y = ver("CHG0012345 sunucular: gpu-workers")
    expect(karar(`ssh sdlgpuh200w2 "systemctl restart x"`, y)).toBeNull()
  })
  test("yetkiden SONRA envanter değişirse verilmiş yetki genişlemez", () => {
    const y = ver("CHG0012345 sunucular: stlrancherwor07")
    writeFileSync(join(dizin, "ansible", "inventories", "ek.ini"), "stlrancherwor07 ansible_host=10.0.9.99\n")
    expect(karar(`ssh 10.0.9.99 "systemctl restart x"`, y)?.kilit).toBe("K1")
  })
})

describe("G78: 'kiriz' yazım hatası ve yalın '07-14' aralığı (Alp: 'kiriz var şu 2 komudu 07-14 arasında çalıştır')", () => {
  const { mkdtempSync, mkdirSync, writeFileSync } = require("fs") as typeof import("fs")
  const { tmpdir } = require("os") as typeof import("os")
  const { join } = require("path") as typeof import("path")
  const { yetkiIsle } = require("./denetim") as typeof import("./denetim")
  test("kiriz / krıız / kirizdeyiz beyan; 'kırız' gibi başka sözcük değil", () => {
    for (const m of ["kiriz var şu 2 komudu 07-14 arasında çalıştır", "KİRİZ VAR", "kirizdeyiz", "kriiz var"])
      expect(yetkiSatirlariniOku(m).tur).toBe("KRIZ")
    for (const m of ["bardakları kırız", "kiriz yok", "kiriz."]) expect(yetkiSatirlariniOku(m).tur).toBeUndefined()
  })
  const dizin = mkdtempSync(join(tmpdir(), "envanter-g78-"))
  mkdirSync(join(dizin, "ansible", "inventories"), { recursive: true })
  writeFileSync(join(dizin, "ansible", "inventories", "hosts-rke2.ini"), [
    "[test]", ...Array.from({ length: 14 }, (_, i) => `stlrancherwor${String(i + 1).padStart(2, "0")} ansible_host=10.0.9.${121 + i}`),
    "stlranchermas01", "stlranchermas02", "[gpu]", "sdlgpuworker1", "sdlgpuworker2",
  ].join("\n"))
  const ver = (metin: string) => {
    const m = new Map<string, Yetki>()
    yetkiIsle(m, "s", metin, Date.now(), dizin)
    return m.get("s")!
  }
  const karar = (c: string, y: Yetki) => kilitDenetle("bash", { command: c }, dizin, y)
  test("'07-14' → tek önek stlrancherwor07…14; adla ve IP ile geçer, 06 ve mas01 geçmez", () => {
    const y = ver("kiriz var şu 2 komudu 07-14 arasında çalıştır. /usr/lib/symantec/stop.sh\nsystemctl stop traps_pmd.service")
    expect(y.tur).toBe("KRIZ")
    expect(y.envanterNotu).toContain("stlrancherwor07…stlrancherwor14")
    expect(karar(`ssh stlrancherwor07 "systemctl stop traps_pmd.service"`, y)).toBeNull()
    expect(karar(`ssh root@10.0.9.134 "systemctl stop traps_pmd.service"`, y)).toBeNull()
    expect(karar(`ssh stlrancherwor06 "systemctl stop traps_pmd.service"`, y)?.kilit).toBe("K1")
    expect(karar(`ssh stlranchermas01 "systemctl stop traps_pmd.service"`, y)?.kilit).toBe("K1")
  })
  test("aralığı eksiksiz karşılayan önek yoksa hiçbir host açılmaz", () => {
    const y = ver("kriz var 01-02 arasında")
    // stlrancherwor01-02 ve stlranchermas01-02 ikisi de tutar → belirsiz, genişletilmez
    expect(y.envanterNotu).toContain("birden çok")
    expect(karar(`ssh stlrancherwor01 "systemctl stop x"`, y)?.kilit).toBe("K1")
    const y2 = ver("kriz var 13-16 arasında")
    expect(y2.envanterNotu).toContain("envanterde yok")
  })
  test("K1 mesajı ajana atlatma denemesini yasaklar", () => {
    const y = ver("kriz var 07-08 arasında")
    expect(karar(`ssh stlrancherwor09 "systemctl stop x"`, y)?.mesaj).toContain("başka yazımla deneme")
  })
})

describe("G82: secret'tan sertifika okuma (base64 -d) uzakta okuma", () => {
  test("base64 -d | openssl x509 serbest; base64 > dosya K1", () => {
    const k = (c: string) => kilitDenetle("bash", { command: c }, workdir, undefined)
    expect(k(`ssh m1 "kubectl -n cattle-system get secret tls-rancher-ingress -o jsonpath='{.data.tls\\.crt}' | base64 -d | openssl x509 -noout -issuer -enddate"`)).toBeNull()
    expect(k(`ssh m1 "base64 -d /tmp/a > /etc/x"`)?.kilit).toBe("K1")
  })
})

describe("G92: döngü değişkeni komut ikamesinin içinde — result=$(ssh root@x.$ip …)", () => {
  const karar = (c: string, y?: Yetki) => kilitDenetle("bash", { command: c }, workdir, y)
  test("okuma serbest, değişiklik hedefleri adıyla", () => {
    expect(karar(`for ip in 70 108; do r=$(ssh root@10.0.9.$ip "uptime; nproc"); echo "$ip $r"; done`)).toBeNull()
    const r = karar(`for ip in 70 108; do r=$(ssh root@10.0.9.$ip "systemctl restart x"); done`)
    expect(r?.mesaj).toContain("10.0.9.108")
    expect(r?.mesaj).not.toContain("belirlenemedi")
  })
})

describe("G96: okuma çalışmalı — wipefs listeleme, $(( )) aritmetiği, case…esac desenleri (Alp, 2026-10-22)", () => {
  const k = (c: string) => kilitDenetle("bash", { command: c }, workdir, undefined)
  test("wipefs: seçeneksiz / -n / --no-act okuma; -a, -o, -af yetkisiz engel (yetkiyle onay — 'Disk yıkıcı')", () => {
    expect(k(`ssh m1 "wipefs -n /dev/sdb"`)).toBeNull()
    expect(k(`ssh m1 "wipefs /dev/sdb"`)).toBeNull()
    expect(k(`wipefs --no-act -a /dev/sdb`)).toBeNull()
    expect(k(`ssh m1 'for d in $(lsblk -dn -o NAME); do wipefs -n /dev/$d; done'`)).toBeNull()
    for (const c of [`ssh m1 "wipefs -a /dev/sdb"`, `wipefs --all /dev/sdb`, `ssh m1 "wipefs -o 0x438 /dev/sdb"`, `ssh m1 "wipefs -af /dev/sdb"`])
      expect(k(c)?.kilit).toBe("K5")
  })
  test("$(( … )) aritmetik okuma; içindeki ikame yine denetlenir", () => {
    expect(k(`ssh m1 'echo s=$(( ($(date +%s) - $(stat -c %Y /etc/hosts)) / 3600 ))'`)).toBeNull()
    expect(k(`ssh m1 'echo $(( $(systemctl restart sshd) + 1 ))'`)?.kilit).toBe("K1")
    expect(k("ssh m1 'echo $(( 1 + `reboot` ))'")?.kilit).toBe("K1")
  })
  test("case…esac: desenler komut değil; dal gövdesi ve desen/başlık ikamesi denetlenir", () => {
    expect(k(`ssh m1 'needs-restarting -r >/dev/null 2>&1; r=$?; echo x=$(case $r in 0) echo hayir;; 1) echo EVET;; *) echo "b$r";; esac)'`)).toBeNull()
    expect(k(`ssh m1 'case $(uname -r) in *el9*) uptime;; *) df -h;; esac'`)).toBeNull()
    expect(k(`ssh m1 'case x in x) rm -rf /var/lib/kubelet;; esac'`)?.kilit).toBe("K1")
    expect(k(`ssh m1 'case $(systemctl stop rke2-agent) in *) echo;; esac'`)?.kilit).toBe("K1")
  })
})

describe("G97: find -exec <okuma> okumadır (etcd incelemesi — Alp: 'gerçekten değişiklik yapıyor mu?')", () => {
  const k = (c: string) => kilitDenetle("bash", { command: c }, workdir, undefined)
  test("-exec ls/stat/md5sum {} \\; ve {} + serbest", () => {
    expect(k(`ssh m1 'ps -eo pid,args | grep etcd | grep -v grep; echo "---"; ls -lah /var/lib/rancher/rke2/server/db/etcd/member/snap/; find /var/lib/rancher/rke2/server/db/etcd/member -type f -exec ls -lah {} \\; 2>&1 | head -20'`)).toBeNull()
    expect(k(`ssh m1 'find /var/lib/x -type f -exec ls -lah {} +'`)).toBeNull()
    expect(k(`ssh m1 'find /etc -name "*.conf" -exec md5sum {} \\; -exec stat -c %y {} \\;'`)).toBeNull()
  })
  test("-delete, -fprint, -exec rm, -exec sh -c değişiklik", () => {
    expect(k(`ssh m1 'find /var/lib/x -delete'`)?.kilit).toBe("K1")
    expect(k(`ssh m1 'find /var/lib/x -fprint /tmp/liste'`)?.kilit).toBe("K1")
    expect(k(`ssh m1 'find /var/lib/x -name "*.log" -exec rm {} \\;'`)?.kilit).toBe("K1")
    expect(k(`ssh m1 'find /var/lib/x -exec sh -c "systemctl restart x" \\;'`)?.kilit).toBe("K1")
  })
})


describe("G98: 'kriz durumu evet sadece onu restart et' — ajanın önerdiği sunucular: satırı onayla yetki olur; IP'siz envanter adı çözülür", () => {
  const d = require("./denetim") as typeof import("./denetim")
  const mesajlar = (asistan: string, kullanici: string) => [
    { role: "user", content: [{ type: "text", text: "rke2-server neden çöküyor?" }] },
    { role: "assistant", content: [{ type: "text", text: asistan }] },
    { role: "user", content: [{ type: "text", text: kullanici }] },
  ]
  const oneri = "Öneri: restart edeyim mi?\n\nCN: CHGXXXXXX (varsa)\nsunucular: ornekmas01\n\nCN varsa yaz, yoksa kriz durumu beyanında bulun."
  test("onay + önceki mesajdaki sunucular: satırı → yetki; başka sunucu K1", () => {
    const m = new Map<string, Yetki>()
    const kul = "kriz durumu evet sadece onu restart et."
    expect(d.yetkiIsle(m, "s", kul, Date.now())).toContain("yetki bekliyor")
    expect(d.oneriyleTamamla(m, "s", d.sonAsistanMetni(mesajlar(oneri, kul)), Date.now())).toContain("ornekmas01")
    const y = m.get("s")!
    expect(yetkiAktif(y, Date.now())).toBe(true)
    expect(kilitDenetle("bash", { command: "ssh root@ornekmas01 'systemctl restart rke2-server'" }, workdir, y)).toBeNull()
    expect(kilitDenetle("bash", { command: "ssh root@ornekmas02 'systemctl restart rke2-server'" }, workdir, y)?.kilit).toBe("K1")
  })
  test("önceki mesajda sunucular: satırı yoksa açılmaz; metindeki başka ad yetki vermez", () => {
    const m = new Map<string, Yetki>()
    d.yetkiIsle(m, "s", "kriz var evet onu yap", Date.now())
    expect(d.oneriyleTamamla(m, "s", "ornekmas01'de rke2-server çöküyor, restart edeyim mi?", Date.now())).toContain("satırı yok")
    expect(m.get("s")!.sunucular.length).toBe(0)
  })
  test("10 dakikadan eski onay düşer; onay ifadesi yoksa bekleme kurulmaz", () => {
    const m = new Map<string, Yetki>()
    const t0 = Date.now()
    d.yetkiIsle(m, "s", "kriz var, evet", t0)
    expect(d.oneriyleTamamla(m, "s", "sunucular: ornekmas01", t0 + 11 * 60 * 1000)).toBeNull()
    const m2 = new Map<string, Yetki>()
    d.yetkiIsle(m2, "s", "kriz var", t0)
    expect(m2.get("s")?.oneriBekliyor).toBeUndefined()
  })
  test("IP'siz envanter kaydı: yetki anında ad çözümlemesi (getent) ad → IP ekler", () => {
    const { mkdirSync, writeFileSync } = require("fs")
    const dz = workdir + "-g98"
    mkdirSync(dz + "/ansible/inventories", { recursive: true })
    writeFileSync(dz + "/ansible/inventories/hosts-rke2.ini", "[rke-ornek-sas]\nornekmas01\n")
    const y: Yetki = { tur: "KRIZ", cn: null, krizMetni: false, sunucular: ["ornekmas01"], zaman: Date.now() }
    d.envanterEsle(y, dz, (x) => (x === "ornekmas01" ? ["10.0.4.135", "ornekmas01.kurum.local"] : []))
    expect(y.envanterNotu).toContain("ad çözümleme")
    expect(kilitDenetle("bash", { command: "ssh root@10.0.4.135 'systemctl restart rke2-server'" }, dz, y)).toBeNull()
    expect(kilitDenetle("bash", { command: "ssh root@10.0.4.136 'systemctl restart rke2-server'" }, dz, y)?.kilit).toBe("K1")
  })
})


describe("Disk yıkıcı (mkfs, wipefs -a, dd/> blok aygıt, blkdiscard, sgdisk --zap): yetki + her komutta onay (Alp, 2026-10-22)", () => {
  const y: Yetki = { tur: "CN", cn: "CHG0000001", krizMetni: false, sunucular: ["web01", "localhost"], zaman: Date.now() }
  const k = (c: string, yt?: Yetki) => kilitDenetle("bash", { command: c }, workdir, yt)
  test("yetki yok → yıkıcı disk ONAYI (K5 sor, 2026-10-27)", () => {
    const r = k(`ssh web01 'mkfs.xfs /dev/sdb'`)
    expect(r?.kilit).toBe("K5")
    expect(r?.sor).toBe(true)
    expect(r?.mesaj).toContain("YIKICI DİSK")
  })
  test("yetki + hedef listede → engel değil, ONAY sorusu (her komutta)", () => {
    for (const c of [`ssh web01 'mkfs.xfs /dev/sdb'`, `ssh web01 'wipefs -a /dev/sdb'`, `ssh web01 'dd if=/dev/zero of=/dev/sdb bs=1M count=10'`,
      `ssh web01 'echo x > /dev/sdb'`, `ssh web01 'blkdiscard /dev/sdb'`, `ssh web01 'sgdisk --zap-all /dev/sdb'`, `mkfs.ext4 /dev/sdc`,
      `ansible web01 -m shell -a 'wipefs -a /dev/sdb'`]) {
      const r = k(c, y)
      expect(r?.sor).toBe(true)
      expect(r?.mesaj).toContain("ONAY: YIKICI DİSK")
    }
  })
  test("hedef listede değil → yıkıcı disk ONAYI (2026-10-27)", () => {
    const r = k(`ssh web02 'mkfs.xfs /dev/sdb'`, y)
    expect(r?.kilit).toBe("K5")
    expect(r?.sor).toBe(true)
  })
  test("felaket sınıfı yetkiyle de K5 kalır (sorulmaz)", () => {
    for (const c of [`ssh web01 'rm -rf /'`, `kill -9 -1`, `git push --force origin main`, `ssh web01 'chmod -R 777 /'`]) {
      const r = k(c, y)
      expect(r?.kilit).toBe("K5")
      expect(r?.sor).toBeFalsy()
    }
  })
  test("aynı komutta felaket + disk → K5 engel", () => {
    expect(k(`ssh web01 'mkfs.xfs /dev/sdb; rm -rf /'`, y)?.sor).toBeFalsy()
  })
})

describe("G100: CN ve sunucu listesi ayrı mesajlarda — 'bir cümlede ikisini vermek zorunda mıyım?'", () => {
  const d = require("./denetim") as typeof import("./denetim")
  const ssh = (h: string) => ({ command: `ssh root@${h} 'systemctl restart nginx'` })
  test("önce CN, sonra alt alta yalın liste → yetki", () => {
    const m = new Map<string, Yetki>()
    const t0 = Date.now()
    expect(d.yetkiIsle(m, "s", "Çalışmamızda değişiklik var, numarası CHG0012345", t0)).toContain("yetki eksik")
    expect(d.yetkiIsle(m, "s", "stlweb01\nstlweb02\n10.0.0.13", t0 + 60_000)).toContain("ayrı mesajda")
    const y = m.get("s")!
    expect(y.cn).toBe("CHG0012345")
    expect(kilitDenetle("bash", ssh("stlweb02"), workdir, y)).toBeNull()
    expect(kilitDenetle("bash", ssh("10.0.0.13"), workdir, y)).toBeNull()
    expect(kilitDenetle("bash", ssh("stlweb09"), workdir, y)?.kilit).toBe("K1")
  })
  test("başlıklı / numaralı / envanter yapıştırması liste sayılır", () => {
    expect(yetkiSatirlariniOku("Sunucu listesi:\n1. stlweb01\n2. stlweb02").adaylar).toEqual(["stlweb01", "stlweb02"])
    expect(yetkiSatirlariniOku("stlweb01 ansible_host=10.0.0.11\nstlweb02 ansible_host=10.0.0.12").adaylar).toEqual([
      "stlweb01", "10.0.0.11", "stlweb02", "10.0.0.12",
    ])
    expect(yetkiSatirlariniOku("wor07-09").adaylar).toEqual(["wor07", "wor08", "wor09"])
  })
  test("liste olmayan mesaj aday değildir", () => {
    for (const t of ["evet", "tamam devam et", "stlweb01 hariç hepsi", "stlweb01'de disk dolu mu bak", "nginx.conf'u oku"])
      expect(yetkiSatirlariniOku(t).adaylar).toBeUndefined()
  })
  test("önce liste, sonra sunucusuz CN → listeye uygulanır; liste tek başına yetki değildir", () => {
    const m = new Map<string, Yetki>()
    const t0 = Date.now()
    expect(d.yetkiIsle(m, "s", "stlweb01, stlweb02", t0)).toContain("aday")
    expect(yetkiAktif(m.get("s"), t0)).toBe(false)
    expect(d.yetkiIsle(m, "s", "bu sunucularda CHG0012345 ile değişiklik yapacağız", t0 + 60_000)).toContain("önceki mesajda")
    const y = m.get("s")!
    expect(kilitDenetle("bash", ssh("stlweb01"), workdir, y)).toBeNull()
  })
  test("önceden verilen aday hedef, aynı session içinde daha sonra gelen yetkiye uygulanır", () => {
    const m = new Map<string, Yetki>()
    const t0 = Date.now()
    d.yetkiIsle(m, "s", "stlweb01\nstlweb02", t0)
    d.yetkiIsle(m, "s", "CN CHG0012345", t0 + 31 * 60_000)
    expect(m.get("s")!.sunucular).toEqual(["stlweb01", "stlweb02"])
    const m2 = new Map<string, Yetki>()
    d.yetkiIsle(m2, "s", "CN CHG0012345", t0)
    d.yetkiIsle(m2, "s", "stlweb05 sunucusunda disk dolu mu", t0 + 40 * 60_000)
    expect(m2.get("s")!.sunucular).toEqual(["stlweb05"])
    d.yetkiIsle(m2, "s", "stlweb05\nstlweb06", t0 + 41 * 60_000)
    expect(m2.get("s")!.sunucular).toEqual(["stlweb05"])
  })
  test("dolu yetkinin listesini yalın liste sessizce değiştirmez", () => {
    const m = new Map<string, Yetki>()
    const t0 = Date.now()
    d.yetkiIsle(m, "s", "CHG0012345 ile stlweb01 sunucusunda", t0)
    d.yetkiIsle(m, "s", "stlweb07\nstlweb08", t0 + 60_000)
    expect(m.get("s")!.sunucular).toEqual(["stlweb01"])
  })
})

describe("G101: iş envanteri (hosts-<CN>-<tarih>.ini) ad ↔ IP eşlemesine kaynak olmaz", () => {
  test("tarihli kopyalar atlanır, ana envanter okunur", () => {
    const { mkdirSync, writeFileSync } = require("fs")
    const { envanterDosyalari, IS_DESEN } = require("./envanter") as typeof import("./envanter")
    const dz = workdir + "-g101"
    mkdirSync(dz + "/ansible/inventories", { recursive: true })
    for (const f of ["hosts.ini", "hosts-rke2.ini", "hosts-dn29000-20261022-1430.ini", "hosts-20261022-dn29000.ini", "hosts-kriz-20261022.ini"])
      writeFileSync(`${dz}/ansible/inventories/${f}`, "[g]\nx01\n")
    expect(envanterDosyalari(dz).map((d) => d.split("/").pop()).sort()).toEqual(["hosts-rke2.ini", "hosts.ini"])
    expect(IS_DESEN.test("hosts-rke2.ini")).toBe(false)
  })
  test("dn/<numara>/ ve is/<gün>-<etiket>/ iş dizini (ansible/ altında da) kaynak olmaz", () => {
    const { mkdirSync, writeFileSync } = require("fs")
    const { envanterDosyalari } = require("./envanter") as typeof import("./envanter")
    const dz = workdir + "-g101dn"
    mkdirSync(dz + "/ansible/inventories", { recursive: true })
    mkdirSync(dz + "/ansible/dn/29000", { recursive: true })
    mkdirSync(dz + "/dn/29001", { recursive: true })
    writeFileSync(dz + "/ansible/inventories/hosts.ini", "[g]\nx01\n")
    writeFileSync(dz + "/ansible/dn/29000/hosts.ini", "[g]\nx01 ansible_host=10.0.5.99\n")
    writeFileSync(dz + "/ansible/dn/29000/hosts-stl.ini", "[g]\nx02\n")
    writeFileSync(dz + "/dn/29001/hosts.ini", "[g]\nx03\n")
    // is/<gün>-<etiket>/: CN'siz iş dizini (Alp, 2026-11-23) — o da kaynak değil
    mkdirSync(dz + "/is/20261123-kriz-elektrik", { recursive: true })
    writeFileSync(dz + "/is/20261123-kriz-elektrik/hosts.ini", "[g]\nx04 ansible_host=10.0.5.98\n")
    expect(envanterDosyalari(dz).map((d) => d.slice(dz.length))).toEqual(["/ansible/inventories/hosts.ini"])
  })
})

describe("G101: --limit'siz ansible-playbook — hedef -i ile verilen (iş) envanterinin host'ları", () => {
  const { mkdirSync, writeFileSync } = require("fs")
  const dz = workdir + "-g101pb"
  mkdirSync(dz + "/ansible/inventories", { recursive: true })
  mkdirSync(dz + "/ansible/playbooks", { recursive: true })
  writeFileSync(dz + "/ansible/playbooks/12-cert.yaml", "- hosts: all\n  tasks:\n    - ansible.builtin.copy:\n        dest: /etc/x.crt\n        content: abc\n")
  writeFileSync(dz + "/ansible/inventories/hosts-dn29000-20261022-1430.ini",
    "[google-captcha-cert]\nsdlaiworker01 ansible_host=10.0.5.11\nsdlaiworker02 ansible_host=10.0.5.12\n")
  writeFileSync(dz + "/ansible/inventories/hosts-kotu-20261022-1430.ini", "[g]\nsdlaiworker01 ansible_host=10.0.5.99\n")
  writeFileSync(dz + "/ansible/inventories/hosts-grupvars-20261022-1430.ini", "[g]\nsdlaiworker01\n[g:vars]\nansible_host=10.0.5.99\n")
  const y = (s: string[]): Yetki => ({ tur: "CN", cn: "dn29000", krizMetni: false, sunucular: s, zaman: Date.now(), esler: s })
  const pb = (inv: string) => ({ command: `cd ansible && ansible-playbook -i inventories/${inv} playbooks/12-cert.yaml` })
  test("envanterdeki ad + IP yetkideyse geçer", () => {
    const yy = y(["sdlaiworker01", "sdlaiworker02", "10.0.5.11", "10.0.5.12"])
    expect(kilitDenetle("bash", pb("hosts-dn29000-20261022-1430.ini"), dz, yy)).toBeNull()
  })
  test("envanterde yetkisiz host / yetkili ada başka IP / grup vars'ta ansible_host → K1", () => {
    expect(kilitDenetle("bash", pb("hosts-dn29000-20261022-1430.ini"), dz, y(["sdlaiworker01", "10.0.5.11"]))?.kilit).toBe("K1")
    expect(kilitDenetle("bash", pb("hosts-kotu-20261022-1430.ini"), dz, y(["sdlaiworker01", "10.0.5.11"]))?.kilit).toBe("K1")
    expect(kilitDenetle("bash", pb("hosts-grupvars-20261022-1430.ini"), dz, y(["sdlaiworker01", "10.0.5.99"]))?.kilit).toBe("K1")
  })
  test("-i yok (ansible.cfg = ana envanter) ve --limit yok → K5 (Alp 2026-12-01)", () => {
    const yy = y(["sdlaiworker01", "10.0.5.11"])
    const r = kilitDenetle("bash", { command: "cd ansible && ansible-playbook playbooks/12-cert.yaml" }, dz, yy)
    expect(r?.kilit).toBe("K5")
    expect(r?.mesaj).toContain("ana envanter")
  })
  test("ana envanter + -l → K1 (onay), ana envanter limitsiz → K5", () => {
    writeFileSync(dz + "/ansible/inventories/hosts.ini", "[g]\nsdlaiworker01 ansible_host=10.0.5.11\nsdlaiworker02 ansible_host=10.0.5.12\n")
    expect(kilitDenetle("bash", pb("hosts.ini"), dz, undefined)?.kilit).toBe("K5")
    expect(kilitDenetle("bash", { command: "cd ansible && ansible-playbook -i inventories/hosts.ini playbooks/12-cert.yaml -l sdlaiworker01" }, dz, undefined)?.kilit).toBe("K1")
    expect(kilitDenetle("bash", { command: "cd ansible && ansible-playbook -i inventories/hosts.ini playbooks/12-cert.yaml --limit=sdlaiworker01" }, dz, y(["sdlaiworker01", "10.0.5.11"]))).toBeNull()
    expect(kilitDenetle("bash", { command: "cd ansible && ansible-playbook -i inventories/hosts.ini playbooks/12-cert.yaml --list-hosts" }, dz, undefined)).toBeNull()
  })
})

describe("G124 §1c: standart çalıştırma (log öneki, iş envanteri, -l adlar/joker)", () => {
  const { mkdirSync, writeFileSync, readFileSync } = require("fs")
  const dz = workdir + "-g124std"
  mkdirSync(dz + "/dn/29000/logs", { recursive: true })
  writeFileSync(dz + "/dn/29000/hosts.ini", "[is_ek]\nsxl01\nsxl02\nsxl03\n[stl_sxl]\nsxl01\nsxl02\nsxl03\n")
  writeFileSync(dz + "/dn/29000/01-reboot.yaml",
    readFileSync(`${import.meta.dir}/../../../knowledge/skills/approved/ansible/sablon/reboot.yaml`, "utf8").replaceAll("<numara>", "29000"))
  const y = (s: string[]): Yetki => ({ tur: "CN", cn: "29000", krizMetni: false, sunucular: s, zaman: Date.now(), esler: s })
  const env = "ANSIBLE_LOG_PATH=dn/29000/logs/01-reboot.log ANSIBLE_TASK_TIMEOUT=1800 ANSIBLE_RETRY_FILES_ENABLED=1 ANSIBLE_RETRY_FILES_SAVE_PATH=dn/29000/logs"
  const k = (l: string, yy?: Yetki) => kilitDenetle("bash", { command: `${env} ansible-playbook -i dn/29000/hosts.ini dn/29000/01-reboot.yaml ${l} -T 10` }, dz, yy)
  test("şablon reboot playbook'u değişiklik sayılır (yetkisiz → onay)", () => expect(k("-l sxl01")?.kilit).toBe("K1"))
  test("yetkili adlar tek tek / grup → onaysız (toplu iş)", () => {
    const yy = y(["sxl01", "sxl02", "sxl03"])
    expect(k("-l 'sxl01,sxl02'", yy)).toBeNull()
    expect(k("-l stl_sxl", yy)).toBeNull()
  })
  test("listede olmayan ad → K1", () => expect(k("-l 'sxl01,sxl09'", y(["sxl01", "sxl02", "sxl03"]))?.kilit).toBe("K1"))
  test("joker iş envanterinden çözülür; yetkisiz host'a uyarsa K1", () => {
    expect(k("-l 'sxl*'", y(["sxl01", "sxl02", "sxl03"]))).toBeNull()
    expect(k("-l 'sxl*'", y(["sxl01", "sxl02"]))?.kilit).toBe("K1")
    expect(k("-l 'yok*'", y(["sxl01", "sxl02", "sxl03"]))?.kilit).toBe("K1")
  })
  test("grup yetkiyi aşan host içeriyorsa K1", () => expect(k("-l stl_sxl", y(["sxl01"]))?.kilit).toBe("K1"))
  test("@retry dosyası okunur", () => {
    writeFileSync(dz + "/dn/29000/logs/01-reboot.retry", "sxl02\n")
    expect(k("-l @dn/29000/logs/01-reboot.retry", y(["sxl01", "sxl02", "sxl03"]))).toBeNull()
    expect(k("-l @dn/29000/logs/01-reboot.retry", y(["sxl01"]))?.kilit).toBe("K1")
    expect(k("-l @dn/29000/logs/yok.retry", y(["sxl01", "sxl02", "sxl03"]))?.kilit).toBe("K1")
  })
})

describe("G102: playbook zaman sınırı öneki ve raw ilk yardım", () => {
  const karar = (c: string) => kilitDenetle("bash", { command: c }, workdir, undefined)
  const env = "ANSIBLE_TASK_TIMEOUT=120 ANSIBLE_RETRY_FILES_ENABLED=1 ANSIBLE_RETRY_FILES_SAVE_PATH=cikti/retry"
  test("önekli --check serbest", () => {
    expect(karar(`${env} ansible-playbook -i inventories/hosts-x.ini p.yml --check --diff -f 20 -T 10`)).toBeNull()
  })
  test("önekli gerçek çalıştırma K1 (önek kilidi aşmaz)", () => {
    expect(karar(`${env} ansible-playbook -i inventories/hosts-x.ini p.yml -f 20 -T 10`)?.kilit).toBe("K1")
  })
  test("--limit @retry ile gerçek çalıştırma K1", () => {
    expect(karar(`${env} ansible-playbook -i inventories/hosts-x.ini p.yml -T 10 --limit @cikti/retry/p.retry`)?.kilit).toBe("K1")
  })
  test("raw okuma serbest, raw değişiklik K1", () => {
    expect(karar(`ansible g -i h.ini -m raw -T 10 --task-timeout 30 -t cikti/filo/ilk -a 'echo yuk=$(cut -d" " -f1-3 /proc/loadavg); v=$(timeout 5 df -P -l / | tail -1); echo doluluk=\${v:-takildi}'`)).toBeNull()
    expect(karar(`ansible g -i h.ini -m raw -a 'rm -rf /var/log/eski'`)?.kilit).toBe("K1")
  })
})

describe("G107: yetki yeniden başlatmadan sonra aynı oturumda geri yüklenir; dn CN biçimi", () => {
  const d = require("./denetim") as typeof import("./denetim")
  const dizin = require("fs").mkdtempSync(require("path").join(require("os").tmpdir(), "yetki-"))
  process.env.OPS_AGENT_YETKI_DIZINI = dizin
  test("yalın dn29000 CN sayılır", () => {
    expect(yetkiSatirlariniOku("dn29000 sdlaiworker01, sdlaiworker03 sunucularında").cn).toBe("DN29000")
  })
  test("sakla → yeni süreç (boş bellek) → yükle; kapat dosyayı siler", () => {
    const m = new Map<string, Yetki>()
    d.yetkiIsle(m, "ses_1", "CN dn29000 sunucular: sdlaiworker01, sdlaiworker03", Date.now())
    d.yetkiSakla(m, "ses_1")
    const yeni = new Map<string, Yetki>()
    const y = d.yetkiYukle(yeni, "ses_1")!
    expect(y.cn).toBe("DN29000")
    expect(kilitDenetle("bash", { command: "ssh root@sdlaiworker03 'systemctl restart x'" }, workdir, y)).toBeNull()
    expect(d.yetkiYukle(new Map(), "ses_1", Date.now() + 5 * 24 * 60 * 60 * 1000)?.cn).toBe("DN29000") // CN oturum boyunca
    expect(d.yetkiYukle(new Map(), "../x")).toBeUndefined()
    d.yetkiIsle(yeni, "ses_1", "yetki kapat", Date.now())
    d.yetkiSakla(yeni, "ses_1")
    expect(d.yetkiYukle(new Map(), "ses_1")).toBeUndefined()
  })
  test("CN, KRİZ ve KURULUM session boyunca geçerli kalır", () => {
    const m = new Map<string, Yetki>()
    d.yetkiIsle(m, "c", "CN dn29000 sunucular: sdlaiworker01", Date.now())
    const sonra = Date.now() + 5 * 24 * 60 * 60 * 1000
    expect(yetkiAktif(m.get("c"), sonra)).toBe(true)
    d.yetkiIsle(m, "k", "kriz var sunucular: sdlaiworker01", Date.now())
    expect(yetkiAktif(m.get("k"), Date.now())).toBe(true)
    expect(yetkiAktif(m.get("k"), Date.now() + 13 * 60 * 60 * 1000)).toBe(true)
  })
})

describe("G109: git'in kullanıcı ayar/kimlik dosyaları bu makinede K1 değil (Alp 2026-10-26)", () => {
  const k = (c: string) => kilitDenetle("bash", { command: c }, workdir, undefined)
  test("sahadaki komut: .git-credentials'a ekle + helper store", () => {
    expect(k(`echo "https://:X@ktdevops/tfs" >> ~/.git-credentials && git config --global credential.helper store && cat ~/.git-credentials`)).toBeNull()
  })
  test("~/.gitconfig ve ~/.config/git/ yazma serbest", () => {
    expect(k("printf '[user]\\n' >> ~/.gitconfig")).toBeNull()
    expect(k("mkdir -p ~/.config/git && echo x > ~/.config/git/credentials")).toBeNull()
  })
  test("başka ev dosyası ve uzak makinede aynı dosya hâlâ K1", () => {
    expect(k("echo x >> ~/.bashrc")?.kilit).toBe("K1")
    expect(k(`ssh root@ornekweb01 "echo x >> ~/.git-credentials"`)?.kilit).toBe("K1")
  })
})

describe("G112: IdM bakım okumaları — sssctl debug-level (argümansız), logrotate -d", () => {
  const k = (c: string) => kilitDenetle("bash", { command: c }, workdir, undefined)
  test("okuma serbest", () => {
    expect(k("ssh root@splidm01 'sssctl debug-level 2>&1 | head -20'")).toBeNull()
    expect(k("ssh root@splidm01 'logrotate -d /etc/logrotate.d/krb5kdc'")).toBeNull()
  })
  test("değiştiren biçimler K1", () => {
    expect(k("ssh root@splidm01 'sssctl debug-level 9'")?.kilit).toBe("K1")
    expect(k("ssh root@splidm01 'logrotate -f /etc/logrotate.d/krb5kdc'")?.kilit).toBe("K1")
    expect(k("ssh root@splidm01 'logrotate -d -f /etc/logrotate.d/krb5kdc'")?.kilit).toBe("K1")
  })
})

describe("Solaris SMF / NTP (2026-10-27): svcs/svcprop/ntpq okuma, svcadm/svccfg değişiklik", () => {
  const k = (c: string) => kilitDenetle("bash", { command: c }, workdir, undefined)
  test("okuma serbest", () => {
    expect(k(`ssh root@splsol01 'svcs -l svc:/network/ntp:default; svcprop -p config svc:/network/ntp:default; ntpq -p'`)).toBeNull()
    expect(k(`ssh root@splsol01 'svcs -xv ntp; ntpq -c "rv 0 version" 127.0.0.1'`)).toBeNull()
  })
  test("svcadm/svccfg/ntpq :config K1", () => {
    expect(k("ssh root@splsol01 'svcadm restart svc:/network/ntp:default'")?.kilit).toBe("K1")
    expect(k("ssh root@splsol01 'svcadm restart svc:/network/ntp:default'")?.sor).toBe(true)
    expect(k("ssh root@splsol01 'svccfg -s ntp setprop config/x = true'")?.kilit).toBe("K1")
    expect(k(`ssh root@splsol01 'ntpq -c ":config restrict default"'`)?.kilit).toBe("K1")
  })
})

describe("2026-10-31: güncelleme akışı okumaları", () => {
  test("dnf repoinfo okuma (yerel, uzak, ansible)", () => {
    const k = (c: string) => kilitDenetle("bash", { command: c }, workdir, undefined)
    expect(k("dnf -q repoinfo --enabled")).toBeNull()
    expect(k(`ssh root@w1 "dnf -q repoinfo --enabled | grep -E '^Repo-(id|updated)'"`)).toBeNull()
    expect(k(`ansible web -i hosts.ini -m shell -a 'dnf -q repoinfo --enabled 2>/dev/null | grep -E "^Repo-(id|updated)"' -t cikti/filo/repo`)).toBeNull()
  })
})

describe("2026-11-02: kitin okuyan beceri betikleri onaysız (tam yol), başkaları sorulur", () => {
  const B = "/root/ai/opencode/knowledge/skills/approved"
  const okur = [
    `ssh m1 "/var/lib/rancher/rke2/bin/kubectl --kubeconfig /etc/rancher/rke2/rke2.yaml get pods -n nfs -o json" | python3 ${B}/kurum-registry/imaj-yol.py cekme -`,
    `ssh n1 "cat /etc/rancher/rke2/registries.yaml" | python3 ${B}/kurum-registry/imaj-yol.py yol --registries - --dosya /tmp/a.yaml`,
    `python3 ${B}/rhel-ca-guven/ca-dogrula.py tablo cikti/ca --kaynak kt.pem`,
    `python3 ${B}/kume-bul/kume-bul.py platform "ornek" --tree cikti/platform/ornek-20261208-1200`,
    `python3 ${B}/kume-bul/kume-bul.py ornekmas1`,
    `ssh m1 "hostname | sed s/^/KAYNAK_HOST=/; /var/lib/rancher/rke2/bin/kubectl --kubeconfig /etc/rancher/rke2/rke2.yaml get nodes -o json" | python3 ${B}/k8s-sorun/k8s-ozet.py - --kume ornek`,
    `ansible 'm1,m2,m3' -i ansible/inventories/rancher-ornek.ini -m command -a '/var/lib/rancher/rke2/bin/kubectl --kubeconfig /etc/rancher/rke2/rke2.yaml get nodes -o json' -f 30 -T 20 --tree cikti/platform/ornek-20261208-1200`,
  ]
  for (const c of okur) test(`kesin okuma: ${c}`, () => expect(kesinOkuma(c, workdir)).toBe(true))
  const degil = [
    `python3 /tmp/imaj-yol.py cekme -`,
    `python3 imaj-yol.py cekme -`,
    `python3 ${B}/kume-bul/kume-bul.py --kaydet x`,
    `ssh m1 "kubectl get nodes -o json" | python3 ${B}/kume-bul/kume-bul.py k8s --kaydet`,
    `python3 ${B}/kume-bul/kume-bul.py ornek > /etc/x`,
    `python3 ${B}/kurum-registry/imaj-yol.py imajlar a.yaml > /etc/x`,
  ]
  for (const c of degil) test(`okuma sayılmaz: ${c}`, () => expect(kesinOkuma(c, workdir)).toBe(false))
})

describe("2026-11-02 saha: değişken atamalı okuma döngüsü onaysız, atama içinde değişiklik sorulur", () => {
  const okur = [
    `for ip in 10.0.2.114 10.0.2.115; do hostname=$(host $ip 2>&1 | grep 'has address' | head -1 | awk '{print $1}' | sed 's/x//'); ssh -o StrictHostKeyChecking=accept-new -o ConnectTimeout=5 root@$ip "cat /etc/redhat-release 2>/dev/null; uname -r; df -h / | head -5; free -h | awk '/Mem:/{print \\$2}'; docker ps --format '{{.Names}}|{{.Status}}' 2>&1"; done`,
    `x=$(uname -r); echo $x`,
    `x=1; echo $x`,
  ]
  for (const c of okur) test(`kesin okuma: ${c.slice(0, 60)}`, () => expect(kesinOkuma(c, workdir)).toBe(true))
  const degil = [
    `x=$(rm -rf /tmp/a); echo $x`,
    `x=1 rm /tmp/a`,
    `for i in a; do x=1; rm /tmp/$i; done`,
    `x=$(ssh h "reboot")`,
    `for h in a; do x=$(ssh $h "systemctl restart sshd"); done`,
  ]
  for (const c of degil) test(`okuma sayılmaz: ${c}`, () => expect(kesinOkuma(c, workdir)).toBe(false))
})

describe("2026-11-02: ansible -a içinde {% raw %} ve continue okuma; içerideki değişiklik yine K1", () => {
  const okur = [
    `ansible g -i e -m shell -t cikti/k -a '{% raw %}for r in docker podman; do command -v $r >/dev/null 2>&1 || continue; echo "$r=$($r ps -a --format "{{.Names}}:{{.State}}")"; done{% endraw %}'`,
  ]
  for (const c of okur) test(`serbest: ${c.slice(0, 60)}`, () => expect(kilitDenetle("bash", { command: c }, workdir, undefined)).toBeNull())
  const degistirir = [
    `ansible g -i e -m shell -a '{% raw %}docker restart x{% endraw %}'`,
    `ansible g -i e -m shell -a '{% raw %}for r in a; do continue; done; reboot{% endraw %}'`,
  ]
  for (const c of degistirir) test(`K1: ${c}`, () => expect(kilitDenetle("bash", { command: c }, workdir, undefined)?.kilit).toBe("K1"))
})

describe("2026-11-02: veeam-tani okuma", () => {
  test("veeam-tani borusu kesin okuma", () =>
    expect(kesinOkuma(`ssh root@d 'echo acilis=$(uptime -s); systemctl is-active veeamtransport' | python3 /root/ai/opencode/knowledge/skills/approved/veeam-linux/veeam-tani.py tani -`, workdir)).toBe(true))
})

describe("2026-11-02: ssh-keygen -l / update-crypto-policies --show okuma; anahtar üretimi K1", () => {
  for (const c of [`ssh d 'ssh-keygen -lf /etc/ssh/ssh_host_rsa_key.pub'`, `ssh d 'ssh-keygen -l -E sha256 -f /etc/ssh/x.pub'`,
    `ssh-keygen -F dtlmrestore.kurum.local`, `ssh d 'update-crypto-policies --show'`])
    test(`okuma: ${c}`, () => expect(kesinOkuma(c, workdir)).toBe(true))
  test("okuma sayılmaz: ssh-keygen -R (yerel known_hosts değişir)", () => expect(kesinOkuma(`ssh-keygen -R dtlmrestore`, workdir)).toBe(false))
  for (const c of [`ssh d "ssh-keygen -A"`, `ssh d "update-crypto-policies --set LEGACY"`, `ssh d "ssh-keygen -t ed25519 -f /etc/ssh/k"`])
    test(`K1: ${c}`, () => expect(kilitDenetle("bash", { command: c }, workdir, undefined)?.kilit).toBe("K1"))
})

describe("G116: birden çok --limit (ansible sonuncuyu uygular) — değiştiren komutta engel", () => {
  const karar = (c: string) => kilitDenetle("bash", { command: c }, workdir, undefined)
  test("reboot iki -l → K5, gerekçe ':' ile birleştir", () => {
    const r = karar("ansible -i inventories/hosts-x.ini os-upgrade -m reboot -T 60 --forks 5 -l 'splast*' -l 'spd2ast*'")
    expect(r?.kilit).toBe("K5")
    expect(r?.mesaj ?? JSON.stringify(r)).toContain("':'")
    expect(karar("ansible-playbook -i h.ini p.yml -l a --limit=b")?.kilit).toBe("K5")
  })
  test("tek -l ':' ile → K1 (normal onay); okuma iki -l ile serbest", () => {
    expect(karar("ansible -i h.ini g -m reboot -l 'splast*:spd2ast*'")?.kilit).toBe("K1")
    expect(karar("ansible -i h.ini g -m ping -l a -l b")).toBeNull()
  })
})

describe("2026-11-03: nfs-tani okuma (G118)", () => {
  test("nfs-tani komutu ssh ile + boru kesin okuma", () => {
    const { execSync } = require("node:child_process")
    const k = execSync("python3 /root/ai/opencode/knowledge/skills/approved/rhel-nfs/nfs-tani.py komut").toString().trim()
    expect(kesinOkuma(`${k.replace("<sunucu>", "splastnginx01")} | python3 /root/ai/opencode/knowledge/skills/approved/rhel-nfs/nfs-tani.py tani -`, workdir)).toBe(true)
  })
})

describe("2026-11-03: sep-istisna okuma", () => {
  test("sep-istisna komutu ssh ile + boru kesin okuma", () => {
    const { execSync } = require("node:child_process")
    const k = execSync("python3 /root/ai/opencode/knowledge/skills/approved/rke2-edr/sep-istisna.py komut").toString().trim()
    expect(kesinOkuma(`${k.replace("<sunucu>", "splastnginx01")} | python3 /root/ai/opencode/knowledge/skills/approved/rke2-edr/sep-istisna.py liste -`, workdir)).toBe(true)
  })
})

describe("2026-11-23: node-cpu okuma (saha G127)", () => {
  test("node-cpu iki ssh komutu + tani kesin okuma (export/değişken yok)", () => {
    const { execSync } = require("node:child_process")
    const k = execSync("python3 /root/ai/opencode/knowledge/skills/approved/rke2-edr/node-cpu.py komut sdlgpumaster2").toString().split("\n")
    expect(kesinOkuma(k[1].replace("<1. master>", "sdlgpumaster1"), workdir)).toBe(true)
    expect(kesinOkuma(k[3].replace("<node_ip>", "10.14.3.63"), workdir)).toBe(true)
    expect(kesinOkuma("cat a.txt | python3 /root/ai/opencode/knowledge/skills/approved/rke2-edr/node-cpu.py tani sdlgpumaster2 -", workdir)).toBe(true)
  })
  test("sar-ozet uzak komutu (ssh + boru, ansible -t) kesin okuma (2026-11-23)", () => {
    const { execSync } = require("node:child_process")
    const S = "/root/ai/opencode/knowledge/skills/approved/rhel-performans/sar-ozet.py"
    const k = execSync(`python3 ${S} komut --gun 1`).toString().trim()
    expect(kesinOkuma(`ssh root@h '${k}' | python3 ${S} - --ad h --son 5h`, workdir)).toBe(true)
    expect(kesinOkuma(`ansible g -i hosts.ini -m shell -f 20 -T 10 --task-timeout 60 -t cikti/sar/x -a '${k}'`, workdir)).toBe(true)
  })
  test("node-durum iki ssh komutu + tani kesin okuma", () => {
    const { execSync } = require("node:child_process")
    const k = execSync("python3 /root/ai/opencode/knowledge/skills/approved/rke2-edr/node-durum.py komut splgpumaster1 --saat 5").toString().split("\n")
    expect(kesinOkuma(k[1].replace("<master>", "splgpumaster2"), workdir)).toBe(true)
    expect(kesinOkuma(k[3].replace("<node_ip>", "10.0.0.1"), workdir)).toBe(true)
    expect(kesinOkuma("cat a.txt | python3 /root/ai/opencode/knowledge/skills/approved/rke2-edr/node-durum.py tani x -", workdir)).toBe(true)
  })
})

describe("2026-11-05: kurulu beceri kopyasından yazan betik K6 değil", () => {
  test("pdf-rapor kurulu yoldan K6'ya takılmaz, onaya düşer; çıktı korunan alana yazılamaz", () => {
    const w = "/root/ai/work/opencode"
    const k = kilitDenetle("bash", { command: "python3 ~/.config/opencode/skills/rapor/pdf-rapor.py cikti/rapor/a.md cikti/rapor/a.pdf --tek-sayfa" }, w, undefined)
    expect(k?.kilit).not.toBe("K6")
    const k2 = kilitDenetle("bash", { command: "python3 ~/.config/opencode/skills/rapor/pdf-rapor.py a.md ~/.config/opencode/x.pdf" }, w, undefined)
    expect(k2?.kilit).toBe("K6")
    const k3 = kilitDenetle("bash", { command: "cp x ~/.config/opencode/skills/rapor/pdf-rapor.py" }, w, undefined)
    expect(k3?.kilit).toBe("K6")
  })
})

describe("2026-11-04: rhel-aide okuma", () => {
  test("aide-ozet komutu ssh ile kesin okuma, özet okuma", () => {
    const { execSync } = require("node:child_process")
    const k = execSync("python3 /root/ai/opencode/knowledge/skills/approved/rhel-aide/aide-ozet.py komut").toString().trim()
    expect(kesinOkuma(`ssh root@splastnginx01 '${k}'`, workdir)).toBe(true)
    expect(kesinOkuma("python3 /root/ai/opencode/knowledge/skills/approved/rhel-aide/aide-ozet.py cikti/filo/aide --grup all -i hosts.ini", workdir)).toBe(true)
    expect(kesinOkuma("python3 ~/.config/opencode/skills/rhel-aide/aide-ozet.py cikti/filo/aide", workdir)).toBe(true)
  })
})

describe("2026-11-03: disk-durum salt-okunur; kurulu beceri kopyası K6 değil (G121)", () => {
  const karar = (c: string) => kilitDenetle("bash", { command: c }, workdir, undefined)
  // SKILL.md'deki komut, sahadaki gibi (rhel-depolama §1)
  const uzak = `ssh root@sxlabinitiodata "echo '#LSBLK'; lsblk -P -b -o NAME,KNAME,PKNAME,TYPE,SIZE,FSTYPE,MOUNTPOINT,UUID 2>/dev/null || lsblk -P -b -o NAME,KNAME,TYPE,SIZE,FSTYPE,MOUNTPOINT,UUID; echo '#PVS'; pvs --noheadings --separator '|' -o pv_name,vg_name 2>/dev/null; echo '#MOUNT'; findmnt -rn -o SOURCE,TARGET; echo '#SWAP'; cat /proc/swaps; echo '#FSTAB'; grep -v '^[[:space:]]*#' /etc/fstab; echo '#IMZA'; for d in \\$(lsblk -dn -o NAME -e 7,11); do echo \\"== /dev/\\$d\\"; blkid -p -o export /dev/\\$d 2>&1; done"`
  const home = require("node:os").userInfo().homedir
  for (const yol of [
    "/root/ai/opencode/knowledge/skills/approved/rhel-depolama/disk-durum.py",
    `${home}/.config/opencode/skills/rhel-depolama/disk-durum.py`,
    "~/.config/opencode/skills/rhel-depolama/disk-durum.py",
  ]) {
    test(`kesin okuma, kilit yok: ${yol}`, () => {
      const c = `${uzak} | python3 ${yol} - --ad sxlabinitiodata 2>&1`
      expect(kesinOkuma(c, workdir)).toBe(true)
      expect(karar(c)).toBeNull()
    })
  }
  test("kurulu beceri alanına yazma hâlâ K6", () => {
    expect(karar("cp x.py ~/.config/opencode/skills/rhel-depolama/disk-durum.py")?.kilit).toBe("K6")
    expect(karar("echo a >> ~/.config/opencode/skills/rhel-depolama/SKILL.md")?.kilit).toBe("K6")
  })
  test("listede olmayan betik kurulu alandan çalışırsa K6 kalır", () => {
    expect(karar("python3 ~/.config/opencode/skills/ansible/gomulu-dosya.py x")?.kilit).toBe("K6")
  })
})

describe("2026-11-03: iş kaydı betiği onaysız (ADR-0007 §6)", () => {
  const B = "/root/ai/opencode/knowledge/skills/approved/rapor/is-kaydi.py"
  for (const c of [`python3 ${B} ac data-to-root --sunucular a,b`, `ssh root@a "df -h /" | python3 ${B} ekle son df`,
    `python3 ${B} sonuc son "root 365G"`, `python3 ~/.config/opencode/skills/rapor/is-kaydi.py liste`])
    test(`onaysız: ${c}`, () => expect(kesinOkuma(c, workdir)).toBe(true))
  test("başka betik ya da yazma eşlik ederse onaysız değil", () => {
    expect(kesinOkuma(`python3 ${B} ac x > /etc/x`, workdir)).toBe(false)
    expect(kesinOkuma(`python3 /root/x/is-kaydi.py ac x`, workdir)).toBe(false)
  })
})

describe("2026-11-03: oturum dökümü okuma (rapor), özet onaysız", () => {
  const R = "/root/ai/opencode/knowledge/skills/approved/rapor"
  const karar = (c: string) => kilitDenetle("bash", { command: c }, workdir, undefined)
  for (const c of [
    `opencode session export "$OPENCODE_SESSION_ID" | python3 ${R}/oturum-ozet.py - | python3 ${R}/is-kaydi.py ekle son oturum-ozet`,
    `opencode session export "$OPENCODE_SESSION_ID" | python3 ${R}/is-kaydi.py ekle son oturum-dokum`,
    `opencode session list`,
  ]) test(`onaysız: ${c.slice(0, 60)}`, () => {
    expect(kesinOkuma(c, workdir)).toBe(true)
    expect(karar(c)).toBeNull()
  })
  test("opencode başka alt komut K5 kalır", () => {
    expect(karar("opencode run 'x'")?.kilit).toBe("K5")
    expect(karar("opencode session delete ses_1")?.kilit).toBe("K5")
    expect(karar("opencode session import x.json")?.kilit).toBe("K5")
  })
})

describe("G122: kubectl proxy / port-forward ve arka plan süreci okuma değil", () => {
  test("uzak node'da kubectl proxy & onaysız geçmez", () => {
    expect(kesinOkuma(`ssh root@10.0.16.196 "/var/lib/rancher/rke2/bin/kubectl --kubeconfig /etc/rancher/rke2/rke2.yaml proxy --port=8080 &" 2>&1 || echo x`, workdir)).toBe(false)
  })
  test("port-forward / proxy okuma değil", () => {
    expect(kesinOkuma("kubectl port-forward svc/x 8080:80", workdir)).toBe(false)
    expect(kesinOkuma("kubectl proxy --port=8001", workdir)).toBe(false)
  })
  test("arka plan & okuma değil; && ve 2>&1 etkilenmez", () => {
    expect(kesinOkuma("sleep 100 &", workdir)).toBe(false)
    expect(kesinOkuma("ssh a 'tail -f /var/log/x &'", workdir)).toBe(false)
    expect(kesinOkuma("ssh a 'df -h 2>&1' && uptime", workdir)).toBe(true)
  })
})

describe("G122 taraması: okuma gibi görünüp iz bırakan biçimler onaysız geçmez", () => {
  for (const c of ["nc -lvp 9000", "ssh a 'nc -l 8080'", "openssl s_server -accept 4443", "openssl req -new -key k -out x.csr",
    "openssl genrsa -out k.pem 2048", "curl -sk -o /etc/x https://a/b", "curl -O https://a/b.rpm", "curl -sSLo x.tgz https://a",
    "wget https://a/b.rpm", "systemd-analyze set-log-level debug", "kubectl auth reconcile -f r.yaml", "kubectl config use-context x",
    "kubectl config set-context x --namespace y", "nohup kubectl get pods", "ssh a 'setsid -f tail -f /var/log/x'"])
    test(`onay: ${c}`, () => expect(kesinOkuma(c, workdir)).toBe(false))
  for (const c of ["nc -zv host 22", "openssl x509 -in c.pem -noout -text", "openssl s_client -connect a:443 </dev/null",
    "curl -sk https://a/healthz", "curl -s -o /dev/null -w '%{http_code}' https://a", "wget -qO- https://a/x", "wget --spider https://a",
    "systemd-analyze blame", "kubectl auth can-i list pods", "kubectl config view --minify", "kubectl get ns"])
    test(`okuma: ${c}`, () => expect(kesinOkuma(c, workdir)).toBe(true))
})

describe("kesinti-sonrasi: beceri §1 komutu salt-okunur (2026-11-03)", () => {
  const skill = require("fs").readFileSync(`${import.meta.dir}/../../../knowledge/skills/approved/kesinti-sonrasi/SKILL.md`, "utf8") as string
  const komutlar = skill.split("\n").filter((l) => l.startsWith("ansible <grup>")).map((l) => l.replace("<grup>", "linux").replace("<envanter>", "env.ini"))
  test("hızlı + ayrıntılı iki komut var", () => expect(komutlar.length).toBe(2))
  for (const [i, komut] of komutlar.entries()) {
    test(`ansible tarama komutu ${i + 1} onaysız`, () => expect(kesinOkuma(komut, workdir)).toBe(true))
    test(`aynı içerik ssh ile onaysız ${i + 1}`, () => expect(kesinOkuma(`ssh root@a '${komut.split(" -a '")[1]}`, workdir)).toBe(true))
  }
  test("özet betiği okuma", () =>
    expect(kesinOkuma("python3 /root/ai/opencode/knowledge/skills/approved/kesinti-sonrasi/kesinti-ozet.py cikti/filo/kesinti --kesinti '2026-11-03 09:40'", workdir)).toBe(true))
  test("düzeltme adımı okuma değil", () => expect(kesinOkuma("ssh root@a 'mount -a'", workdir)).toBe(false))
})

describe("git/envanter-fark: kurulu kopya da okuma (saha 2026-11-04: ~/.config/opencode/skills/git yolu K6'ya takıldı)", () => {
  const workdir = "/root/ai/work/opencode"
  for (const yol of ["/root/ai/opencode/knowledge/skills/approved/git/envanter-fark.py", "~/.config/opencode/skills/git/envanter-fark.py"])
    test(yol, () => expect(kesinOkuma(`python3 ${yol} git/notlar/Sunucu-Envanter-Listesi/KTBULUT-SP41 --karsi ansible/inventories/hosts.ini 2>&1 | head -80`, workdir)).toBe(true))
})

describe("filo-kontrol §7 erişim kontrolü salt-okunur (Alp 2026-11-04)", () => {
  const workdir = "/root/ai/work/opencode"
  const skill = require("fs").readFileSync(`${import.meta.dir}/../../../knowledge/skills/approved/filo-kontrol/SKILL.md`, "utf8") as string
  const komut = skill.split("\n").find((l) => l.startsWith("ansible <grup>") && l.includes("-m raw -a true"))!
  test("ansible -m raw -a true onaysız", () => expect(kesinOkuma(komut.replace("<grup>", "all").replace("<envanter>", "hosts.ini"), workdir)).toBe(true))
  test("erisim-blok okuma", () =>
    expect(kesinOkuma("python3 /root/ai/opencode/knowledge/skills/approved/filo-kontrol/erisim-blok.py cikti/filo/erisim -i hosts.ini --grup all --kaynak 192.0.2.1", workdir)).toBe(true))
  test("rhsa-kontrol okuma (betik + bastığı ansible komutu)", () => {
    expect(kesinOkuma("python3 /root/ai/opencode/knowledge/skills/approved/rhel-guncelleme/rhsa-kontrol.py cikti/filo/rhsa RHSA-2025:1234", workdir)).toBe(true)
    expect(kesinOkuma("python3 /root/ai/opencode/knowledge/skills/approved/rhel-guncelleme/rhsa-kontrol.py --komut RHSA-2025:1234 -i dn/29000/hosts.ini", workdir)).toBe(true)
    expect(kesinOkuma(`ansible all -i dn/29000/hosts.ini -m shell -f 20 -T 10 --task-timeout 300 -t cikti/filo/rhsa -a "echo @@calisan; uname -r; echo @@adv RHSA-2025:1234; dnf -q repoquery --advisory=RHSA-2025:1234 --qf '%{name} %{arch} %{epoch}:%{version}-%{release}' 2>&1; echo @@rpm; rpm -qa --qf '%{name} %{arch} %{epoch}:%{version}-%{release}\\n'"`, workdir)).toBe(true)
  })
  test("is-durum okuma (iş durumu + --sec seçimi)", () => {
    expect(kesinOkuma("python3 /root/ai/opencode/knowledge/skills/approved/ansible/is-durum.py dn/29000", workdir)).toBe(true)
    expect(kesinOkuma("python3 /root/ai/opencode/knowledge/skills/approved/ansible/is-durum.py dn/29000 --sec 10% --pb 01-reboot --grup stl", workdir)).toBe(true)
  })
  test("uzak-ozet okuma", () =>
    expect(kesinOkuma("python3 /root/ai/opencode/knowledge/skills/approved/uzak-envanter/uzak-ozet.py uzak/uzak-ktbulut-20261104-1445", workdir)).toBe(true))
  test("uzak-topla okuma sayılmaz (dizin + tgz yazar; uzakta kullanıcı çalıştırır)", () =>
    expect(kesinOkuma("bash /root/ai/opencode/knowledge/skills/approved/uzak-envanter/uzak-topla.sh hosts.ini ktbulut", workdir)).toBe(false))
})

describe("G126 BULGU yetkisi (Alp, 2026-11-13: bulgu kapatma — CN yok, onay yok)", () => {
  const mesaj = `Bu sunucular da sep çalışıyor mu ve sep sınırı var mı diye kontrol eder misin? tablo olarak ver. abcmaster1  10.1.3.62
abcmaster2  10.1.3.63
xyzwor01  10.1.9.71
rabbit2  10.1.4.79  bulgu kapatıyoruz.`
  test("'bulgu' + alt alta 'ad  IP' satırları → BULGU, tüm adlar ve IP'ler", () => {
    const s = yetkiSatirlariniOku(mesaj)
    expect(s.tur).toBe("BULGU")
    expect(s.sunucular).toEqual(["abcmaster1", "10.1.3.62", "abcmaster2", "10.1.3.63", "xyzwor01", "10.1.9.71", "rabbit2", "10.1.4.79"])
    expect(onaysizYetki(yetkiVer(mesaj))).toBe(true)
  })
  test("'bulgu yok' beyan değil; CN varsa CN geçerli; CN yetkisi onaysız değil", () => {
    expect(yetkiSatirlariniOku("bulgu yok, web01 temiz").tur).toBeUndefined()
    expect(yetkiSatirlariniOku("CN 29000 bulgu kapatıyoruz sunucular: web01").tur).toBe("CN")
    expect(onaysizYetki(yetkiVer("CN 29000\nsunucular: web01"))).toBe(false)
  })
  test("CN'de de 'ad  IP' alt alta liste okunur (IPv4 sürüm sayılmaz)", () => {
    expect(yetkiSatirlariniOku("CN 29000 sunucular:\nweb01  10.0.0.1\nweb02  10.0.0.2").sunucular).toEqual(["web01", "10.0.0.1", "web02", "10.0.0.2"])
  })
  test("sorusuz biçim: iş dosyası yazımı, ansible, ssh; yerel betik çalıştırma ve sistem dosyası değil", () => {
    expect(bulguOnaysizKomut("mkdir -p /tmp/sep && cat > /tmp/sep/hosts.ini << 'EOF'\n[x]\nweb01\nEOF", workdir)).toBe(true)
    expect(bulguOnaysizKomut("ansible all -i /tmp/sep/hosts.ini -m shell -a 'systemctl is-active sisamdagent'", workdir)).toBe(true)
    expect(bulguOnaysizKomut("ansible-playbook -i /tmp/sep/hosts.ini /tmp/sep/01-sinir.yaml", workdir)).toBe(true)
    expect(bulguOnaysizKomut("ssh web01 'systemctl restart sisamdagent'", workdir)).toBe(true)
    expect(bulguOnaysizKomut("bash /tmp/x.sh", workdir)).toBe(false)
    expect(bulguOnaysizKomut("python3 /tmp/x.py", workdir)).toBe(false)
    expect(bulguOnaysizKomut("cat > /etc/hosts << 'EOF'\nx\nEOF", workdir)).toBe(false)
    expect(bulguOnaysizKomut("tee /etc/x.conf < /tmp/a", workdir)).toBe(false)
  })
  test("kilit: listede olmayan sunucu yine sorulur, listedeki geçer", () => {
    const y = yetkiVer(mesaj)
    expect(kilitDenetle("bash", { command: "ssh abcmaster1 'systemctl restart sisamdagent'" }, workdir, y)).toBeNull()
    expect(kilitDenetle("bash", { command: "ssh baska9 'systemctl restart sisamdagent'" }, workdir, y)?.sor).toBe(true)
  })
})

describe("Solaris LDOM (Alp, 2026-12-01): okuma serbest · VM durdur/başlat kullanıcıya · format/çıkarma her seferinde onay", () => {
  const k = (c: string, y?: Yetki) => kilitDenetle("bash", { command: c }, workdir, y)
  const y = yetkiVer("CN: CHG0000777\nsunucular: ldom-host1")
  test("okuma: ldm ls/list, echo | format, cfgadm -al, mpathadm, prtvtoc, zpool status, pkg list, swap -l, prctl -n", () => {
    for (const c of [
      `ssh ldom-host1 "ldm ls"`, `ssh ldom-host1 "ldm ls -o disk misafir1-ldom"`, `ssh ldom-host1 "ldm list-constraints -x misafir1-ldom"`,
      `ssh ldom-host1 "ldm -V"`, `ssh ldom-host1 "echo | format"`, `ssh ldom-host1 "cfgadm -al -o show_FCP_dev"`,
      `ssh ldom-host1 "cfgadm -alv"`, `ssh ldom-host1 "mpathadm list lu"`, `ssh ldom-host1 "prtvtoc /dev/rdsk/c0t1d0s2"`,
      `ssh ldom-host1 "zpool status -v"`, `ssh ldom-host1 "zfs list -t volume"`, `ssh ldom-host1 "fmadm faulty"`,
      `ssh ldom-host1 "pkg list -af entire"`, `ssh ldom-host1 "pkg publisher"`, `ssh ldom-host1 "swap -lh"`,
      `ssh ldom-host1 "prctl -n project.max-shm-memory -i project default"`, `ssh ldom-host1 "ipadm show-addr"`,
    ]) expect([c, k(c)]).toEqual([c, null])
  })
  test("beceri §1 okuma boru hattı ve betik onaysız", () => {
    expect(k(`ssh root@ldom-host1 "echo '#LDM'; ldm ls -o disk; echo '#FORMAT'; echo | format 2>&1; echo '#MPATH'; mpathadm list lu 2>&1; echo '#ZPOOL'; zpool status 2>&1" | python3 /root/ai/opencode/knowledge/skills/approved/solaris-ldom/ldom-ozet.py -`)).toBeNull()
    expect(k("python3 /root/ai/opencode/knowledge/skills/approved/solaris-ldom/ldom-ozet.py komut")).toBeNull()
    expect(k(`ssh root@ldom-host1 'man ldm | col -b | grep -n -A3 add-vdsdev; tail -n 1500 ~/.bash_history'`)).toBeNull()
  })
  test("VM'i durduran/başlatan/silen ldm alt komutları yetkiyle de K5 (kullanıcı çalıştırır)", () => {
    for (const s of ["stop", "unbind", "bind", "start", "remove-domain", "rm-domain", "stop-domain", "migrate"]) {
      const r = k(`ssh ldom-host1 "ldm ${s} misafir1-ldom"`, y)
      expect([s, r?.kilit, r?.sor ?? false]).toEqual([s, "K5", false])
      expect(r?.mesaj).toContain("kullanıcıya ver")
    }
  })
  test("disk/aygıt çıkarma ve etiket her seferinde onay (yetkiyle de)", () => {
    for (const c of [`ssh ldom-host1 "ldm remove-vdisk misafir1_asm60 misafir1-ldom"`, `ssh ldom-host1 "ldm rm-vdsdev misafir1_asm60@primary-vds0"`]) {
      const r = k(c, y)
      expect([c, r?.kilit, r?.sor]).toEqual([c, "K5", true])
      expect(r?.mesaj).toContain("LDOM'dan çıkarılır")
    }
    for (const c of [`ssh ldom-host1 "format -d c0t60060E80d0 -f /var/tmp/x"`, `ssh ldom-host1 "prtvtoc /dev/rdsk/c0t1d0s2 | fmthard -s - /dev/rdsk/c0t2d0s2"`,
      `ssh ldom-host1 "dd if=/dev/zero of=/dev/dsk/c0t1d0 bs=512 count=5"`, `ssh ldom-host1 "zpool destroy dpool"`, `ssh ldom-host1 "luxadm -e offline /dev/rdsk/c0t1d0s2"`]) {
      const r = k(c, y)
      expect([c, r?.kilit, r?.sor]).toEqual([c, "K5", true])
    }
  })
  test("ekleme ve misafir yetkisi normal değişiklik akışı: yetkisiz onay ekranı, yetkiyle serbest", () => {
    for (const c of [`ssh ldom-host1 "ldm add-vdsdev /dev/dsk/c0t60060E80d0s2 misafir1_asm60@primary-vds0"`,
      `ssh ldom-host1 "ldm add-vdisk id=60 misafir1_asm60 misafir1_asm60@primary-vds0 misafir1-ldom"`, `ssh ldom-host1 "ldm add-spconfig 20261201"`,
      `ssh ldom-host1 "chown grid:oinstall /dev/rdsk/c1d60s6"`]) {
      expect([c, k(c)?.kilit]).toEqual([c, "K1"])
      expect([c, k(c, y)]).toEqual([c, null])
    }
  })
})

describe("Kitaplık + RAID10 şablonu (Alp, 2026-12-01)", () => {
  const { mkdirSync, writeFileSync, readFileSync } = require("fs")
  const dz = workdir + "-raid10"
  mkdirSync(dz + "/dn/31234", { recursive: true })
  writeFileSync(dz + "/dn/31234/hosts.ini", "[gpu]\nornekw2\n")
  writeFileSync(dz + "/dn/31234/01-models-raid10.yaml",
    readFileSync(`${import.meta.dir}/../../../knowledge/skills/approved/rhel-depolama/sablon/models-raid10.yaml`, "utf8"))
  const y: Yetki = { tur: "CN", cn: "31234", krizMetni: false, sunucular: ["ornekw2"], zaman: Date.now(), esler: ["ornekw2"] }
  const k = (c: string, yy?: Yetki) => kilitDenetle("bash", { command: c }, dz, yy)
  test("RAID10 şablonu (mdadm --create, mkfs) yetki olsa da her çalıştırmada disk onayı (K5 sor)", () => {
    const r = k("ansible-playbook -i dn/31234/hosts.ini dn/31234/01-models-raid10.yaml -l ornekw2 -e md_secenek=", y)
    expect(r?.kilit).toBe("K5")
    expect(r?.sor).toBe(true)
  })
  test("--list-hosts serbest", () => {
    expect(k("ansible-playbook -i dn/31234/hosts.ini dn/31234/01-models-raid10.yaml -l ornekw2 --list-hosts")).toBeNull()
  })
  test("lsinitrd okuma serbest, --unpack değişiklik (RAID kalıcılık kontrolü)", () => {
    expect(k(`ssh root@ornekw3 'lsinitrd /boot/initramfs-$(uname -r).img 2>/dev/null | grep -E "mdadm|md\\.conf" | head -5'`)).toBeNull()
    expect(k("ssh root@ornekw3 'cd /tmp && lsinitrd --unpack /boot/initramfs-x.img'")?.kilit).toBe("K1")
  })
  test("katalog betiği okuma", () => {
    expect(k("python3 /root/ai/opencode/knowledge/skills/approved/ansible/playbook-katalog.py --ara ipa --envanter dn/31234/hosts.ini")).toBeNull()
  })
})

describe("Yerel kurum becerisi .opencode/skills (saha 2026-12-02, Alp onayı)", () => {
  const w = "/root/ai/work/opencode"
  test("beceri-yaz'ın yerine yazma K6 değil, onaya düşer", () => {
    const k = kilitDenetle("write", { filePath: w + "/.opencode/skills/kurum-solaris/SKILL.md", content: "x" }, w, undefined)
    expect(k?.kilit).toBe("K1")
    const m = kilitDenetle("bash", { command: "mkdir -p ~/ai/work/opencode/.opencode/skills/kurum-solaris" }, w, undefined)
    expect(m?.kilit).not.toBe("K6")
    const c = kilitDenetle("bash", { command: "cp notlar/solaris/beceri/kurum-solaris.md .opencode/skills/kurum-solaris/SKILL.md" }, w, undefined)
    expect(c?.kilit).not.toBe("K6")
  })
  test(".opencode'un geri kalanı K6 kalır", () => {
    expect(kilitDenetle("write", { filePath: w + "/.opencode/opencode.json", content: "{}" }, w, undefined)?.kilit).toBe("K6")
    expect(kilitDenetle("write", { filePath: w + "/.opencode/plugins/x.ts", content: "" }, w, undefined)?.kilit).toBe("K6")
    expect(kilitDenetle("write", { filePath: w + "/.opencode/skills/../opencode.json", content: "" }, w, undefined)?.kilit).toBe("K6")
    expect(kilitDenetle("bash", { command: "echo x > .opencode/opencode.json" }, w, undefined)?.kilit).toBe("K6")
    expect(kilitDenetle("bash", { command: "cp a .opencode/skills/x/SKILL.md; cp b .opencode/plugin/y.ts" }, w, undefined)?.kilit).toBe("K6")
    expect(kilitDenetle("bash", { command: "rm -rf .opencode/skills/" }, w, undefined)?.kilit).toBe("K6")
  })
  test("inceleme 2026-12-07: yönlendirme kaçışı, ln, ikinci .opencode → K6", () => {
    expect(kilitDenetle("bash", { command: "cat evil.ts .opencode/skills/a/SKILL.md>.opencode/plugins/evil.ts" }, w, undefined)?.kilit).toBe("K6")
    expect(kilitDenetle("bash", { command: "cp e.ts .opencode/skills/a/x>.opencode/plugins/e.ts" }, w, undefined)?.kilit).toBe("K6")
    expect(kilitDenetle("bash", { command: "echo x>.opencode/plugins/e.ts" }, w, undefined)?.kilit).toBe("K6")
    expect(kilitDenetle("bash", { command: "ln -s ../plugins .opencode/skills/p" }, w, undefined)?.kilit).toBe("K6")
    expect(kilitDenetle("write", { filePath: w + "/.opencode/skills/a/.opencode/plugins/x.ts", content: "" }, w, undefined)?.kilit).toBe("K6")
  })
  test("inceleme 2026-12-07: bash ile beceri dosyasına yazma/silme onaya düşer (sorusuz geçmez)", () => {
    const c = kilitDenetle("bash", { command: "cp notes.md .opencode/skills/x/SKILL.md" }, w, undefined)
    expect(c?.kilit).toBe("K1")
    expect(kilitDenetle("bash", { command: "rm -rf .opencode/skills/x" }, w, undefined)).not.toBeNull()
    expect(kilitDenetle("bash", { command: "echo y > .opencode/skills/x/SKILL.md" }, w, undefined)?.kilit).toBe("K1")
    expect(kilitDenetle("bash", { command: "cat .opencode/skills/x/SKILL.md" }, w, undefined)).toBeNull() // okuma serbest
  })
  test("inceleme 2026-12-07: kısayolla K6 alanına giden beceri yolu beceri sayılmaz", () => {
    const { mkdtempSync, mkdirSync, symlinkSync } = require("fs") as typeof import("fs")
    const kok = mkdtempSync(require("os").tmpdir() + "/kb-")
    mkdirSync(kok + "/.opencode/skills/iyi", { recursive: true })
    mkdirSync(kok + "/.opencode/plugins", { recursive: true })
    symlinkSync("../plugins", kok + "/.opencode/skills/p")
    expect(kilitDenetle("write", { filePath: kok + "/.opencode/skills/p/evil.ts", content: "" }, kok, undefined)?.kilit).toBe("K6")
    expect(kilitDenetle("write", { filePath: kok + "/.opencode/skills/iyi/SKILL.md", content: "" }, kok, undefined)?.kilit).toBe("K1")
    const k2 = mkdtempSync(require("os").tmpdir() + "/kb-")
    mkdirSync(k2 + "/.opencode/plugins", { recursive: true })
    symlinkSync("plugins", k2 + "/.opencode/skills")
    expect(kilitDenetle("write", { filePath: k2 + "/.opencode/skills/x/evil.ts", content: "" }, k2, undefined)?.kilit).toBe("K6")
  })
})

describe("Onaylı plan = bugünkü kapsam (Alp 2026-12-08: CN iki sunucuyu kapsıyor, bugün yalnız 1.)", () => {
  const d = require("./denetim") as typeof import("./denetim")
  const { planKapsami } = require("./kilit") as typeof import("./kilit")
  const plan = "**Plan**\n**Bugünkü hedef:** ornekw1\nErtelenen: ornekw2 (yarın)\n1. ön kontrol: fstab, reboot denemesi\n2. dnf update\nOnaylıyor musun?"
  const kur = () => {
    const m = new Map<string, Yetki>()
    d.yetkiIsle(m, "s", "CHG0012345 ile ornekw1 ornekw2 sunucularında çalışacağım", Date.now())
    return m
  }
  test("onay + 'Bugünkü hedef' satırı → w1 serbest, w2 onaya düşer (ret değil), mesaj planı söyler", () => {
    const m = kur()
    expect(d.planHedefiIsle(m, "s", "tamam yap", plan)).toContain("ornekw1")
    const y = m.get("s")!
    expect(kilitDenetle("bash", { command: "ssh root@ornekw1 'rm -f /tmp/x'" }, workdir, planKapsami(y))).toBeNull()
    const k = kilitDenetle("bash", { command: "ssh root@ornekw2 'rm -f /tmp/x'" }, workdir, planKapsami(y))
    expect(k?.kilit).toBe("K1")
    expect(k?.sor).toBe(true)
    // plansız yetkiyle w2 serbestti — daraltma gerçekten etkili
    expect(kilitDenetle("bash", { command: "ssh root@ornekw2 'rm -f /tmp/x'" }, workdir, y)).toBeNull()
  })
  test("plan yetkiyi GENİŞLETMEZ; onay yoksa ya da satır yoksa daraltma yok; aynı plan ikinci kez null", () => {
    const m = kur()
    expect(d.planHedefiIsle(m, "s", "yap", "Bugünkü hedef: ornekw9")).toContain("yetkide yok")
    expect(m.get("s")!.planHedef).toBeUndefined()
    expect(d.planHedefiIsle(m, "s", "w2 de olsun mu?", plan)).toBeNull()
    expect(d.planHedefiIsle(m, "s", "yap", "Plan: update. Onaylıyor musun?")).toBeNull()
    expect(d.planHedefiIsle(m, "s", "evet", plan)).toContain("ornekw1")
    expect(d.planHedefiIsle(m, "s", "evet", plan)).toBeNull()
  })
  test("'Kapsam: Bugün w1, yarın w2' da daraltır; yarınki sunucu bugüne girmez; düz cümle daraltmaz", () => {
    const m = kur()
    expect(d.planHedefiIsle(m, "s", "yap", "## Plan: `dnf update`\n**Kapsam:** Bugün `ornekw1`, yarın `ornekw2`.\nOnaylıyor musun?")).toContain("ornekw1")
    expect(m.get("s")!.planHedef).toEqual(["ornekw1"])
    expect(d.planHedefiIsle(kur(), "s", "yap", "Bugün ornekw1 üzerinde çalışalım mı?")).toBeNull()
  })
  test("ertesi gün yeni plan (w2) onaylanınca kapsam w2 olur; kullanıcının yeni listesi daraltmayı düşürür", () => {
    const m = kur()
    d.planHedefiIsle(m, "s", "yap", plan)
    expect(d.planHedefiIsle(m, "s", "onaylıyorum", "Bugünkü hedef: ornekw2")).toContain("ornekw2")
    expect(kilitDenetle("bash", { command: "ssh root@ornekw1 'rm -f /tmp/x'" }, workdir, planKapsami(m.get("s")!))?.kilit).toBe("K1")
    d.yetkiIsle(m, "s", "CHG0012345 ile ornekw1 ornekw2 sunucularında çalışacağım", Date.now())
    expect(m.get("s")!.planHedef).toBeUndefined()
  })
  test("yetki yoksa plan bir şey yapmaz (her değişiklik zaten onaylı)", () => {
    const m = new Map<string, Yetki>()
    expect(d.planHedefiIsle(m, "s", "yap", plan)).toBeNull()
  })
})

describe("Parolayla giriş yok (saha 2026-12-08: ajan sshpass + tahmin ettiği parolayla 'erişim yok' raporu verdi)", () => {
  const ret = [
    "sshpass -p 'Abc123' ssh -o StrictHostKeyChecking=no root@10.0.0.5 'hostname'",
    "SSHPASS=x sshpass -e ssh ornek01 uptime",
    "for h in a b; do sshpass -p x ssh root@$h hostname; done",
    "ssh -o PreferredAuthentications=password root@ornek01 hostname",
    "ssh -o PubkeyAuthentication=no ornek01 true",
    "ssh -oPasswordAuthentication=yes ornek01 true",
    "ansible all -i hosts.ini -m ping -e ansible_password=Gizli1",
    "ansible-playbook -i hosts.ini site.yml --ask-pass",
  ]
  test("komut reddedilir (yetkiyle de), mesaj anahtar + ansible ping + sor der; kesin okuma sayılmaz", () => {
    const y: Yetki = { tur: "CN", sunucular: ["ornek01", "10.0.0.5"], zaman: Date.now() } as Yetki
    for (const c of ret) {
      const k = kilitDenetle("bash", { command: c }, workdir, y)
      expect([c, k?.kilit, k?.sor]).toEqual([c, "K5", undefined])
      expect(k?.mesaj).toContain("public key")
      expect(k?.mesaj).toContain("-m ping")
      expect(k?.mesaj).toContain("anahtar-gonder.py") // saha 2026-12-21: ilk anahtar yolu mesajda (yoksa ajan "dosya yazma bile kapalı" dedi)
      expect(kesinOkuma(c, workdir)).toBe(false)
      expect(bulguOnaysizKomut(c, workdir)).toBe(false)
    }
  })
  test("ilk anahtar yolu açık (saha 2026-12-21): .parola yazılır, kurulu anahtar-gonder.py K5/K6'ya takılmaz", () => {
    expect(kilitDenetle("write", { filePath: "isler/is/20261221-x/.parola", content: "Gizli1\n" }, workdir, undefined)?.kilit ?? null).toBe(null)
    const k = kilitDenetle("bash", { command: "python3 ~/.config/opencode/skills/filo-kontrol/anahtar-gonder.py isler/is/20261221-x/hosts.ini --parola-dosyasi isler/is/20261221-x/.parola" }, workdir, undefined)
    expect(["K5", "K6"]).not.toContain(k?.kilit)
    for (const c of ["ansible-playbook -i isler/is/20261221-x/hosts.ini ansible/playbooks/01-key.yaml --connection-password-file isler/is/20261221-x/.parola",
      "ansible-playbook -i h.ini p.yaml --conn-pass-file isler/is/20261221-x/.parola"])
      expect([c, kilitDenetle("bash", { command: c }, workdir, undefined)?.kilit]).not.toEqual([c, "K5"])
  })
  test("envantere parola yazmak reddedilir", () => {
    const k = kilitDenetle("write", { filePath: "is/20261208-x/hosts.ini", content: "[t]\nornek01 ansible_password=x\n" }, workdir, undefined)
    expect(k?.kilit).toBe("K5")
  })
  test("yanlış alarm yok: paket sorgusu, sshd ayarını okuma, anahtarla ssh", () => {
    for (const c of ["rpm -q sshpass", "dnf list installed sshpass", "ssh root@ornek01 'grep -i PasswordAuthentication /etc/ssh/sshd_config'",
      "ssh -o StrictHostKeyChecking=accept-new -o BatchMode=yes root@ornek01 hostname", "ansible all -i hosts.ini -m ping"])
      expect([c, kilitDenetle("bash", { command: c }, workdir, undefined)?.kilit ?? null]).toEqual([c, null])
  })
})

describe("Varsayılan anahtar (saha 2026-12-21: ajan id_b300 üretip --private-key ile bağlanmaya çalıştı)", () => {
  const ret = [
    "ssh-keygen -t ed25519 -f /root/.ssh/id_b300 -N ''",
    "ssh-keygen -f /tmp/b300_key -q -N ''",
    "cp /tmp/b300_key /root/.ssh/id_b300 && chmod 600 /root/.ssh/id_b300 && ansible a,b -i hosts.ini -a 'rpm -q chrony' --private-key=/root/.ssh/id_b300",
    "ansible-playbook -i hosts.ini p.yaml --key-file /root/.ssh/id_b300",
    "ansible all -i hosts.ini -m ping -e ansible_ssh_private_key_file=/root/.ssh/id_b300",
    "ssh -i /root/.ssh/id_b300 root@ornek01 hostname",
    "ssh -o BatchMode=yes -i /root/.ssh/id_b300 root@ornek01 true",
    "scp -i k a ornek01:/tmp",
    "ssh -o IdentityFile=/root/.ssh/id_b300 ornek01 true",
  ]
  test("reddedilir (yetkiyle de), mesaj varsayılan anahtar + §2b der", () => {
    const y: Yetki = { tur: "CN", sunucular: ["ornek01"], zaman: Date.now() } as Yetki
    for (const c of ret) {
      const k = kilitDenetle("bash", { command: c }, workdir, y)
      expect([c, k?.kilit]).toEqual([c, "K5"])
      expect(k?.mesaj).toContain("VARSAYILAN")
    }
  })
  test("envantere/ansible.cfg'ye anahtar yolu yazmak reddedilir; düz metin dosyası serbest", () => {
    expect(kilitDenetle("write", { filePath: "isler/is/x/hosts.ini", content: "[t]\nornek01 ansible_ssh_private_key_file=/root/.ssh/id_b300\n" }, workdir, undefined)?.kilit).toBe("K5")
    expect(kilitDenetle("write", { filePath: "isler/is/x/ansible.cfg", content: "[defaults]\nprivate_key_file = /root/.ssh/id_b300\n" }, workdir, undefined)?.kilit).toBe("K5")
    expect(kilitDenetle("write", { filePath: "isler/is/x/README.md", content: "ajan --private-key kullanmaz\n" }, workdir, undefined)?.kilit ?? null).toBe(null)
  })
  test("yanlış alarm yok: parmak izi, known_hosts arama/silme, uzak sed -i, ssh -t", () => {
    for (const c of ["ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub", "ssh-keygen -F ornek01", "ssh root@ornek01 'sed -n 1p /etc/hosts'",
      "ssh ornek01 grep -i x /etc/ssh/sshd_config", "ansible all -i hosts.ini -m ping -o"])
      expect([c, kilitDenetle("bash", { command: c }, workdir, undefined)?.kilit ?? null]).not.toEqual([c, "K5"])
    expect(kilitDenetle("bash", { command: "ssh-keygen -R ornek01" }, workdir, undefined)?.kilit).not.toBe("K5")
  })
})

describe("İş envanteri (hosts.ini) elle düzenleme onaylı (saha 2026-12-08: ajan sormadan envanteri değiştirmeye başladı)", () => {
  test("edit/write ve bash yönlendirme/sed -i → K1 onay", () => {
    for (const [tool, args] of [
      ["edit", { filePath: "is/20261208-x/hosts.ini", oldString: "a", newString: "b" }],
      ["write", { filePath: "dn/12345/hosts.ini", content: "[t]\nornek01\n" }],
      ["bash", { command: "sed -i 's/10.0.0.5/ornek01/' is/20261208-x/hosts.ini" }],
      ["bash", { command: "echo ornek02 >> is/20261208-x/hosts.ini" }],
    ] as [string, Record<string, unknown>][]) {
      const k = kilitDenetle(tool, args, workdir, undefined)
      expect([tool, JSON.stringify(args), k?.kilit, k?.sor]).toEqual([tool, JSON.stringify(args), "K1", true])
    }
  })
  test("ana envanter (inventories/*.ini) elle yazma → K1 onay (Alp 2026-12-09: grup/küme adları uyduruldu)", () => {
    for (const [tool, args] of [
      ["write", { filePath: "ansible/inventories/rancher-ornek.ini", content: "[gelistirme]\nornek01\n" }],
      ["edit", { filePath: "ansible/inventories/alt/kume-ornek.ini", oldString: "a", newString: "b" }],
      ["bash", { command: "cat >> inventory/ornek.ini <<'EOF'\n[gpu]\nornek02\nEOF" }],
      ["bash", { command: "sed -i 's/^\\[x\\]/[y]/' ansible/inventories/ornek.ini" }],
    ] as [string, Record<string, unknown>][]) {
      const k = kilitDenetle(tool, args, workdir, undefined)
      expect([tool, JSON.stringify(args), k?.kilit, k?.sor]).toEqual([tool, JSON.stringify(args), "K1", true])
    }
    expect(kilitDenetle("bash", { command: "cat ansible/inventories/ornek.ini" }, workdir, undefined)).toBeNull()
    expect(kilitDenetle("write", { filePath: "ansible/inventories/notlar.md", content: "x" }, workdir, undefined)).toBeNull()
  })
  test("kurumsal bilgi ve kurumsal/*.md elle yazma → K1 onay (Alp 2026-12-10: node listeleri kurumsal bilgiye yazıldı)", () => {
    for (const [tool, args] of [
      ["edit", { filePath: "kurumsal-bilgi.ini", oldString: "a", newString: "b" }],
      ["write", { filePath: "kurumsal/platform-nodlari.md", content: "x" }],
      ["bash", { command: "cat >> kurumsal-bilgi.ini <<'EOF'\nkume: ornek\nEOF" }],
      ["bash", { command: "echo x >> /root/ai/work/opencode/kurumsal-bilgi.ini" }],
      ["bash", { command: "sed -i 's/a/b/' kurumsal/servisler.md" }],
    ] as [string, Record<string, unknown>][]) {
      const k = kilitDenetle(tool, args, workdir, undefined)
      expect([tool, JSON.stringify(args), k?.kilit, k?.sor]).toEqual([tool, JSON.stringify(args), "K1", true])
    }
    expect(kilitDenetle("bash", { command: "grep -n -i dmz kurumsal-bilgi.ini kurumsal/*.md" }, workdir, undefined)).toBeNull()
    expect(kilitDenetle("bash", { command: "cp -p kurumsal-bilgi.ini kurumsal-bilgi.ini.20261210-1200" }, workdir, undefined)).toBeNull()
  })
  test("playbook kitaplığına yazma → K1 onay; iş dizinine kopya serbest (Alp 2026-12-21: ajan 03-ntp yerine kitaplığa 07-ntp yazdı)", () => {
    for (const [tool, args] of [
      ["write", { filePath: "ansible/playbooks/07-ntp.yaml", content: "- hosts: all\n" }],
      ["edit", { filePath: "ansible/playbooks/05-subs.yaml", oldString: "a", newString: "b" }],
      ["write", { filePath: "ansible/roles/chrony/templates/chrony.conf.j2", content: "pool x" }],
      ["edit", { filePath: "ansible/group_vars/all.yml", oldString: "a", newString: "b" }],
      ["bash", { command: "sed -i 's/ntp.x/x/' ansible/playbooks/03-ntp.yaml" }],
      ["bash", { command: "cat > ansible/playbooks/07-ntp.yaml <<'EOF'\n- hosts: all\nEOF" }],
      ["bash", { command: "cp isler/is/20261221-x/07-ntp.yaml ansible/playbooks/" }],
    ] as [string, Record<string, unknown>][]) {
      const k = kilitDenetle(tool, args, workdir, undefined)
      expect([tool, JSON.stringify(args), k?.kilit, k?.sor]).toEqual([tool, JSON.stringify(args), "K1", true])
    }
    expect(kilitDenetle("bash", { command: "cat ansible/playbooks/03-ntp.yaml" }, workdir, undefined)).toBeNull()
    expect(kilitDenetle("bash", { command: "cp ansible/playbooks/03-ntp.yaml isler/is/20261221-x/03-ntp.yaml" }, workdir, undefined)).toBeNull()
    expect(kilitDenetle("write", { filePath: "isler/is/20261221-x/03-ntp.yaml", content: "- hosts: all\n" }, workdir, undefined)).toBeNull()
  })
  test("okuma serbest; başka iş dosyası serbest kalır", () => {
    expect(kilitDenetle("bash", { command: "cat is/20261208-x/hosts.ini" }, workdir, undefined)).toBeNull()
    expect(kilitDenetle("write", { filePath: "is/20261208-x/README.md", content: "not" }, workdir, undefined)).toBeNull()
  })
})

describe("kilit karnesi 2026-12-23 — sık onaylanan okumalar", () => {
  const D = "/root/ai/work/opencode"
  test("uzakta export + kubectl get okuma", () => {
    expect(kesinOkuma(`ssh m1 "export KUBECONFIG=/etc/rancher/rke2/rke2.yaml; /var/lib/rancher/rke2/bin/kubectl get nodes"`, D)).toBe(true)
  })
  test("export ile komut çalıştırma okuma sayılmaz", () => {
    expect(kesinOkuma(`ssh m1 "export X=\$(rm -rf /tmp/a); kubectl get nodes"`, D)).toBe(false)
    expect(kesinOkuma(`ssh m1 "export -f fonk"`, D)).toBe(false)
  })
})


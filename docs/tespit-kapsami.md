# Tespit Kapsamı — MITRE ATT&CK Eşlemesi

Lab'daki her tespit; kapsadığı MITRE ATT&CK taktiği ve tekniği, tetiklendiği düzlem
(ağ = Suricata, host = Wazuh), kural ID'si ve doğrulamak için kullanılan komutla birlikte.
"Araçları kurdum" değil "tespit ediyorum"un kanıtı budur.

Düzlem: **A** = Suricata NIDS · **H** = Wazuh HIDS (FIM/auditd/korelasyon) · **Tİ** = tehdit istihbaratı.

---

## Keşif (TA0043)

| Teknik | Tespit | Düzlem | Kural ID | Doğrulama |
|---|---|---|---|---|
| T1046 Ağ Servis Taraması | Port taraması | A | 9000002 | `nmap -sS -p- <hedef>` |
| T1046 | NULL / FIN / XMAS / UDP tarama | A | 9000010-13 | `nmap -sN/-sF/-sX/-sU <hedef>` |

## Kimlik Bilgisi Erişimi (TA0006)

| Teknik | Tespit | Düzlem | Kural ID | Doğrulama |
|---|---|---|---|---|
| T1110 Brute Force | SSH brute force | A | 9000001, 9000030 | `hydra -l x -P liste ssh://<hedef>` |
| T1110 | MySQL / Telnet / FTP brute force | A | 9000031-33 | `hydra ... mysql://<hedef>` |
| T1003.008 OS Credential Dumping | `/etc/shadow` okuma / hash dump | H (auditd) | 100350 | `sudo cat /etc/shadow` |
| T1552.004 Özel Anahtar | SSH özel anahtar okuma | H (auditd) | 100351 | `cat ~/.ssh/id_rsa` |

## Yürütme / Yetki Yükseltme (TA0004)

| Teknik | Tespit | Düzlem | Kural ID | Doğrulama |
|---|---|---|---|---|
| T1548.003 Sudo | sudo GTFOBins kaçışı root koştu | H | 100300 / 100310 | `sudo find /etc/hostname -exec id \;` |
| T1548.001 Setuid (capability) | `cap_setuid` istismarı | H | 100311 | `cap_setuid+ep` olan ikili → uid 0 |

## Kalıcılık (TA0003)

| Teknik | Tespit | Düzlem | Kural ID | Doğrulama |
|---|---|---|---|---|
| T1053.003 Cron | cron görevi oluşturuldu | H (FIM) | 100321 | `/etc/cron.d/x` yaz |
| T1543.002 Systemd Servisi | systemd unit oluşturuldu | H (FIM) | 100322 | `/etc/systemd/system`'e `.service` |
| T1098.004 authorized_keys | SSH anahtar arka kapısı | H (FIM) | 100320 | `>> ~/.ssh/authorized_keys` |
| T1548.001 SUID | SUID ikili oluşturuldu | H (auditd) | 100331 | `chmod u+s /tmp/x` |
| T1547.006 Kernel Modülü | modül yükleme | H (auditd) | 100332 | `modprobe dummy` |
| T1136.001 Hesap oluşturma | yeni yerel hesap | H (auditd) | 100330 | `useradd` |

## Savunma Atlatma (TA0005)

| Teknik | Tespit | Düzlem | Kural ID | Doğrulama |
|---|---|---|---|---|
| T1070.002 Linux Logları Temizleme | `/var/log` altında silme/truncate | H (auditd) | 100340 | `truncate -s0 /var/log/auth.log` |
| T1070.003 Komut Geçmişi Temizleme | `.bash_history` silme | H | 100341 | `cat /dev/null > ~/.bash_history` |
| T1562.006 Gösterge Engelleme | auditd kurcalama | H | 100342 | `auditctl -D` |
| T1070.004 Dosya Silme | güvenli silme (`shred`) | H | 100343 | `shred -u <dosya>` |

## Komuta-Kontrol (TA0011)

| Teknik | Tespit | Düzlem | Kural ID | Doğrulama |
|---|---|---|---|---|
| T1071.004 DNS | DNS tünelleme (hacim / uzun etiket / entropi) | A | 9000130, 9000133-135 | yüksek hızlı kodlanmış alt alan sorguları |
| T1095 Uygulama-Dışı Katman | ICMP tünel (büyük ping) | A | 9000131 | `ping -s 1000 <hedef>` |
| T1071.001 Uygulama Katmanı | şüpheli araç User-Agent + beaconing | A | 9000141-142 | `curl -A meterpreter ...` |

## Sızdırma (TA0010)

| Teknik | Tespit | Düzlem | Kural ID |
|---|---|---|---|
| T1048.003 Alternatif Protokolle Sızdırma | DNS exfil (uzun kodlu sorgular) | A | 9000134 |

## Yanal Hareket (TA0008)

| Teknik | Tespit | Düzlem | Kural ID | Doğrulama |
|---|---|---|---|---|
| T1021.004 SSH | host-to-host iç SSH | H | 100352 | hedeften `ssh user@<iç-host>` |

## Toplama (TA0009)

| Teknik | Tespit | Düzlem | Kural ID | Doğrulama |
|---|---|---|---|---|
| T1560.001 Araçla Arşivleme | hassas veri arşivleme (tar/zip) | H (auditd) | 100353 | `tar czf /tmp/loot.tgz /etc` |

## Etki (TA0040)

| Teknik | Tespit | Düzlem | Kural ID | Doğrulama |
|---|---|---|---|---|
| T1486 Etki için Şifreleme | toplu dosya değişimi | H (korelasyon: 60 sn'de 10 FIM, aynı ajan, level 14) | 100370 | test klasöründe hızlı şifreleme döngüsü |

## Exploit / İlk Erişim (TA0001)

Suricata kuralları 9000050-9000059 ve 9000080-9000091 klasik Metasploitable exploit'lerini
(vsftpd backdoor, Samba usermap, distcc, Shellshock, Log4Shell) ve web saldırılarını (SQLi,
XSS, LFI, RFI, komut enjeksiyonu, web-shell yükleme) kapsar; hepsi T1190 etiketli.

---

## Normalizasyon & tuning

- **Suricata → Wazuh köprü kuralları** (100200–100222): normalize Suricata olaylarını
  gruplara ayırır (recon, brute_force, exploit_attempt, web, post_exploitation, c2, dos).
- **False-positive tuning** (100390–100391): apt `eipp.log.xz`, `.dpkg-new`, swap dosyaları,
  kernel-modül gürültüsünü bastırır. Gürültüyü ayıklamak *tespit mühendisliğinin ta kendisidir*.
- **SOAR denetim izi** (100400): her otomatik müdahale `soar-aksiyon` decoder'ı ile SIEM'e
  geri loglanır.

## Tehdit istihbaratı (Tİ)

Karar motorunun risk skoruna beslenir: **AbuseIPDB** (kötüye kullanım güveni 0–100),
**MISP** (IOC eşleşmesi), **GreyNoise** (gürültü mü hedefli mi). Korunan altyapı ve lab test
IP'leri her zaman `atla`ya skorlanır.

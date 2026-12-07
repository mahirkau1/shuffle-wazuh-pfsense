# Mini-SOC — Ev Lab'ı Blue-Team Tespit & Otomatik Müdahale Sistemi

> Tamamen izole bir ev lab'ında kurulmuş küçük bir SOC: **ağ + host tespiti** tek bir
> SIEM'e akar, bir **SOAR karar motoru** her alarmı risk skoruna çevirir ve skora göre
> **iki katmanlı otomatik izolasyonu** (ağ + host) tetikler — insan onayı (human-in-the-loop)
> ile birlikte. Baştan sona elle kuruldu ve MITRE ATT&CK'e eşlendi.

![durum](https://img.shields.io/badge/durum-aktif-brightgreen)
![stack](https://img.shields.io/badge/stack-pfSense%20%7C%20Suricata%20%7C%20Wazuh%20%7C%20Shuffle%20%7C%20MISP-blue)
![mitre](https://img.shields.io/badge/MITRE%20ATT%26CK-eslendi-red)
![lisans](https://img.shields.io/badge/lisans-MIT-lightgrey)

---

## Proje nedir?

Küçük, gerçek bir SOC gibi davranan bir ev lab'ı. Bir saldırgan makine gerçek teknikleri
(keşif, brute force, yetki yükseltme, kimlik bilgisi erişimi, C2, DoS, fidye yazılımı
simülasyonu) bilerek zafiyetli hedeflere uygular. Her teknik ağ veya host katmanında
**tespit edilir**, tek bir SIEM'e **normalize edilir**, alarmlara **korele edilir**, bir
otomasyon motoru tarafından **risk skoruna çevrilir** ve skora göre **otomatik izole edilir,
analist onayına yükseltilir ya da sadece loglanır.**

Her şey internete çıkışı olmayan izole bir lab segmentinde çalışır. Amaç saldırmak değildi;
amaç bir blue-team gibi saldırının etrafına **tespit ve müdahaleyi** kurmaktı.

**Neden yaptım?** SOC analisti olarak çalışıyorum ve güvenlik mühendisliğine (IDS/IPS, SIEM,
SOAR kurulumu ve tuning) geçmek istiyorum. Bu lab, onu elle öğrendiğim yer: bir tespit yaz,
saldır, tetiklendiğini gör, gürültüyü ayıkla, bir aksiyona bağla.

---

## Mimari

```mermaid
flowchart LR
    subgraph LAB["Lab segmenti - 10.10.10.0/24"]
        KALI["Kali saldirgan<br/>192.168.1.122"]
        META["Metasploitable<br/>ag hedefi"]
        UBU["Ubuntu hedef<br/>Wazuh ajan - HIDS"]
    end

    subgraph EDGE["Sinir"]
        PF["pfSense guvenlik duvari<br/>Suricata NIDS - WAN"]
    end

    subgraph CORE["Tespit & Mudahale cekirdegi"]
        BR["soar-bridge<br/>EVE JSON normalize<br/>UDP 5140"]
        WZ["Wazuh<br/>manager + indexer + dashboard"]
        SH["Shuffle SOAR<br/>risk skoru + playbook"]
        MISP["MISP<br/>tehdit istihbarati"]
    end

    KALI -->|saldiri| META & UBU
    META & UBU -->|trafik| PF
    PF -->|Suricata EVE JSON| BR
    BR -->|normalize syslog| WZ
    BR -->|webhook| SH
    UBU -->|ajan HIDS olaylari| WZ
    WZ -->|alarm webhook| SH
    MISP -->|IOC beslemesi| SH
    SH -->|ag blogu| PF
    SH -->|host izolasyon| UBU
```

**İki tespit düzlemi, tek SIEM:** Suricata pfSense WAN arayüzünde tüm lab trafiğini
izler; `soar-bridge` olayları normalize edip hem Wazuh'a (syslog) hem Shuffle'a (webhook)
iletir. Ubuntu'daki Wazuh ajanı FIM, auditd, SCA (CIS), rootcheck ve zafiyet olaylarını
doğrudan manager'a gönderir.

> Topoloji, IP'ler ve veri akışının detayı: [`docs/mimari.md`](docs/mimari.md)

![pfSense Dashboard](docs/images/10-pfsense-dashboard.png)
*pfSense — VirtualBox üzerinde, WAN `192.168.1.151` / LAN `10.10.10.1`, Suricata IDS/IPS aktif.*

---

## Canlı panel

Tek bir "ULTRA" saldırı kampanyası sonrası Wazuh paneli — **2.544 alarm**, hem host hem
ağ tarafından:

![Wazuh Dashboard](docs/images/01-wazuh-dashboard.png)

Panelden gerçek veriler:

| Metrik | Değer |
|---|---|
| En çok saldıran IP | `192.168.1.122` (Kali) — 1.371 alarm |
| En çok tetiklenen kural | Collection tar/zip (569), FTP brute (360), Nmap NSE (212) |
| En çok hedef | Ajan (2.782), wazuh (1.887), metasploitable (1.561) |
| MITRE (üst teknikler) | Archive via Utility 569, Network Service Discovery 356, Valid Accounts 218 |
| SOAR müdahalesi | `izole → Ajan (10.10.10.20)` ×12, `host-izole → ubuntu-hedef` ×6 |

Önem seviyesi dağılımı: level 10 (%48.66), level 12 (%21.82), level 8 (%15.29) — yani
alarmların çoğu gerçek saldırı seviyesinde, gürültü değil.

---

## SOAR karar motoru (en çok gurur duyduğum kısım)

"Alarm geldi → her şeyi blokla" tarzı ikili otomasyon hem tehlikeli hem gerçekçi değil.
Bu lab, her alarmı 0–100 risk skoruna çeviren bir **skorlama motoru**
(`soar/shuffle/karar_motoru.py`) kullanır ve dört karar katmanına yönlendirir:

```mermaid
flowchart TD
    A["Alarm gelir<br/>Wazuh / Suricata"] --> B{"Korunan altyapi<br/>veya lab test IP'si?"}
    B -->|Evet| SKIP["atla - dokunma"]
    B -->|Hayir| C["Risk skoru hesapla"]
    C --> D{"Skor"}
    D -->|">= 80"| E["OTO-IZOLE<br/>ag + host, bildir"]
    D -->|"50 - 79"| F["ONAY-ISTE<br/>analist onayina gonder"]
    D -->|"20 - 49"| G["BILDIR<br/>logla, izle"]
    D -->|"< 20"| H["ATLA<br/>dusuk sinyal"]
```

**Skor girdileri:** alarm seviyesi (×2.5, max 40) · AbuseIPDB itibarı (0–25) · MISP IOC
eşleşmesi (+20) · GreyNoise kararı (±10) · yetki yükseltme kuralı (+15) · kritik MITRE
taktiği (+15). Korunan altyapı (güvenlik duvarı, SIEM, loopback) ve bilinen lab test
IP'leri **asla izole edilmez** — otomasyonun kendi kontrol düzlemini çökertmemesi için sert
bir güvenlik tabanı.

Shuffle'da üç playbook çalışıyor — **Wazuh Alarm**, **Suricata Alarm**, **MISP Proaktif Engel**:

![Shuffle Workflows](docs/images/04-shuffle-workflows.png)

**Wazuh Alarm** akışı (webhook → `Karar izole` → koşullu dallar → pfSense/host aksiyonu):

![Wazuh Alarm workflow](docs/images/02-shuffle-wazuh-workflow.png)

**Suricata Alarm** akışı — MISP IP sorgusu + pfSense uygulama adımıyla:

![Suricata Alarm workflow](docs/images/06-shuffle-suricata-workflow.png)

**MISP Proaktif Engel** — saatlik çalışıp MISP'ten bilinen kötü IP'leri önden bloklar:

![MISP Proaktif workflow](docs/images/05-shuffle-misp-workflow.png)

Her karar Telegram'a (`mahir_soar_bot`) düşer:

![Telegram bot](docs/images/07-telegram-bot.png)

---

## İki katmanlı izolasyon

```mermaid
flowchart LR
    SH["Shuffle SOAR"] -->|"1 - API"| PF["pfSense<br/>KARANTINA alias"]
    SH -->|"2 - active response"| HOST["Host iptables<br/>SOAR_IZOLE DROP"]
    PF -.->|ag seviyesinde kesme| X["Ele gecirilen makine"]
    HOST -.->|host seviyesinde kesme| X
```

1. **Ağ (pfSense):** Shuffle, host IP'sini pfSense API ile `KARANTINA` alias'ına ekler →
   ağ geçidinde kesilir.
2. **Host (ajan):** Wazuh active-response `host-izolasyon.sh`'i çalıştırır → yerel iptables,
   sadece Wazuh manager'a izin verir (rapor + geri alma için). Durum, marker dosyasından
   değil gerçek `SOAR_IZOLE` iptables kuralından okunur.

pfSense alias'ları — `KARANTINA`, `LAB_HOMENET`, `MISP_Block`, `SOAR_Block`:

![pfSense Aliases](docs/images/08-pfsense-aliases.png)

Servisler (Suricata, ntpd — saat senkronu, syslogd hepsi aktif):

![pfSense Services](docs/images/09-pfsense-services.png)

---

## Tespit kapsamı

Her kuralın MITRE ATT&CK eşlemesi + test komutu: [`docs/tespit-kapsami.md`](docs/tespit-kapsami.md). Özet:

| MITRE Taktiği | Teknik (örnek) | Düzlem | Kural ID |
|---|---|---|---|
| Keşif | Port/ağ taraması | Suricata | 9000002, 9000010-13 |
| Kimlik Bilgisi Erişimi | Brute force (SSH/MySQL/Telnet/FTP) | Suricata | 9000001, 9000030-37 |
| Kimlik Bilgisi Erişimi | `/etc/shadow` okuma, SSH anahtarı (T1003.008, T1552.004) | Wazuh auditd | 100350–100351 |
| Kalıcılık | cron, systemd, SUID, hesap, kernel modülü | Wazuh FIM+auditd | 100320–100332 |
| Savunma Atlatma | log temizleme, history silme, auditctl, shred (T1070) | Wazuh auditd | 100340–100343 |
| Komuta-Kontrol | ICMP tünel, beaconing, şüpheli UA (T1071) | Suricata | 9000131, 9000141-142 |
| C2 / Sızdırma | DNS tünelleme (T1071.004 / T1048) | Suricata | 9000130, 9000133–9000135 |
| Yanal Hareket | iç ağda SSH (T1021.004) | Wazuh | 100352 |
| Toplama | hassas veri arşivleme tar/zip (T1560) | Wazuh auditd | 100353 |
| Etki | fidye yazılımı toplu şifreleme (T1486) | Wazuh korelasyon | 100370 |

Gürültü susturma kuralları (100390–100391) bilinen zararsız aktiviteyi (apt, dpkg, swap)
bastırır ki gerçek sinyal görünür kalsın.

---

## Teknoloji

| Katman | Araç |
|---|---|
| Güvenlik duvarı / yönlendirme | pfSense (müdahale için REST API) |
| Ağ IDS | Suricata (özel kurallar) |
| SIEM / HIDS | Wazuh (manager, indexer, dashboard, ajan) |
| SOAR / orkestrasyon | Shuffle (workflow, Python aksiyon, insan onayı) |
| Tehdit istihbaratı | MISP, AbuseIPDB, GreyNoise |
| Normalizasyon | özel Python köprü (Suricata EVE → syslog + webhook) |
| Saldırı simülasyonu | nmap, hydra, Metasploit, hping3, GTFOBins |

Ağ hedefi — Metasploitable 2 (bilerek zafiyetli: DVWA, Mutillidae, phpMyAdmin...):

![Metasploitable](docs/images/03-metasploitable.png)

---

## Repo yapısı

```
shuffle-wazuh-pfsense/
├── README.md
├── docs/
│   ├── mimari.md                  # topoloji, IP, veri akışı, izolasyon tasarımı
│   ├── tespit-kapsami.md          # tam MITRE ATT&CK kural eşlemesi
│   ├── cikarilan-dersler.md       # tespit mühendisliği hikayeleri
│   ├── yayinlama.md               # tek komut push + secret temizliği
│   └── images/                    # panel / workflow ekran görüntüleri
├── detection/
│   ├── suricata/custom.rules      # 9000xxx ağ kuralları
│   └── wazuh/{rules,decoders,auditd}
├── soar/
│   ├── bridge/                    # suricata_to_shuffle.py (EVE normalize)
│   ├── shuffle/                   # karar_motoru.py (karar motoru) + node'lar
│   └── active-response/           # host-izolasyon.sh
├── attack-simulation/             # kampanya scriptleri (sadece lab hedefi)
└── dashboards/                    # Wazuh panel export (.ndjson)
```

---

## Kurulum (üst seviye)

Tek tuşla deploy değil; değer her parçayı anlamakta:

1. İzole lab segmenti kur (pfSense lab ile ağın geri kalanı arasında; lab hedeflerine
   outbound NAT yok).
2. pfSense WAN'da Suricata'yı aç, `detection/suricata/custom.rules`'u yükle.
3. Wazuh'u (manager/indexer/dashboard) kur; Ubuntu ajanını kaydet; özel kural, decoder ve
   auditd kurallarını yükle.
4. soar-bridge'i çalıştır (UDP 5140 dinler, Wazuh + Shuffle'a iletir) — `.env` kullan
   (bkz. `.env.example`).
5. Shuffle workflow'larını içe aktar; `karar_motoru.py`'yi koy; pfSense + host izolasyon
   aksiyonlarını ve onay akışını bağla.
6. `attack-simulation/` scriptlerini çalıştır ve pipeline'ın yanmasını izle.

> ⚠️ **Sadece lab.** Saldırı scriptleri, izole bir segmentte sahip olduğum makineleri hedef
> alır. Hiçbiri sana ait olmayan sistemlerde çalıştırılmak için değildir. Kullanmadan önce
> `CHANGE_ME_LAB_PASS` ve tüm `.env` değerlerini kendi değerlerinle değiştir.

---

## Çıkarılan dersler

İlginç kısım araçların çalışması değildi — bozulan şeylerdi. Tespit mühendisliği dersleri
(NAT arkasındaki sensörün herkesi güvenlik duvarı göstermesi, false positive'lerin gerçek
alarmı boğması, VM saat kayması yüzünden sağlıklı pipeline'ın ölü görünmesi, Python
yorumundaki bir `$` işaretinin SOAR workflow'unu 30 dakika asması)
[`docs/cikarilan-dersler.md`](docs/cikarilan-dersler.md) dosyasında.

---

## Yazar

**Mahir Kay** (mahirkau1) — Güvenlik Mühendisliğine geçen SOC Analisti (IDS/IPS, SIEM, SOAR).
İstanbul, Türkiye · [github.com/mahirkau1](https://github.com/mahirkau1)

*Baştan sona tek başıma kurdum ve debug ettim — portfolyo projesi.*

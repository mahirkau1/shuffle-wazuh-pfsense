# Çıkarılan Dersler (Tespit Mühendisliği)

Araçların sorunsuz kurulması bana bir şey öğretmedi. Bu hatalar öğretti. Her biri şöyle
yazıldı: **belirti → önce neyi yanlış suçladım → gerçek kök neden → çözüm → ders.**

---

## 1. NAT arkasındaki sensör herkesi güvenlik duvarı gösterir

**Belirti:** DNS tünelleme ve diğer giden tespitler, kurallar doğru ve trafik gerçek olsa
bile hiç tetiklenmedi.

**Önce suçladığım:** kural sözdizimi. DNS kurallarını birkaç kez yeniden yazdım (bir gerçek
hata vardı: `dns.query` content'siz ve motorun reddettiği `bsize` — `pcre` ile düzeldi).

**Gerçek kök neden:** Suricata sensörü pfSense **WAN** arayüzünde, yani trafiği **NAT'tan
sonra** görüyor. Her iç host'un kaynak IP'si güvenlik duvarının WAN adresine yeniden
yazılmıştı. Köprümün `IGNORE_IPS` listesinde o adres vardı — yani **her iç host'tan gelen
tüm giden alarmları sessizce düşürüyordu.**

**Çözüm:** NAT sonrası güvenlik duvarı adresini `IGNORE_IPS`'ten çıkardım (gerçek ağ geçidi
adreslerini bıraktım). Alarmlar anında geldi.

**Ders:** sensörün yeri, hangi kimliği görebileceğini belirler. WAN/NAT-sonrası sensör tüm iç
host'ları tek IP'ye indirir — giden bir alarmı belli bir host'a bağlamak için LAN/SPAN sensörü
(ya da NAT state tablosu) gerekir.

---

## 2. False positive sadece rahatsız etmez — gerçek alarmı gömer

**Belirti:** her şey bağlandıktan sonra panel bir alarm duvarıydı ama gerçek saldırılar hiçbir
yerde görünmüyordu.

**Kök neden:** rutin OS aktivitesi sürekli kural tetikliyordu — `apt`'nin yazdığı
`eipp.log.xz` bir log-tamper kuralını arka arkaya 10 kez tetikledi, `.dpkg-new` dosyaları
kalıcılık FIM kurallarını, kernel-modül hareketi bir diğerini.

**Çözüm:** bilinen zararsız desenleri bastıran, dar kapsamlı tuning kuralları (100390–100391)
level 0'da.

**Ders:** gürültü içinde göremediğin tespit, tespit değildir. Tuning "tespitleri kapatmak"
değil — gerçek olanları görünür kılmaktır. Günlük işin çoğu budur.

---

## 3. Sağlıklı bir pipeline tamamen ölü görünebilir — saate bak

**Belirti:** tam bir saldırı kampanyası koştum, alarmların `alerts.json`'a yazıldığını
doğruladım, tüm servisler aktif, disk yeterli — ama panel "Son 30 dakika"da **hiçbir şey**
göstermiyordu.

**Önce suçladığım:** indexer, disk alanı, pipeline'ın bozulması.

**Gerçek kök neden:** Wazuh VM'inin saati gerçek saatten **~4 saat geriydi** (suspend/resume
sonrası VM kayması). Alarmlar gayet üretiliyordu — en yeni alarmın zaman damgası dakika dakika
ilerliyordu — ama her alarm 4 saat geçmişe damgalanıyor, panelin gerçek zaman penceresine
hiç girmiyordu.

**Çözüm:** her VM'de `chrony` + `timedatectl set-ntp true` ile saati senkron tut ve büyük
kaymaları otomatik adımla.

**Ders:** zaman, bir SIEM'de taşıyıcı bir bağımlılıktır. Korelasyon pencereleri, "son N dakika"
görünümleri ve çok kaynaklı sıralama saat kayması altında sessizce bozulur, hiçbir hata vermez
— sadece boş görünür. Her node'da NTP opsiyonel değildir.

---

## 4. Python yorumundaki bir `$` SOAR workflow'unu 30 dakika astı

**Belirti:** Shuffle "Wazuh Alarm" workflow'u hiç bitmedi — 30 dakika sonra platformun
temizleme botu kesti. Hata: `$abuseipdb is not accessible in this action`.

**Önce suçladığım:** karar motoru Python kodu (enrichment değişkenleri zaten boş string'e
ayarlıydı).

**Gerçek kök neden:** Shuffle, `$node` referanslarını çalıştırmadan önce **tüm kod string'ini**
tarayarak çözer — `$abuseipdb`'nin bir Python **yorumunda** olması umurunda değil. `abuseipdb`
diye node yoktu, referans çözülemedi, aksiyon asıldı, workflow timeout'a kadar takıldı.

**Çözüm:** gerçek bir node'a karşılık gelmeyen her `$`'ı kaldırdım — yorumlar dahil.

**Ders:** orkestratörünün template/yerine-koyma modelini bil. Ham metin üzerinde (ayrıştırılmış
dil değil) çalışan değişken enjeksiyonu, string ve yorumlardaki değişkenleri de "bulur". Asılı
bir otomasyon node'u, başarısız olandan beterdir — tüm playbook'u sessizce bloklar.

---

## 5. İzolasyon durumu marker'dan değil, uygulama noktasından okunmalı

**Belirti:** host izolasyonu "zaten izole" diyordu ama host hâlâ tam ağ erişimine sahipti —
iptables'ta blok yoktu.

**Kök neden:** active-response script'i durumu bir marker dosyasıyla takip ediyordu; dosya ve
gerçek iptables kuralı birbirinden kaymıştı (reboot kuralları sildi ama dosyayı silmedi).

**Çözüm:** durumu, gerçek `SOAR_IZOLE` iptables kuralından oku ve aksiyon alındığında Wazuh'a
geri raporla.

**Ders:** bir kontrolün devrede olup olmadığının gerçeği, uygulama noktasında yaşar. Kendisine
sorabilecekken durum için bir vekile güvenme.

---

## 6. Alt-ağlar arası yönlendirme ajanın sessizce dayandığı bir bağımlılıktır

**Belirti:** Wazuh ajanı sürekli "disconnected"a düşüyordu; ağ geçidi iyi olsa da hedef
manager'a ulaşamıyordu.

**Kök neden:** manager VM'indeki dönüş rotası reboot/suspend sonrası kayboluyordu, yani
manager→ajan cevaplarının dönüş yolu yoktu.

**Çözüm:** reboot'ta ölen elle eklenmiş `ip route` yerine, ayrı bir netplan drop-in ile kalıcı
rota.

**Ders:** HIDS, ajan ile manager arasında kararlı çift yönlü yönlendirmeye dayanır. CLI'da
eklenen rota geçicidir — kalıcı yap, yoksa aslında sağlıklı olan ajanları "kaybedersin".

---

## 7. Sessizce atlayan bir denetim sana hiçbir şey söylemez

**Belirti:** SCA (CIS benchmark) "no scans available" gösteriyordu.

**Kök neden:** CIS politikası, kurulu Ubuntu sürümüyle eşleşmeyen tam bir OS-sürüm string'ine
kapı koymuştu, bu yüzden tüm politika atlandı — başarısız değil, **atlandı**.

**Çözüm:** politikanın sürüm kontrolünü eşleşecek şekilde ayarladım; benchmark çalıştı ve gerçek
bir uyum skoru üretti.

**Ders:** atlayan uyum aracı, şöyle bir bakışta geçen araçla aynı görünür. Yeşil (ya da boş) bir
sonuca güvenmeden önce taramanın gerçekten *çalıştığını* doğrula.

---

### Asıl ders

Bu yedi sorunun altısı kural-yazma sorunu değildi — **pipeline, zaman, yönlendirme, yerleşim ve
araç** sorunlarıydı. Tespit mühendisliği belki %20 tespiti yazmak, %80 ise sinyalin kablodan
analistin ekranına yolculuğunda bozulmadan, atfedilebilir ve görünür kalmasını sağlamaktır.

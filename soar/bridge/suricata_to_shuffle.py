#!/usr/bin/env python3
import ipaddress, json, logging, os, re, socket, time, urllib.error, urllib.request

WEBHOOK = os.environ.get("SHUFFLE_WEBHOOK_URL", "")
HOST = os.environ.get("LISTEN_HOST", "0.0.0.0")
PORT = int(os.environ.get("LISTEN_PORT", "5140"))
DEDUP_SECONDS = int(os.environ.get("DEDUP_SECONDS", "300"))
MAX_SEVERITY = int(os.environ.get("MAX_SEVERITY", "3"))
IGNORE_IPS = {i.strip() for i in os.environ.get("IGNORE_IPS", "").split(",") if i.strip()}
IGNORE_SIDS = {int(s) for s in os.environ.get("IGNORE_SIDS", "").split(",") if s.strip().isdigit()}
# SIEM kopyasi: her alarm (dedup'tan once) Wazuh'a syslog/JSON olarak da gider
WAZUH = os.environ.get("WAZUH_SYSLOG", "")   # ornek: 192.168.1.119:514
_wz_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
# Korunan (bizim) adresler: alarmda kaynak bunlardan biriyse saldirgan hedef taraftadir
PROTECTED = [ipaddress.ip_network(n.strip()) for n in os.environ.get(
    "PROTECTED_NETS", "10.10.10.0/24,192.168.1.151/32,192.168.1.152/32").split(",") if n.strip()]

# Varlik envanteri: hedef IP (veya IP:port) -> makine adi. Alarm hangi sunucuya yapildi?
ASSETS = {}
for parca in os.environ.get("ASSETS",
        "192.168.1.152=metasploitable,10.10.10.30=metasploitable,"
        "192.168.1.151:2222=ubuntu-hedef,10.10.10.20=ubuntu-hedef,"
        "192.168.1.151=pfsense,10.10.10.1=pfsense,10.10.10.10=soc").split(","):
    if "=" in parca:
        k, v = parca.split("=", 1)
        ASSETS[k.strip()] = v.strip()

def hedef_bul(ip, port):
    return ASSETS.get("%s:%s" % (ip, port)) or ASSETS.get(str(ip)) or "bilinmiyor"

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("bridge")
last_sent = {}   # (src_ip, signature_id) -> zaman
son_wazuh = {}   # ayni alarmin EVE + kisa satir kopyasini Wazuh'a iki kez gondermemek icin

def extract_eve(msg):
    s = msg.find("{")
    if s == -1:
        return None
    try:
        return json.loads(msg[s:])
    except json.JSONDecodeError:
        return None

# Klasik (fast.log) formatindaki kisa alarm satiri. pfSense syslog'u 480 byte'ta
# kestigi icin uzun EVE JSON bozuluyor; bu satir ise her zaman sigiyor.
FAST_RE = re.compile(
    r"\[(?P<gid>\d+):(?P<sid>\d+):(?P<rev>\d+)\]\s+(?P<msg>.*?)\s+"
    r"\[Classification:\s*(?P<cls>[^\]]*)\]\s+\[Priority:\s*(?P<prio>\d+)\]\s+"
    r"\{(?P<proto>[A-Za-z0-9\-]+)\}\s+(?P<src>[0-9a-fA-F\.:]+?)(?::(?P<sport>\d+))?\s+->\s+"
    r"(?P<dst>[0-9a-fA-F\.:]+?)(?::(?P<dport>\d+))?\s*$")

def parse_fast(msg):
    m = FAST_RE.search(msg.strip())
    if not m:
        return None
    g = m.groupdict()
    return {"event_type": "alert", "timestamp": None,
            "src_ip": g["src"], "src_port": int(g["sport"]) if g["sport"] else None,
            "dest_ip": g["dst"], "dest_port": int(g["dport"]) if g["dport"] else None,
            "proto": g["proto"], "in_iface": None,
            "alert": {"signature": g["msg"], "signature_id": int(g["sid"]),
                      "category": g["cls"], "severity": int(g["prio"]), "action": "allowed"}}

def korunan(ip):
    try:
        return any(ipaddress.ip_address(ip) in n for n in PROTECTED)
    except (ValueError, TypeError):
        return False

def to_alert(eve):
    if eve.get("event_type") != "alert":
        return None
    a = eve.get("alert", {})
    # pfSense / SOC gibi kendi altyapimizin urettigi trafik: hic degerlendirme
    if eve.get("src_ip") in IGNORE_IPS:
        return None
    # Cevap yonundeki alarmlar (uid=0 ciktisi, sizan dosya, disari baglanti):
    # kaynak bizim sunucumuz -> saldirgan karsi taraftir, yonleri cevir
    yon = "gelen"
    if korunan(eve.get("src_ip")) and not korunan(eve.get("dest_ip")):
        eve["src_ip"], eve["dest_ip"] = eve.get("dest_ip"), eve.get("src_ip")
        eve["src_port"], eve["dest_port"] = eve.get("dest_port"), eve.get("src_port")
        yon = "giden"
    return {"yon": yon, "hedef": hedef_bul(eve.get("dest_ip"), eve.get("dest_port")),
            "timestamp": eve.get("timestamp"), "src_ip": eve.get("src_ip"),
            "src_port": eve.get("src_port"), "dest_ip": eve.get("dest_ip"),
            "dest_port": eve.get("dest_port"), "proto": eve.get("proto"),
            "interface": eve.get("in_iface"), "signature": a.get("signature"),
            "signature_id": a.get("signature_id"), "category": a.get("category"),
            "severity": a.get("severity"), "action": a.get("action")}

def should_send(alert, now):
    ip = alert.get("src_ip")
    sid = alert.get("signature_id")
    sev = alert.get("severity")
    if not ip or ip in IGNORE_IPS or sid in IGNORE_SIDS:
        return False
    if isinstance(sev, int) and sev > MAX_SEVERITY:
        return False
    # Ayni IP + ayni kural 5 dk icinde tekrar gonderilmez
    if now - last_sent.get((ip, sid), 0) < DEDUP_SECONDS:
        return False
    return True

def to_wazuh(alert):
    """Normalize alarmi Wazuh'a syslog satiri olarak gonder (srcip/dstip Wazuh'un standart alanlari)."""
    if not WAZUH:
        return
    # pfSense her alarmi iki bicimde (EVE JSON + kisa satir) gonderebiliyor: 3 sn icindeki ikizi at
    anahtar = (alert["src_ip"], alert["dest_ip"], alert["dest_port"], alert["signature_id"])
    simdi = time.time()
    if simdi - son_wazuh.get(anahtar, 0) < 3:
        return
    son_wazuh[anahtar] = simdi
    if len(son_wazuh) > 5000:
        son_wazuh.clear()
    host, _, port = WAZUH.partition(":")
    kayit = {"kaynak": "suricata", "yon": alert["yon"], "hedef": alert["hedef"],
             "srcip": alert["src_ip"], "srcport": alert["src_port"],
             "dstip": alert["dest_ip"], "dstport": alert["dest_port"],
             "proto": alert["proto"], "signature_id": alert["signature_id"],
             "signature": alert["signature"], "category": alert["category"],
             "severity": alert["severity"]}
    # hostname alanina hedef makinenin adini yaziyoruz: Wazuh'ta "hangi sunucu" hemen gorunsun
    satir = "<133>%s %s soar-bridge: %s" % (time.strftime("%b %d %H:%M:%S"), alert["hedef"], json.dumps(kayit))
    try:
        _wz_sock.sendto(satir.encode(), (host, int(port or 514)))
    except OSError as e:
        log.error("Wazuh'a gonderilemedi: %s", e)

def post(alert):
    req = urllib.request.Request(WEBHOOK, data=json.dumps(alert).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.status

def main():
    if not WEBHOOK:
        raise SystemExit("SHUFFLE_WEBHOOK_URL ayarlanmamis")
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((HOST, PORT))
    log.info("Dinleniyor: udp/%s:%s -> %s | Wazuh: %s | yoksayilan SID: %s",
             HOST, PORT, WEBHOOK, WAZUH or "kapali", sorted(IGNORE_SIDS))
    while True:
        raw, _ = sock.recvfrom(65535)
        satir = raw.decode("utf-8", errors="replace")
        eve = extract_eve(satir) or parse_fast(satir)
        if eve is None and '"event_type":"alert"' in satir:
            log.warning("Okunamayan (kesik?) alarm, %d byte: %s...", len(raw), satir[:120])
        alert = to_alert(eve) if eve else None
        if not alert:
            continue
        if alert["signature_id"] not in IGNORE_SIDS and alert["src_ip"] not in IGNORE_IPS:
            to_wazuh(alert)
        now = time.time()
        if not should_send(alert, now):
            continue
        try:
            st = post(alert)
            last_sent[(alert["src_ip"], alert["signature_id"])] = now
            log.info("Gonderildi (%s): %s -> [%s] %s (sev %s)", st, alert["src_ip"],
                     alert["signature_id"], alert["signature"], alert["severity"])
        except (urllib.error.URLError, OSError) as e:
            log.error("Shuffle'a gonderilemedi: %s", e)

if __name__ == "__main__":
    main()

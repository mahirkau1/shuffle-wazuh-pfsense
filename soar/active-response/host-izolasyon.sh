#!/bin/bash
# =====================================================================
#  Mahir Mini-SOC - Wazuh Active Response: Host Izolasyonu
#  Ele gecirilen makineyi kendi iptables'inda agdan koparir.
#  Sadece Wazuh manager ile konusabilir (rapor + geri alma icin).
#  Wazuh 4.x JSON stdin protokolu: {"command":"add"/"delete",...}
#  v2: wazuha_bildir eklendi -> host-izole aksiyonu panele dusuyor.
# =====================================================================
LOG=/var/ossec/logs/active-responses.log
WAZUH_MGR="192.168.1.119"
YEDEK=/var/ossec/active-response/iptables-oncesi.bak
MARK=/var/ossec/active-response/izole.aktif
MAKINE=$(hostname)
IP=$(hostname -I 2>/dev/null | awk '{print $1}')

read -r INPUT
COMMAND=$(echo "$INPUT" | grep -oE '"command"[ ]*:[ ]*"[a-z]+"' | grep -oE '(add|delete)')
ZAMAN=$(date '+%Y-%m-%d %H:%M:%S')

# Wazuh'a soar-aksiyon syslog'u gonderir (decoder: soar-aksiyon, rule 100400)
# wazuh_kayit.py ile BIREBIR ayni format: <133>TARIH host soar-aksiyon: {json}
wazuha_bildir(){
    # $1 = aksiyon (host-izole / host-izole-kalkti), $2 = neden
    local kayit="{\"kaynak\": \"soar\", \"aksiyon\": \"$1\", \"ip\": \"$IP\", \"makine\": \"$MAKINE\", \"kural\": \"host-izolasyon\", \"neden\": \"$2\"}"
    local satir="<133>$(date '+%b %d %H:%M:%S') $MAKINE soar-aksiyon: $kayit"
    echo "$satir" > /dev/udp/$WAZUH_MGR/514 2>/dev/null
}

izole_et(){
    [ -f "$MARK" ] && { echo "$ZAMAN host-izolasyon: zaten izole" >> $LOG; exit 0; }
    iptables-save > "$YEDEK" 2>/dev/null
    # Once manager ve loopback'e izin, sonra her seyi dusur
    iptables -I INPUT  -s "$WAZUH_MGR" -j ACCEPT
    iptables -I OUTPUT -d "$WAZUH_MGR" -j ACCEPT
    iptables -I INPUT  -i lo -j ACCEPT
    iptables -I OUTPUT -o lo -j ACCEPT
    iptables -I INPUT  -m state --state ESTABLISHED,RELATED -j ACCEPT
    iptables -A INPUT  -j DROP
    iptables -A OUTPUT -j DROP
    touch "$MARK"
    wazuha_bildir "host-izole" "ele gecirildi - host agdan koparildi"
    echo "$ZAMAN host-izolasyon: IZOLE EDILDI (sadece $WAZUH_MGR acik)" >> $LOG
}

geri_al(){
    [ -f "$YEDEK" ] && iptables-restore < "$YEDEK" 2>/dev/null
    rm -f "$MARK"
    wazuha_bildir "host-izole-kalkti" "izolasyon kaldirildi"
    echo "$ZAMAN host-izolasyon: GERI ALINDI (izolasyon kaldirildi)" >> $LOG
}

case "$COMMAND" in
    add)    izole_et ;;
    delete) geri_al ;;
    *)      echo "$ZAMAN host-izolasyon: bilinmeyen komut [$COMMAND]" >> $LOG ;;
esac
exit 0

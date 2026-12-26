# Nedap PowerRouter – Home Assistant Integration

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![HA Version](https://img.shields.io/badge/Home%20Assistant-2024.12%2B-blue.svg)](https://www.home-assistant.io/)

<p align="center">
  <img src="images/powerrouter.png" alt="Nedap PowerRouter" width="400">
</p>

**[Deutsch](#deutsch)** | **[English](#english)**

---

> **Hintergrund / Background:** Nedap stellt die Cloud-Plattform mypowerrouter.com zum 31.12.2026 ein ([Ankündigung / Announcement](https://www.powerrouter.com/de/einstellung-mypowerrouter-com/)). Diese Integration ermöglicht es, die Daten des PowerRouters lokal in Home Assistant zu empfangen – unabhängig von der Cloud. / Nedap discontinues the cloud platform mypowerrouter.com as of December 31, 2026. This integration allows you to receive PowerRouter data locally in Home Assistant – independent of the cloud.

---

# Deutsch

Custom Integration für Home Assistant, die die HTTP-POST-Daten eines oder mehrerer Nedap PowerRouter lokal abfängt und als Sensoren bereitstellt – inklusive Kompatibilität mit dem HA Energie-Dashboard. Mehrere PowerRouter im selben Netzwerk werden automatisch anhand ihrer Seriennummer erkannt und als separate Geräte angelegt.

<p align="center">
  <img src="images/ha-energy-dashboard.png" alt="Home Assistant Energie-Dashboard mit PowerRouter-Daten" width="800">
  <br><em>Energie-Dashboard mit Stromnutzung, PV-Erzeugung und Energieverteilung</em>
</p>

## Funktionsweise

Der PowerRouter sendet jede Minute einen HTTP-POST an `http://logging1.powerrouter.com/logs.json` (Port 80, unverschlüsselt). Durch eine DNS-Umleitung im lokalen Netzwerk wird dieser Traffic stattdessen an den Host weitergeleitet, auf dem Home Assistant läuft (oder an einen vorgeschalteten Reverse Proxy). Falls mehrere PowerRouter im Netzwerk sind, senden alle an denselben Endpunkt – die Integration erkennt sie automatisch anhand der mitgesendeten Seriennummer (`powerrouter_id`) und erstellt für jeden PowerRouter eigene Sensoren.

```
┌──────────────┐  HTTP POST /logs.json    ┌──────────────────────────────┐
│  PowerRouter │ ──────────────────────→  │  Ziel-Host                   │
│  (z.B.       │  (jede Minute, Port 80)  │  (z.B. 192.168.178.50)       │
│  192.168.    │                          │                              │
│  178.100)    │                          │  ┌────────────────────────┐  │
└──────────────┘                          │  │ Reverse Proxy (opt.)   │  │
       ↑                                  │  │ Port 80 → Port 8099    │  │
       │ DNS: logging1.powerrouter.com    │  └───────────┬────────────┘  │
       │       → 192.168.178.50           │              ↓               │
       │                                  │  ┌────────────────────────┐  │
┌──────────────┐                          │  │ Home Assistant         │  │
│  Router/DNS  │                          │  │ (Port 8099)            │  │
│  (FRITZ!Box, │                          │  │                        │  │
│   UniFi,     │                          │  │ nedap_powerrouter      │  │
│   Pi-hole)   │                          │  │ Integration            │  │
└──────────────┘                          │  │   → Sensoren für       │  │
                                          │  │     Energie-Dashboard  │  │
                                          │  └────────────────────────┘  │
                                          └──────────────────────────────┘
```

### Ablauf

1. Der PowerRouter sendet jede Minute einen HTTP-POST an `http://logging1.powerrouter.com/logs.json` (Port 80, unverschlüsselt).
2. Per **DNS-Override** in deinem Router wird `logging1.powerrouter.com` auf die IP des Ziel-Hosts umgeleitet – das ist die Maschine, die Port 80 entgegennimmt. In vielen Setups (z.B. Synology NAS mit HA in Docker) ist das derselbe Host. Falls HA auf einem separaten Gerät läuft (z.B. Raspberry Pi) und Port 80 dort frei ist, zeigt der DNS direkt auf die HA-IP.
3. Falls Port 80 auf dem Ziel-Host bereits belegt ist (z.B. durch DSM auf einer Synology), nimmt ein **Reverse Proxy** den Request auf Port 80 an und leitet ihn an Home Assistant auf Port 8099 weiter.
4. Die Integration empfängt den POST und stellt die Daten als Sensoren bereit.
5. Die Integration antwortet dem PowerRouter exakt wie der echte Server (HTTP `201` mit `{"next-log-level":2,"status":"ok"}`).
6. **Optional, bis 31.12.2026:** Die Daten werden zusätzlich an den echten Nedap-Server weitergeleitet, damit das Portal bis zu seiner Abschaltung weiter funktioniert.

## Betrieb nach der Abschaltung der Cloud

Die Integration braucht die Cloud nicht. Alles läuft im eigenen Netzwerk, auch nach dem 31.12.2026. Damit das so bleibt:

- **Portal-Daten vorher sichern:** Alte Daten auf mypowerrouter.com lassen sich nach der Abschaltung nicht mehr abrufen. Diese Integration kann sie nicht übernehmen, sie zeichnet ab ihrer Einrichtung auf.
- **DNS-Umleitung dauerhaft behalten:** Ohne sie sucht der PowerRouter den Nedap-Server und Home Assistant bekommt keine Daten. Nach einem Router-Wechsel oder -Update den Eintrag prüfen, und dem Home-Assistant-Host immer dieselbe IP-Adresse geben.
- **Weiterleitung:** Sie endet mit dem 31.12.2026 (UTC) von selbst. Es ist nichts zu tun.
- **Uhr des PowerRouters:** Das getestete Gerät hat seine Uhr nicht nach der Antwort des Servers gestellt. Prüfe sie gelegentlich am Display, besonders wenn du zeitgesteuerte Funktionen nutzt, und stelle sie dort von Hand. Für Home Assistant spielt sie keine Rolle: Es zählt der Zeitpunkt des Empfangs.

## Voraussetzungen

- **Home Assistant** ab Version 2024.12
- **Nedap PowerRouter** mit Netzwerkverbindung (z.B. PR50SBi-BS)
- **DNS-Umleitung** über Router, Pi-hole, AdGuard Home o.ä.
- **Reverse Proxy** (z.B. Synology DSM, nginx, Caddy) – nur nötig, wenn Port 80 auf dem Ziel-Host bereits belegt ist
- **Netzwerk**: PowerRouter muss den Ziel-Host auf Port 80 erreichen können

## Installation

### Methode 1: HACS (empfohlen)

1. Öffne HACS in Home Assistant
2. Klicke auf **"⋮" → Custom repositories**
3. Füge `https://github.com/sebastianeggersberger/ha-nedap-powerrouter` hinzu und wähle Kategorie **Integration**
4. Suche nach "**Nedap PowerRouter**" und installiere
5. Starte Home Assistant neu

### Methode 2: Manuell

Kopiere den Ordner `custom_components/nedap_powerrouter/` in dein Home Assistant Config-Verzeichnis:

```
<config>/
├── configuration.yaml
├── custom_components/
│   └── nedap_powerrouter/
│       ├── __init__.py
│       ├── config_flow.py
│       ├── const.py
│       ├── counter.py
│       ├── manifest.json
│       ├── migration.py
│       ├── sensor.py
│       ├── server.py
│       ├── strings.json
│       └── translations/
│           ├── de.json
│           └── en.json
```

**Home Assistant OS:** Nutze das Samba-Share- oder SSH-Add-on.
**Home Assistant Container (Docker):** Kopiere in dein gemountetes Config-Verzeichnis (z.B. `/volume1/docker/homeassistant/config/`).
**Home Assistant Core:** `cp -r custom_components/nedap_powerrouter/ ~/.homeassistant/custom_components/`

Anschließend Home Assistant neustarten.

## Konfiguration

### Schritt 1: DNS-Umleitung einrichten

Du musst `logging1.powerrouter.com` auf die IP des Ziel-Hosts umleiten – also auf die Maschine, die Port 80 entgegennimmt. In den Beispielen verwenden wir `192.168.178.50`. Ersetze diese IP durch die tatsächliche IP deines Setups.

> **Tipp:** Der Ziel-Host ist in der Regel die Maschine, auf der Home Assistant läuft. Falls HA in Docker auf einem Synology NAS läuft, ist es die NAS-IP. Falls HA auf einem eigenen Raspberry Pi läuft, ist es die Pi-IP.

Wähle die Methode, die zu deinem Setup passt:

#### FRITZ!Box

Die FRITZ!Box hat keine eingebaute DNS-Override-Funktion für einzelne Domains. Es gibt zwei Wege:

**Option A: Lokaler DNS-Server (empfohlen)**

Richte einen lokalen DNS-Server ein (Pi-hole oder AdGuard Home – siehe unten) und trage diesen in der FRITZ!Box als DNS-Server ein:

1. Öffne `http://fritz.box`
2. Gehe zu **Heimnetz → Netzwerk → Netzwerkeinstellungen → IPv4-Adressen**
3. Unter **Lokaler DNS-Server** die IP des Pi-hole/AdGuard eintragen
4. Der PowerRouter muss seine Netzwerkeinstellungen per DHCP beziehen (Standard-Einstellung). Er übernimmt den neuen DNS-Server spätestens nach einem Neustart

**Option B: Upstream-DNS der FRITZ!Box umstellen**

Alternativ kann die FRITZ!Box selbst ihre DNS-Anfragen über den lokalen DNS-Server auflösen (danke an @WhatGravity, Issue #2):

1. Öffne `http://fritz.box`
2. Gehe zu **Internet → Zugangsdaten → DNS-Server**
3. **Bevorzugter DNSv4-Server**: IP des Pi-hole/AdGuard/dnsmasq eintragen

Damit gilt der Override für alle Geräte, die die FRITZ!Box als DNS nutzen – ohne Änderung der DHCP-Einstellungen.

> **Achtung:** Der PowerRouter cached DNS-Einstellungen mitunter. Falls er nach der Umstellung weiter den alten DNS nutzt, hilft ein Neustart des PowerRouters (oder kurz die Netzwerkverbindung trennen).

> **FRITZ!Box und DNS-Rebind-Schutz:** Die FRITZ!Box verwirft DNS-Antworten, die auf eine Adresse im Heimnetz zeigen. Bei Option B (und immer, wenn die FRITZ!Box den lokalen DNS-Server fragt) muss deshalb `logging1.powerrouter.com` unter **Heimnetz → Netzwerk → Netzwerkeinstellungen → DNS-Rebind-Schutz** als Ausnahme eingetragen sein.

**Option C: DNS auf anderem Netzwerkgerät**

Falls du einen eigenen Router/Switch mit DNS-Funktionalität nutzt (z.B. OpenWrt, OPNsense), kannst du den DNS-Eintrag dort setzen.

#### UniFi (UCG, UDM, USG)

1. Öffne den UniFi Network Controller
2. Gehe zu **Settings → Networks** (oder **Settings → DNS**)
3. Unter **Static DNS entries** / **DNS Records**:
   - **Hostname**: `logging1.powerrouter.com`
   - **IP-Adresse**: `192.168.178.50` *(IP deines Ziel-Hosts)*
4. Speichern

Falls kein UI-Eintrag möglich ist, per SSH:
```bash
ssh root@<UniFi-IP>
echo "address=/logging1.powerrouter.com/192.168.178.50" >> /run/dnsmasq.conf.d/custom.conf
killall -HUP dnsmasq
```

> **Hinweis:** CLI-Änderungen können bei Firmware-Updates verloren gehen.

#### Pi-hole

1. Gehe zu **Local DNS → DNS Records**
2. Füge hinzu: `logging1.powerrouter.com` → `192.168.178.50`

#### AdGuard Home

1. Gehe zu **Filter → DNS-Umschreibungen**
2. Füge hinzu: `logging1.powerrouter.com` → `192.168.178.50`

#### Andere Router / dnsmasq

Die meisten Router mit dnsmasq-basiertem DNS unterstützen einen ähnlichen Eintrag:
```
address=/logging1.powerrouter.com/192.168.178.50
```

#### DNS testen

Von einem Gerät im selben Netzwerk wie der PowerRouter:
```bash
nslookup logging1.powerrouter.com
# Erwartete Antwort: 192.168.178.50
```

### Schritt 2: Port 80 → Home Assistant weiterleiten

Der PowerRouter sendet fest an Port 80. Je nach Setup gibt es verschiedene Wege, den Traffic an die Integration (Port 8099) weiterzuleiten.

#### Variante A: HA läuft direkt und Port 80 ist frei (z.B. Raspberry Pi)

Falls Home Assistant auf einem eigenen Gerät läuft und Port 80 nicht belegt ist:

1. DNS direkt auf die HA-IP zeigen lassen
2. In der Integration den Port `80` eintragen. Das ist der einfachste Weg und funktioniert z.B. mit **Home Assistant OS** ohne weitere Software.
3. Alternativ einen Reverse Proxy auf dem HA-Host einrichten (z.B. nginx, Caddy):

```nginx
# nginx-Beispiel auf dem HA-Host
server {
    listen 80;
    server_name logging1.powerrouter.com;
    location / {
        proxy_pass http://127.0.0.1:8099;
    }
}
```

> Der PowerRouter sendet auch an `/events.json`. Der Reverse Proxy sollte deshalb alle Pfade weiterleiten, nicht nur `/logs.json`.

#### Variante B: HA in Docker auf Synology NAS (Port 80 belegt durch DSM)

Da Port 80 auf der DiskStation vom DSM belegt ist, wird der DSM-eigene Reverse Proxy genutzt.

**Docker-Port-Mapping** in `docker-compose.yml` (oder im Container Manager):

```yaml
services:
  homeassistant:
    image: ghcr.io/home-assistant/home-assistant:stable
    ports:
      - "8123:8123"   # HA Web-UI
      - "8099:8099"   # PowerRouter-Daten
    volumes:
      - /volume1/docker/homeassistant/config:/config
    restart: unless-stopped
```

**Reverse Proxy im DSM konfigurieren:**

1. Öffne **DSM → Systemsteuerung → Anmeldeportal → Erweitert → Reverse Proxy**
2. Klicke **Erstellen**:

| Feld | Wert |
|------|------|
| **Beschreibung** | PowerRouter → Home Assistant |
| **Quelle – Protokoll** | HTTP |
| **Quelle – Hostname** | `logging1.powerrouter.com` |
| **Quelle – Port** | `80` |
| **Ziel – Protokoll** | HTTP |
| **Ziel – Hostname** | `localhost` |
| **Ziel – Port** | `8099` |

3. Speichern.

> **Erklärung:** Der DSM-nginx matcht den `Host`-Header `logging1.powerrouter.com` und leitet an `localhost:8099` weiter. Alle anderen Anfragen auf Port 80 gehen weiterhin an die DSM-Oberfläche.

#### Variante C: HA in Docker auf einem anderen Host (Port 80 frei)

Falls Home Assistant in Docker auf einem Linux-Server läuft und Port 80 frei ist, reicht ein zusätzliches Port-Mapping:

```yaml
ports:
  - "8123:8123"   # HA Web-UI
  - "80:8099"     # PowerRouter-Daten direkt auf Port 80
```

In diesem Fall wird kein separater Reverse Proxy benötigt.

#### Variante D: Dedizierter Raspberry Pi mit dnsmasq + iptables (ohne Pi-hole/AdGuard)

Für Setups **ohne** Pi-hole/AdGuard und ohne die Möglichkeit, Port 80 per Reverse Proxy freizumachen (z.B. QNAP NAS), kann ein kleiner Raspberry Pi (ein Pi Zero 2 W reicht) DNS-Override **und** Port-Weiterleitung übernehmen (danke an @Timsche2210, Issue #6).

**1. dnsmasq auf dem Pi installieren und Override setzen:**

```bash
sudo apt install dnsmasq
echo "address=/logging1.powerrouter.com/<PI-IP>" | sudo tee /etc/dnsmasq.d/powerrouter.conf
sudo systemctl restart dnsmasq
```

**2. Port 80 auf dem Pi per iptables an Home Assistant (Port 8099) weiterleiten:**

```bash
# IP-Forwarding dauerhaft aktivieren
echo "net.ipv4.ip_forward=1" | sudo tee /etc/sysctl.d/99-powerrouter.conf
sudo sysctl --system

# Eingehenden Port-80-Traffic an HA:8099 umleiten
sudo iptables -t nat -A PREROUTING -p tcp --dport 80 -j DNAT --to-destination <HA-IP>:8099
sudo iptables -t nat -A POSTROUTING -p tcp -d <HA-IP> --dport 8099 -j MASQUERADE

# Regeln persistent machen
sudo apt install iptables-persistent
sudo netfilter-persistent save
```

**3. Den Pi als DNS-Server für den PowerRouter bekannt machen** – z.B. in der FRITZ!Box als *Lokaler DNS-Server* (Option A) oder als *Upstream-DNS* (Option B) eintragen.

Der PowerRouter löst dann `logging1.powerrouter.com` zur Pi-IP auf, sendet an Port 80 des Pi, und iptables leitet transparent an die Integration weiter.

> Alternativ kann dnsmasq auf dem Pi zusätzlich den DHCP-Server des Netzwerks übernehmen und sich dabei selbst als DNS-Server bekannt machen. Eine Beispielkonfiguration steht in [Issue #6](https://github.com/sebastianeggersberger/ha-nedap-powerrouter/issues/6). Es darf dann kein zweiter DHCP-Server im Netzwerk aktiv sein.

### Schritt 3: Integration hinzufügen

1. Gehe zu **Settings → Devices & Services → + Add Integration**
2. Suche nach "**Nedap PowerRouter**"
3. Konfiguriere:
   - **Port**: `8099` (Standard – muss zum Docker-Mapping bzw. Reverse Proxy passen)
   - **Daten weiterleiten** (nur bis 31.12.2026): Optional – aktivieren, wenn die Daten auch an den echten Nedap-Server gehen sollen
   - **Echte Server-IP** (nur bis 31.12.2026): Die echte IP von `logging1.powerrouter.com` (ermitteln mit `dig @8.8.8.8 logging1.powerrouter.com +short`). Bekannte IPs: `144.2.168.138`, `144.2.168.202`, `144.2.168.10`, `144.2.168.74`
4. Bestätigen

Die Einstellungen lassen sich später über **⋮ → Neu konfigurieren** ändern, ohne die Integration zu löschen.

### Schritt 4: Warten auf Daten

Nach der Konfiguration sendet der PowerRouter innerhalb von ca. 1 Minute seine ersten Daten. Die Sensoren werden dynamisch erstellt, sobald der erste POST eines PowerRouters eintrifft.

### Mehrere PowerRouter

Falls du mehrere PowerRouter im selben Netzwerk betreibst: Es ist keine zusätzliche Konfiguration nötig. Alle PowerRouter senden an denselben DNS-Eintrag und damit an denselben HTTP-Server. Die Integration erkennt jeden PowerRouter automatisch anhand seiner Seriennummer und erstellt separate Geräte und Sensoren in Home Assistant. Im HA-Log erscheint bei Erkennung: `New PowerRouter discovered: <SERIAL> (total: N)`.

## Sensoren

<p align="center">
  <img src="images/ha-solar-entities.png" alt="PowerRouter Solar-Entitäten in Home Assistant" width="500">
  <br><em>Solar-Modul: Alle Sensoren mit Live-Daten</em>
</p>

### Energie-Dashboard

`<serial>` steht für die Seriennummer des PowerRouters in Kleinbuchstaben. Bei älteren Installationen können die Entity IDs abweichen.

| Sensor | Entity ID | Verwendung |
|--------|-----------|------------|
| **Netzbezug** | `sensor.powerrouter_<serial>_netzbezug` | Netzanschluss → Verbrauch |
| **Netzeinspeisung** | `sensor.powerrouter_<serial>_netzeinspeisung` | Netzanschluss → Einspeisung |
| **Solar Energie Gesamt** | `sensor.powerrouter_solar_<serial>_solar_energie_gesamt` | PV-Module |
| **Batterie Geladen** | `sensor.powerrouter_batterie_<serial>_batterie_geladen` | Batterie → Energie, die geladen wird |
| **Batterie Entladen** | `sensor.powerrouter_batterie_<serial>_batterie_entladen` | Batterie → Energie, die entladen wird |

Einrichten unter **Einstellungen → Dashboards → Energie**.

### Alle Module

| Modul | Sensoren |
|-------|----------|
| **Platform (16)** | Frequenz, Netzspannung, Temperatur, Gesamtleistung, Energiezähler |
| **Wechselrichter (9)** | DC-AC Konverter: Frequenz, Spannung, Leistung, Energie, Temperatur |
| **Netz/EM24 (11)** | 3 Phasen (L1/L2/L3): Spannung, Strom, Leistung, Energie |
| **Solar (12)** | 2 Eingänge: Spannung, Strom, Leistung, Energie, Temperatur |
| **Batterie (136)** | Spannung, Strom, Leistung, Ladestand, Energie, Temperatur, Modultemperatur, Lade-/Entladegrenzen |

**Vorzeichen:** Netzleistung positiv = Bezug, negativ = Einspeisung. Batterieleistung positiv = Entladen, negativ = Laden.

**Status:** Jedes Modul hat einen Diagnose-Sensor mit dem unveränderten Statuscode des Geräts (z.B. „Batterie Status"). Nedap hat die Bedeutung nicht veröffentlicht. Beobachtete Codes, für die Batterie teils mit Bedeutung, sammelt [p-rout](https://github.com/trebb/p-rout/blob/master/re/known_statuses).

**Energiezähler:** Der PowerRouter meldet manchmal `0` oder fällt auf einen älteren Zählerstand zurück. Die Integration zählt dann vom letzten gültigen Wert weiter. Die Sensoren können deshalb etwas über dem Zählerstand im Display liegen. Ein Zähler, der noch nie etwas anderes als `0` gemeldet hat, bleibt „Unbekannt".

## Fehlerbehebung

**DNS prüfen:**
```bash
nslookup logging1.powerrouter.com
# Muss auf die IP deines Ziel-Hosts auflösen (z.B. 192.168.178.50)
```

**Reverse Proxy testen:**
```bash
curl -v -H "Host: logging1.powerrouter.com" http://192.168.178.50/logs.json
# Sollte HTTP 201 zurückgeben
```

**Port erreichbar?**
```bash
curl -v http://192.168.178.50:8099/logs.json
# Sollte direkt vom HA-Container antworten
```

**Debug-Logging aktivieren:**
```yaml
# In configuration.yaml:
logger:
  default: warning
  logs:
    custom_components.nedap_powerrouter: debug
```

**Integration startet nicht („Cannot listen on port …"):** Der Port ist durch ein anderes Programm belegt. Home Assistant versucht es von selbst erneut. Beende das andere Programm oder ändere den Port über **⋮ → Neu konfigurieren**.

**Sensoren zeigen „Unbekannt":** Das Modul ist nicht vorhanden (z.B. keine Batterie), oder das Gerät liefert diesen Wert nicht.

**Sensoren sind „Nicht verfügbar":** Der PowerRouter hat seit über 10 Minuten keine Daten geschickt. Energiezähler behalten dabei ihren letzten Wert. Nach einem Neustart von Home Assistant sind alle Sensoren bis zum ersten POST nicht verfügbar.

**Nachts kommen keine Daten:** Manche PowerRouter senden nicht, solange die PV-Anlage keinen Strom liefert. Das liegt am Gerät: Auf dem Testgerät trat es auch bei exakt der Antwort des Nedap-Servers auf. Der Netzbezug während dieser Zeit fehlt nach bisheriger Beobachtung im Sensor „Netzbezug". Die Zähler „Netz Energie L1/L2/L3" kommen aus dem Stromzähler EM24 und zählen weiter. Wer den nächtlichen Bezug genau braucht, sollte ihn direkt am Hausanschlusszähler messen.

## Bekannte Modellunterschiede

Die Parameter-Zuordnung wurde hauptsächlich mit dem **PR50SBi-BS** getestet. Community-Feedback zeigt, dass sich einige Parameter je nach Modell unterscheiden können:

| Parameter | PR50SBi-BS | PR50SB-SU/S240 |
|-----------|-----------|----------------|
| Batterie param_6 | Vermutlich verfügbare Energie (Wh) | Unbekannt / nicht vorhanden |
| Batterie param_8 | Modultemperatur (°C) | Modultemperatur (°C) |

Falls bei dir ein Sensor unplausible Werte anzeigt, aktiviere bitte das Debug-Logging und erstelle ein [Issue auf GitHub](https://github.com/sebastianeggersberger/ha-nedap-powerrouter/issues) mit den Rohdaten.

## Protokoll-Referenz

Der PowerRouter sendet jede Minute einen HTTP-POST mit folgendem JSON-Format:

```json
{
  "header": {
    "powerrouter_id": "SERIAL_NUMBER",
    "time_send": "2024-01-01T12:00:00+00:00",
    "version": 3,
    "period": 60
  },
  "module_statuses": [
    {
      "module_id": 16,
      "status": 18707,
      "param_0": 5002
    }
  ]
}
```

---

# English

Custom integration for Home Assistant that locally intercepts HTTP POST data from one or more Nedap PowerRouters and provides it as sensors – including compatibility with the HA Energy Dashboard. **Multiple PowerRouters on the same network are automatically discovered by their serial number and created as separate devices.**

<p align="center">
  <img src="images/ha-energy-dashboard.png" alt="Home Assistant Energy Dashboard with PowerRouter data" width="800">
  <br><em>Energy Dashboard with power usage, solar production and energy distribution</em>
</p>

## How it works

The PowerRouter sends an HTTP POST every minute to `http://logging1.powerrouter.com/logs.json` (port 80, unencrypted). By overriding DNS in your local network, this traffic is redirected to the host where Home Assistant runs (or to an upstream reverse proxy). If multiple PowerRouters are on the network, they all send to the same endpoint – the integration automatically identifies each one by its serial number (`powerrouter_id`) and creates separate sensors for each device.

```
┌──────────────┐  HTTP POST /logs.json    ┌──────────────────────────────┐
│  PowerRouter │ ──────────────────────→  │  Target Host                 │
│  (e.g.       │  (every minute, port 80) │  (e.g. 192.168.178.50)       │
│  192.168.    │                          │                              │
│  178.100)    │                          │  ┌────────────────────────┐  │
└──────────────┘                          │  │ Reverse Proxy (opt.)   │  │
       ↑                                  │  │ Port 80 → Port 8099    │  │
       │ DNS: logging1.powerrouter.com    │  └───────────┬────────────┘  │
       │       → 192.168.178.50           │              ↓               │
       │                                  │  ┌────────────────────────┐  │
┌──────────────┐                          │  │ Home Assistant         │  │
│  Router/DNS  │                          │  │ (Port 8099)            │  │
│  (FRITZ!Box, │                          │  │                        │  │
│   UniFi,     │                          │  │ nedap_powerrouter      │  │
│   Pi-hole)   │                          │  │ Integration            │  │
└──────────────┘                          │  │   → Sensors for        │  │
                                          │  │     Energy Dashboard   │  │
                                          │  └────────────────────────┘  │
                                          └──────────────────────────────┘
```

### Flow

1. The PowerRouter sends an HTTP POST every minute to `http://logging1.powerrouter.com/logs.json` (port 80, unencrypted).
2. A **DNS override** in your router redirects `logging1.powerrouter.com` to the IP of the target host – the machine that accepts traffic on port 80. In many setups (e.g. Synology NAS with HA in Docker), this is the same host. If HA runs on a separate device (e.g. Raspberry Pi) with port 80 free, DNS points directly to the HA IP.
3. If port 80 on the target host is already in use (e.g. by DSM on a Synology), a **reverse proxy** receives the request on port 80 and forwards it to Home Assistant on port 8099.
4. The integration receives the POST and provides the data as sensors.
5. The integration replies to the PowerRouter exactly like the real server (HTTP `201` with `{"next-log-level":2,"status":"ok"}`).
6. **Optional, until December 31, 2026:** Data is additionally forwarded to the real Nedap server so the portal continues to work until it is shut down.

## Operation after the cloud shutdown

The integration does not need the cloud. Everything happens in your own network, also after December 31, 2026. To keep it that way:

- **Back up your portal data before:** Old data on mypowerrouter.com cannot be retrieved after the shutdown. This integration cannot import it, it records from the day it is set up.
- **Keep the DNS redirection permanently:** Without it, the PowerRouter looks for the Nedap server and Home Assistant receives no data. Check the entry after replacing or updating your router, and always give the Home Assistant host the same IP address.
- **Forwarding:** It stops by itself at the end of December 31, 2026 (UTC). There is nothing to do.
- **Clock of the PowerRouter:** The tested device did not set its clock from the server's response. Check it on the display from time to time, especially if you use time-controlled functions, and set it there manually. It does not matter for Home Assistant, which uses the time of reception.

## Requirements

- **Home Assistant** version 2024.12 or later
- **Nedap PowerRouter** with network connectivity (e.g. PR50SBi-BS)
- **DNS redirection** via router, Pi-hole, AdGuard Home, etc.
- **Reverse proxy** (e.g. Synology DSM, nginx, Caddy) – only needed if port 80 is already in use on the target host
- **Network**: The PowerRouter must be able to reach the target host on port 80

## Installation

### Method 1: HACS (recommended)

1. Open HACS in Home Assistant
2. Click **"⋮" → Custom repositories**
3. Add `https://github.com/sebastianeggersberger/ha-nedap-powerrouter` and select category **Integration**
4. Search for "**Nedap PowerRouter**" and install
5. Restart Home Assistant

### Method 2: Manual

Copy the folder `custom_components/nedap_powerrouter/` into your Home Assistant config directory:

```
<config>/
├── configuration.yaml
├── custom_components/
│   └── nedap_powerrouter/
│       ├── __init__.py
│       ├── config_flow.py
│       ├── const.py
│       ├── counter.py
│       ├── manifest.json
│       ├── migration.py
│       ├── sensor.py
│       ├── server.py
│       ├── strings.json
│       └── translations/
│           ├── de.json
│           └── en.json
```

Then restart Home Assistant.

## Configuration

### Step 1: Set up DNS redirection

You need to redirect `logging1.powerrouter.com` to the IP of the target host – the machine that accepts traffic on port 80. In the examples we use `192.168.178.50`. Replace this IP with your actual setup IP.

> **Tip:** The target host is typically the machine running Home Assistant. If HA runs in Docker on a Synology NAS, it's the NAS IP. If HA runs on a dedicated Raspberry Pi, it's the Pi's IP.

Choose the method that fits your setup:

#### FRITZ!Box

The FRITZ!Box does not have a built-in DNS override feature for individual domains. There are two approaches:

**Option A: Local DNS server (recommended)**

Set up a local DNS server (Pi-hole or AdGuard Home – see below) and configure it in the FRITZ!Box:

1. Open `http://fritz.box`
2. Go to **Home Network → Network → Network Settings → IPv4 Addresses**
3. Set the **Local DNS server** to the IP of your Pi-hole/AdGuard
4. The PowerRouter must get its network settings via DHCP (default setting). It uses the new DNS server after a restart at the latest

**Option B: Change the upstream DNS of the FRITZ!Box**

Alternatively, the FRITZ!Box itself can resolve its DNS queries via the local DNS server (thanks to @WhatGravity, issue #2):

1. Open `http://fritz.box`
2. Go to **Internet → Account Information → DNS Server**
3. **Preferred DNSv4 server**: IP of your Pi-hole/AdGuard/dnsmasq

The override then applies to all devices that use the FRITZ!Box for DNS, without changing the DHCP settings.

> **Note:** The PowerRouter sometimes caches DNS settings. If it keeps using the old DNS server, restart the PowerRouter (or briefly disconnect it from the network).

> **FRITZ!Box and DNS rebind protection:** The FRITZ!Box discards DNS responses that point to an address in the home network. With option B (and whenever the FRITZ!Box asks the local DNS server), `logging1.powerrouter.com` must therefore be entered as an exception under **Home Network → Network → Network Settings → DNS Rebind Protection**.

**Option C: DNS on another network device**

If you have a separate router/switch with DNS capabilities (e.g. OpenWrt, OPNsense), you can set the DNS entry there.

#### UniFi (UCG, UDM, USG)

1. Open the UniFi Network Controller
2. Go to **Settings → Networks** (or **Settings → DNS**)
3. Under **Static DNS entries** / **DNS Records**:
   - **Hostname**: `logging1.powerrouter.com`
   - **IP address**: `192.168.178.50` *(your target host IP)*
4. Save

Via SSH (if no UI option):
```bash
ssh root@<UniFi-IP>
echo "address=/logging1.powerrouter.com/192.168.178.50" >> /run/dnsmasq.conf.d/custom.conf
killall -HUP dnsmasq
```

> **Note:** CLI changes may be lost after firmware updates.

#### Pi-hole

Go to **Local DNS → DNS Records** and add: `logging1.powerrouter.com` → `192.168.178.50`

#### AdGuard Home

Go to **Filters → DNS rewrites** and add: `logging1.powerrouter.com` → `192.168.178.50`

#### Other routers / dnsmasq

Most routers with dnsmasq support:
```
address=/logging1.powerrouter.com/192.168.178.50
```

#### Test DNS

```bash
nslookup logging1.powerrouter.com
# Expected: 192.168.178.50
```

### Step 2: Route port 80 to Home Assistant

The PowerRouter always sends to port 80. Depending on your setup, there are different ways to forward traffic to the integration (port 8099).

#### Option A: HA runs directly with port 80 free (e.g. Raspberry Pi)

If Home Assistant runs on a dedicated device and port 80 is not in use:

1. Point DNS directly to the HA IP
2. Set the port of the integration to `80`. This is the easiest way and works e.g. with **Home Assistant OS** without any further software.
3. Alternatively, set up a reverse proxy on the HA host (e.g. nginx, Caddy):

```nginx
# nginx example on the HA host
server {
    listen 80;
    server_name logging1.powerrouter.com;
    location / {
        proxy_pass http://127.0.0.1:8099;
    }
}
```

> The PowerRouter also sends to `/events.json`. The reverse proxy should therefore forward all paths, not only `/logs.json`.

#### Option B: HA in Docker on Synology NAS (port 80 used by DSM)

Since port 80 is used by DSM, the built-in DSM reverse proxy is used.

**Docker port mapping** in `docker-compose.yml` (or Container Manager):

```yaml
services:
  homeassistant:
    image: ghcr.io/home-assistant/home-assistant:stable
    ports:
      - "8123:8123"   # HA Web UI
      - "8099:8099"   # PowerRouter data
    volumes:
      - /volume1/docker/homeassistant/config:/config
    restart: unless-stopped
```

**DSM Reverse Proxy:**

1. Open **DSM → Control Panel → Login Portal → Advanced → Reverse Proxy**
2. Click **Create**:

| Field | Value |
|-------|-------|
| **Description** | PowerRouter → Home Assistant |
| **Source – Protocol** | HTTP |
| **Source – Hostname** | `logging1.powerrouter.com` |
| **Source – Port** | `80` |
| **Destination – Protocol** | HTTP |
| **Destination – Hostname** | `localhost` |
| **Destination – Port** | `8099` |

3. Save.

> **How it works:** The DSM nginx matches the `Host` header `logging1.powerrouter.com` and forwards to `localhost:8099`. All other requests on port 80 continue to serve the DSM web interface.

#### Option C: HA in Docker on another host (port 80 free)

If Home Assistant runs in Docker on a Linux server and port 80 is free, a simple port mapping suffices:

```yaml
ports:
  - "8123:8123"   # HA Web UI
  - "80:8099"     # PowerRouter data directly on port 80
```

No separate reverse proxy needed in this case.

#### Option D: Dedicated Raspberry Pi with dnsmasq + iptables (without Pi-hole/AdGuard)

For setups **without** Pi-hole/AdGuard where port 80 cannot be used (e.g. QNAP NAS), a small Raspberry Pi (a Pi Zero 2 W is enough) can do both the DNS override **and** the port forwarding (thanks to @Timsche2210, issue #6).

**1. Install dnsmasq on the Pi and set the override:**

```bash
sudo apt install dnsmasq
echo "address=/logging1.powerrouter.com/<PI-IP>" | sudo tee /etc/dnsmasq.d/powerrouter.conf
sudo systemctl restart dnsmasq
```

**2. Forward port 80 of the Pi to Home Assistant (port 8099) with iptables:**

```bash
# Enable IP forwarding permanently
echo "net.ipv4.ip_forward=1" | sudo tee /etc/sysctl.d/99-powerrouter.conf
sudo sysctl --system

# Redirect incoming port 80 traffic to HA:8099
sudo iptables -t nat -A PREROUTING -p tcp --dport 80 -j DNAT --to-destination <HA-IP>:8099
sudo iptables -t nat -A POSTROUTING -p tcp -d <HA-IP> --dport 8099 -j MASQUERADE

# Make the rules persistent
sudo apt install iptables-persistent
sudo netfilter-persistent save
```

**3. Make the Pi the DNS server of the PowerRouter**, e.g. in the FRITZ!Box as *Local DNS server* (option A) or as *upstream DNS* (option B).

> Alternatively, dnsmasq on the Pi can also be the DHCP server of the network and announce itself as DNS server. See [issue #6](https://github.com/sebastianeggersberger/ha-nedap-powerrouter/issues/6) for an example configuration. No other DHCP server may be active in the network then.

### Step 3: Add the integration

1. Go to **Settings → Devices & Services → + Add Integration**
2. Search for "**Nedap PowerRouter**"
3. Configure:
   - **Port**: `8099` (default – must match your Docker port mapping or reverse proxy)
   - **Forward data** (only until December 31, 2026): Optional – enable to also send data to the real Nedap server
   - **Real server IP** (only until December 31, 2026): The actual IP of `logging1.powerrouter.com` (find with `dig @8.8.8.8 logging1.powerrouter.com +short`). Known IPs: `144.2.168.138`, `144.2.168.202`, `144.2.168.10`, `144.2.168.74`
4. Confirm

The settings can be changed later via **⋮ → Reconfigure**, without deleting the integration.

### Step 4: Wait for data

After configuration, the PowerRouter will send its first data within approximately 1 minute. Sensors are created dynamically when the first POST from each PowerRouter arrives.

### Multiple PowerRouters

If you have multiple PowerRouters on the same network: no additional configuration is needed. All PowerRouters send to the same DNS entry and thus to the same HTTP server. The integration automatically identifies each PowerRouter by its serial number and creates separate devices and sensors in Home Assistant. The HA log will show: `New PowerRouter discovered: <SERIAL> (total: N)`.

## Sensors

<p align="center">
  <img src="images/ha-solar-entities.png" alt="PowerRouter Solar entities in Home Assistant" width="500">
  <br><em>Solar module: All sensors with live data</em>
</p>

### Energy Dashboard

`<serial>` is the serial number of the PowerRouter in lower case. Entity IDs of older installations may differ.

| Sensor | Entity ID | Usage |
|--------|-----------|-------|
| **Grid Import** | `sensor.powerrouter_<serial>_netzbezug` | Grid → Consumption |
| **Grid Export** | `sensor.powerrouter_<serial>_netzeinspeisung` | Grid → Return to grid |
| **Solar Energy Total** | `sensor.powerrouter_solar_<serial>_solar_energie_gesamt` | Solar panels |
| **Battery Charged** | `sensor.powerrouter_batterie_<serial>_batterie_geladen` | Battery → Energy going in |
| **Battery Discharged** | `sensor.powerrouter_batterie_<serial>_batterie_entladen` | Battery → Energy coming out |

Set it up under **Settings → Dashboards → Energy**.

### All Modules

| Module | Sensors |
|--------|---------|
| **Platform (16)** | Frequency, grid voltage, temperature, total power, energy counters |
| **Inverter (9)** | DC-AC converter: frequency, voltage, power, energy, temperature |
| **Grid/EM24 (11)** | 3 phases (L1/L2/L3): voltage, current, power, energy |
| **Solar (12)** | 2 inputs: voltage, current, power, energy, temperature |
| **Battery (136)** | Voltage, current, power, state of charge, energy, temperature, module temperature, charge/discharge limits |

**Signs:** Grid power is positive for import and negative for export. Battery power is positive for discharging and negative for charging.

**Status:** Each module has a diagnostic sensor with the unchanged status code of the device (e.g. "Batterie Status"). Nedap has not published their meaning. [p-rout](https://github.com/trebb/p-rout/blob/master/re/known_statuses) lists observed codes, some of those of the battery with their meaning.

**Energy counters:** The PowerRouter sometimes reports `0` or goes back to an older reading. The integration then continues from the last valid value. The sensors can therefore be somewhat higher than the reading on the display. A counter that has never reported anything but `0` stays "Unknown".

## Troubleshooting

**Check DNS:**
```bash
nslookup logging1.powerrouter.com
# Must resolve to your target host IP (e.g. 192.168.178.50)
```

**Test reverse proxy:**
```bash
curl -v -H "Host: logging1.powerrouter.com" http://192.168.178.50/logs.json
# Should return HTTP 201
```

**Port reachable?**
```bash
curl -v http://192.168.178.50:8099/logs.json
# Should respond directly from HA
```

**Enable debug logging:**
```yaml
# In configuration.yaml:
logger:
  default: warning
  logs:
    custom_components.nedap_powerrouter: debug
```

**The integration does not start ("Cannot listen on port …"):** The port is used by another program. Home Assistant tries again by itself. Stop the other program or change the port via **⋮ → Reconfigure**.

**Sensors show "Unknown":** The module does not exist (e.g. no battery), or the device does not provide this value.

**Sensors are "Unavailable":** The PowerRouter has not sent any data for more than 10 minutes. Energy counters keep their last value. After a restart of Home Assistant, all sensors are unavailable until the first POST.

**No data at night:** Some PowerRouters do not send while the solar panels produce no power. This is caused by the device: on the test device it also happened with exactly the response of the Nedap server. According to observations so far, energy imported during this time is missing in the sensor "Netzbezug". The counters "Netz Energie L1/L2/L3" come from the EM24 energy meter and go on counting. If you need the exact import at night, measure it directly at your utility meter.

## Known model differences

Parameter mapping has been primarily tested with the **PR50SBi-BS**. Community feedback shows that some parameters may differ between models:

| Parameter | PR50SBi-BS | PR50SB-SU/S240 |
|-----------|-----------|----------------|
| Battery param_6 | Presumably available energy (Wh) | Unknown / not present |
| Battery param_8 | Module temperature (°C) | Module temperature (°C) |

If a sensor shows implausible values, please enable debug logging and open an [issue on GitHub](https://github.com/sebastianeggersberger/ha-nedap-powerrouter/issues) with the raw data.

---

## Disclaimer / Haftungsausschluss

> **DE:** Diese Custom Integration ist ein privates Hobby-Projekt und steht in keiner Verbindung zu Nedap N.V. Die Integration wurde mit Hilfe von [Claude](https://claude.ai) (Anthropic) erstellt und basiert auf den Erkenntnissen der folgenden Open-Source-Projekte und Communities:
>
> - [prpd von BenediktSeidl](https://github.com/BenediktSeidl/prpd) – PowerRouter Protocol Decoder
> - [p-rout von trebb](https://github.com/trebb/p-rout) – Datenlogger, Rohdaten und Portal-Export im Vergleich
> - [powerinterface von ngrie](https://github.com/ngrie/powerinterface) – PowerRouter Web-Interface
> - [Photovoltaikforum Community](https://www.photovoltaikforum.com/thread/151868/) – Reverse-Engineering-Diskussionen
> - [Home Assistant Community](https://community.home-assistant.io/t/nedap-powerrouter-integration/541491) – Integration-Diskussionen
>
> Die Integration wird **ohne Gewährleistung** bereitgestellt. Nutzung auf eigene Gefahr. Frühere Versionen wurden mit dem **Nedap PowerRouter PR50SBi-BS** (Firmware 8.0.10) getestet. Version 1.3.0 wurde mit aufgezeichneten Daten und einem simulierten PowerRouter unter Home Assistant 2024.12, 2026.10 und 2026.12 getestet, nicht an einem Gerät.
>
> **EN:** This custom integration is a private hobby project and is not affiliated with Nedap N.V. It was created with the help of [Claude](https://claude.ai) (Anthropic) and builds on the work of the open-source projects and communities listed above.
>
> The integration is provided **as-is, without warranty**. Use at your own risk. Earlier versions were tested with the **Nedap PowerRouter PR50SBi-BS** (firmware 8.0.10). Version 1.3.0 was tested with recorded data and a simulated PowerRouter on Home Assistant 2024.12, 2026.10 and 2026.12, not with a device.

## Lizenz / License

[MIT License](LICENSE)

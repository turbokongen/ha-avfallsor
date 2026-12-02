# Avfall Sør for Home Assistant

![Avfall Sør](./custom_components/avfallsor/brand/icon.png)

En uoffisiell Home Assistant-integrasjon som viser kommende tømmedager for adresser i Avfall Sørs renovasjonsområde. Integrasjonen henter data direkte fra Avfall Sørs JSON-API, uten HTML-parsing eller behov for API-nøkkel.

**Versjon: 0.0.18**

## Opprinnelse og kreditering

Dette prosjektet er en videreutvikling av [Hellowlol/sensor.avfallsor](https://github.com/Hellowlol/sensor.avfallsor). Takk til Hellowlol og øvrige bidragsytere for den opprinnelige integrasjonen.

Videreutviklingen tar utgangspunkt i versjon 0.0.7 av originalkoden og tilpasser integrasjonen til Avfall Sørs nye API og nyere Home Assistant.

## Funksjoner

- Konfigurasjon direkte i Home Assistants brukergrensesnitt.
- Adresseoppslag med gateadresse, adresse-GUID eller Home Assistants geografiske posisjon.
- Én enhet per renovasjonsadresse, med én sensor per valgt avfallsfraksjon.
- Valg av fraksjoner ved installasjon.
- Antall dager til neste tømming og kommende tømmedatoer som attributter.
- Norsk bokmål og engelsk for standardnavn, konfigurasjon og måleenheter.
- Lokal Avfall Sør-logo på Home Assistant-versjoner som støtter lokale integrasjonsikoner.
- Automatisk innhenting av kalenderdata med seks timers intervall ved normal drift.
- Migrering av eldre sensorregistreringer, inkludert `mixed` til `residual` og `glass` til `metal`, der dette er mulig.

## Installasjon

### Home Assistant Marketplace (anbefalt)

For Home Assistant 2026.11 eller nyere:

[![Åpne Avfall Sør i Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=turbokongen&repository=ha-avfallsor&category=integration)

Alternativt kan du legge til repositoryet manuelt:

1. Gå til **Innstillinger → Marketplace**.
2. Velg **Legg til fra lenke** (Add from link).
3. Oppgi `https://github.com/turbokongen/ha-avfallsor`.
4. Koble til GitHub-kontoen din dersom du blir bedt om det.
5. Velg **Legg til**, og velg typen **Integrasjon** dersom nødvendig.
6. Åpne **Avfall Sør** i Marketplace og installer integrasjonen.
7. Følg eventuelle instruksjoner om omstart, og gå til **Innstillinger → Enheter og tjenester → Legg til integrasjon** dersom oppsettet ikke åpnes automatisk.
8. Søk etter **Avfall Sør** og fullfør konfigurasjonen.

Se [offisiell Marketplace-dokumentasjon](https://www.home-assistant.io/integrations/marketplace/).

### HACS (Home Assistant før 2026.11)

Åpne HACS, velg menyen med tre prikker og legg til samme GitHub-adresse under **Custom repositories**, med kategorien **Integration**. Last ned integrasjonen, restart Home Assistant og legg til **Avfall Sør** under Enheter og tjenester.


### Manuell installasjon

1. Last ned integrasjonen fra dette prosjektet.
2. Åpne Home Assistants konfigurasjonsmappe (der `configuration.yaml` ligger).
3. Kopier hele mappen `custom_components/avfallsor` til konfigurasjonsmappen, inkludert `translations` og `brand`.
4. Kontroller at filen `manifest.json` ligger i `/config/custom_components/avfallsor/`.
5. Restart Home Assistant.
6. Gå til **Innstillinger → Enheter og tjenester → Legg til integrasjon**.
7. Søk etter **Avfall Sør**.

Installasjon via Marketplace og HACS er ennå ikke praktisk verifisert for denne videreutviklingen.

### Oppgradering fra tidligere versjoner

Ta sikkerhetskopi av eksisterende komponent og overskriv komponentfilene med den nye versjonen. Restart Home Assistant. Du trenger normalt ikke fjerne integrasjonen først. Migreringskoden forsøker å bevare entitets-ID-er, historikk og egendefinerte sensornavn. Eldre, tomme enhetsregistreringer kan bli liggende.

## Konfigurasjon

Oppgi gateadresse eller GUID, eller la begge feltene stå tomme for automatisk adresseoppslag. Velg deretter fraksjonene du ønsker å følge.

| Felt | Beskrivelse |
| --- | --- |
| Gateadresse og kommune | Eksempel: `Kongeveien 1, Kristiansand`. Valgfritt. |
| GUID (`street_id`) | Adresseidentifikator fra Avfall Sørs nettside. Valgfritt. |
| Fraksjoner | Alle fem er valgt som standard. |

Adresseoppslag prioriteres slik:

1. GUID, dersom angitt.
2. Gateadresse, dersom GUID ikke er angitt.
3. Home Assistants konfigurerte bredde- og lengdegrad dersom begge feltene står tomme. Geonorges adresse-API brukes til å finne en adresse innenfor en søkeradius på 20 meter.

Ved automatisk oppslag sendes Home Assistants konfigurerte koordinater til Geonorge. Adresseoppslag og kalenderhenting krever internettilgang.

### Finne GUID manuelt

Gå til [Finn dine hentedager](https://avfallsor.no/hjemme-hos-deg/finn-hentedag/), søk etter adressen og velg riktig treff. Kopier GUID-en på slutten av adressen i nettleseren.

### YAML (alternativ til brukergrensesnittet)

Den eksisterende sensorplattformen støtter fortsatt YAML. Brukergrensesnittet anbefales, og YAML-oppsett er ikke funksjonstestet i denne utgaven.

```yaml
sensor:
  - platform: avfallsor
    address: "Kongeveien 1, Kristiansand"
    garbage_types:
      - paper
      - bio
      - residual
      - metal
      - plastic
```

`street_id` kan angis i stedet for `address`. Unngå å konfigurere samme adresse både i YAML og brukergrensesnittet.

## Eksempel på dashboard

![Eksempel på visning av tømmedager i Home Assistant](lovelace_example/avfallsor.PNG)

Bildet er et dashboardeksempel fra originalprosjektet. Entitetsnavn og utforming kan avvike i den nye versjonen.

## Sensorer

| Fraksjon | Intern identifikator |
| --- | --- |
| Papp og papir | `paper` |
| Matavfall | `bio` |
| Restavfall | `residual` |
| Glass- og metallemballasje | `metal` |
| Plastemballasje | `plastic` |

Sensorverdien er et heltall som angir antall dager til neste planlagte tømming. `0` betyr tømming i dag. Dersom API-et fungerer, men ikke inneholder en kommende dato for fraksjonen, vises `unknown` (Ukjent). Hentinger som kun skjer på bestilling (`onRequest`) utelates.

| Attributt | Beskrivelse |
| --- | --- |
| `next garbage pickup` | Neste planlagte tømming. |
| `upcoming_dates` | Kommende datoer i formatet `YYYY-MM-DD`. |
| `garbage_type` | Intern fraksjonsidentifikator. |
| `last update` | Tidspunkt for siste vellykkede kalenderoppdatering. |
| `attribution` | Datakilde. |

Faktiske entitets-ID-er avhenger av adresse, tidligere registreringer og eventuelle brukerdefinerte navn. Finn dem under integrasjonen i Home Assistant.

### Eksempel på varsling

Følgende automasjon sender et varsel kl. 18 dagen før tømming av restavfall. Bytt sensor-ID og varslingstjeneste med dine egne.

```yaml
alias: "Avfall Sør – varsel om restavfall"
triggers:
  - trigger: time
    at: "18:00:00"
conditions:
  - condition: template
    value_template: "{{ states('sensor.avfallsor_restavfall') | int(-1) == 1 }}"
actions:
  - action: notify.mobile_app_din_telefon
    data:
      title: "Avfall Sør"
      message: "Restavfall tømmes i morgen."
mode: single
```

## Datakilder og årsskifte

Integrasjonen bruker disse offentlige endepunktene:

- Adresseoppslag: `https://avfallsor.no/wp-json/addresses/v1/address`
- Tømmekalender: `https://avfallsor.no/wp-json/pickup-calendar/v1/collections/property-id/{property_id}`
- Geografisk adresseoppslag: `https://ws.geonorge.no/adresser/v1/punktsok`

Tømmekalenderen bruker fullstendige datoer med årstall fra API-et. Avfall Sørs egen nettside bruker det samme kalenderendepunktet uten årsparameter. Integrasjonen beregner ikke egne tømmedatoer, og forventes å motta neste års datoer automatisk når de publiseres. Overgangen fra 2026 til 2027 er ennå ikke verifisert i praksis.

## Feilsøking

Kontroller at adressen har en gyldig tømmekalender på Avfall Sørs nettside. Ved behov kan detaljert logging aktiveres i **Utviklerverktøy → Handlinger**:

```yaml
action: logger.set_level
data:
  custom_components.avfallsor: debug
```

På Home Assistant OS med terminaltilgang og tilgang til Docker kan relevante logger hentes med:

```bash
docker logs homeassistant --since 10m 2>&1 | grep -i avfallsor
```

Ved feilrapportering, oppgi integrasjonsversjon, Home Assistant-versjon og relevante loggmeldinger. Fjern personopplysninger før deling. Meld feil i videreutviklingen til prosjektet du lastet den ned fra, ikke automatisk til originalprosjektet.

## Teststatus

Versjon 0.0.18 er testet i Home Assistant med adresseoppslag, førstegangsinstallasjon, sensorverdier, navnekorrigering, norsk språkvisning og lokal logo. Årsskifte, engelsk språkvisning og bred kompatibilitet med eldre HA-versjoner er ikke praktisk verifisert.

## Lisens

Koden er distribuert under [MIT-lisensen](LICENSE), med opprinnelig copyright © 2019 Hellowlol beholdt. Avfall Sørs navn og logo tilhører deres respektive rettighetshaver og omfattes ikke automatisk av programvarens MIT-lisens. Dette er et uoffisielt prosjekt uten tilknytning til Avfall Sør.

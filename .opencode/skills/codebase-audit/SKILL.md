---
name: codebase-audit
description: >-
  Use when the user asks for audit/code review, security analysis, database review,
  query profiling & optimization, audit testů/testování (Backend & E2E), performance,
  code quality/refactoring, UX/UI, WCAG/a11y, DevOps/CI/CD, compliance/privacy, documentation,
  “vizuální audit webu”, “vizuální kontrola všech stránek”,
  a visual website/full-site browser audit, or approved remediation from a prior visual-audit report.
---

# Codebase Audit Framework

**Framework revision: 2.0.0**

Auditní skill pro doménově přizpůsobenou read-only analýzu projektu, doložené nálezy a prioritizovaný plán náprav. Původních 11 oblastí zůstává zachováno; specializované reference se používají jen při relevantním Windows/native nebo vizuálním browser workloadu.

## Závazný režim auditu

1. **READ-ONLY:** během auditu neměň auditovaný projekt, konfiguraci, databázi ani externí služby. Bez samostatného schválení nespouštěj migrace, seed, čištění, mutující benchmark ani příkaz s vedlejšími efekty.
2. **Nejdříve kontext, ne nástroj:** zjisti technologii, entry pointy, scénář uživatele a aplikovatelnost oblastí. Nepoužitelné označ `N/A` s odůvodněním. Procesy spouštěj pouze s oprávněním; read-only review může skončit s `tests/processes not run`.
3. **Report → schválení → oddělená implementace:** report předej uživateli a bez výslovného schválení nedělej opravy. U schválené implementace platí testy dotčeného chování, nikoli plošně frontend i backend u každého úkolu.
4. **Skutečné důkazy:** u existujícího kódu uveď přesný `soubor:řádek` a selhací scénář. U chybějícího artefaktu popiš prohledané entry pointy a očekávané místo. U runtime stavu nebo politiky použij odpovídající measurement/settings evidence; nikdy nevymýšlej neexistující řádek.
5. **Tajemství a PII:** do reportu nedávej hodnoty klíčů, hesel, tokenů ani osobní údaje. Uveď typ a umístění, nutné minimum důkazu a bezpečný další postup.

## Jednotný důkazní model

Každý nález nebo kladný závěr označ podle původu:

- `observed` — přímo zjištěný zdrojový nebo pozorovaný runtime fakt s odkazem;
- `measured` — autorizované měření s fixture, prostředím, metodou, baseline a omezeními;
- `calculated` — výsledek odvozený z naznačených vstupů/vzorce, nikoli měření;
- `inferred` — statický kandidát či hypotéza k ověření, ne prokázaný exploit nebo dopad na uživatele;
- `settings/policy` — externí screenshot/export/audit trail/politický dokument, bez tajemství;
- `NOT VERIFIABLE FROM REPOSITORY` — chybí přístup nebo oprávnění; není to automaticky pass ani fail.

Bez měření použij `not measured`; bez reprezentativních dat nepiš vymyšlené latency, coverage, P95/P99, health score, zrychlení, uživatelskou frustraci nebo kompletní shodu. Odhad času, dopadu i regresního rizika označ za **estimate** a doplň požadovanou verification. Statický skener produkuje kandidáty, nikoli certifikaci.

## Ověřovací vrstvy — Verified Beyond Mocks

Původ důkazu není totéž jako ověřovací vrstva. U každého významného tvrzení o externí závislosti, wrapperu nebo integrační cestě uveď nejvýše skutečně vykonanou vrstvu a její **scope**:

- `source/static only` — zdroj/dokumentace dohledány, živé chování nebylo ověřeno;
- `mock/unit verified` — double prošel svůj model, shoda modelu se skutečnou závislostí není tím doložena;
- `real dependency contract verified` — reálná instalovaná implementace/runtime objekt prošel minimální kontrakt v kontrolovaném rozsahu;
- `integration smoke verified` — prošla skutečná transportní/integrační cesta setup → použití → typická událost → cleanup;
- `live verified` — bezpečná, uživatelem povolená kontrola existující externí služby v přesně uvedeném rozsahu;
- `not verified / not run` — dostupnost či oprávnění chybí; tento stav není pass ani fail.

Více vrstev lze uvést vedle sebe, pokud pokrývají odlišné části tvrzení. Počet zelených testů nikdy nesmí nahradit nezkontrolovanou hranici. Jednotlivé typy i detaily minimálního reálného důkazu, kalibrace doubles, cancellation/close/cleanup a povolení jsou v [03_testovani.md](./references/03_testovani.md). V read-only auditu bez spuštění použij příslušný static stav a `tests/processes not run`, nikoli domnělý real/integration/live stav.

Závěr **ZERO FINDINGS** vždy uveď s rozsahem, například `zero actionable static/mock findings; external live behavior not verified`. U smíšeného výsledku nepřeváděj lokální nebo mock úspěch na globální funkčnost projektu.

## Výběr referencí

| Oblast | Šablona | Použij pro |
| :--- | :--- | :--- |
| 01 Bezpečnost | [01_bezpecnost.md](./references/01_bezpecnost.md) | OWASP, auth, RBAC, injekce, XSS, CSRF, data, supply chain |
| 02 Databáze & Data | [02_databaze.md](./references/02_databaze.md) | Schéma, integrita, transakce, migrace, NoSQL, cache, fronty |
| 03 Testování | [03_testovani.md](./references/03_testovani.md) | Relevantní unit/integrační/component/E2E mezery a hygiena cíle |
| 04 Výkon | [04_vykon.md](./references/04_vykon.md) | Backend, DB, bundle, rendering, data/network, měřené bottlenecky |
| 05 Kvalita kódu | [05_kvalita_kodu.md](./references/05_kvalita_kodu.md) | Architektura, duplikace, chyby, mrtvý kód, typy, tech dluh |
| 06 UX & UI | [06_ux_ui.md](./references/06_ux_ui.md) | Navigace, formuláře, feedback, loading/error/empty stavy |
| 07 Přístupnost | [07_pristupnost.md](./references/07_pristupnost.md) | Vybraná WCAG 2.2 kontrola s manuálním ověřením |
| 08 Dokumentace | [08_dokumentace.md](./references/08_dokumentace.md) | Onboarding, task dokumenty, API/deployment/model podle relevance |
| 09 DevOps & CI/CD | [09_devops_cicd.md](./references/09_devops_cicd.md) | Workflow, kontejnery, supply chain, deployment, externí ochrana |
| 10 Compliance & Soukromí | [10_compliance_privacy.md](./references/10_compliance_privacy.md) | Technický privacy-gap review, PII, logy, retence, consent |
| 11 SQL profilování | [11_profilovani_sql_dotazu.md](./references/11_profilovani_sql_dotazu.md) | Engine-specifické plány, latence, indexy, streaming |
| Volitelná Windows/native optimalizace | [12_nativni_windows_vykon.md](./references/12_nativni_windows_vykon.md) | Specialized cleanup/filesystem profiling, capture vs. fresh bezpečnostní gates |
| Volitelný vizuální audit webu | [13_visualni_audit.md](./references/13_visualni_audit.md) | Vizuální audit webu, visual website/full-site browser review, route × viewport coverage a schválené opravy |

Podpůrné soubory se nenačítají automaticky s hlavním skillem. Načti pouze zvolenou referenci relativně k base directory zjištěnému nativním `codebase-audit` načtením; použij [přehled referencí](./references/README.md) a podrobný mechanismus zvolené oblasti.

## Postup

1. **Scope a aplikovatelnost:** identifikuj projekt, cíl auditovaných rolí, relevantní plochy a nepřístupné zdroje; u full auditu udržuj pořadí podle skutečného rizika, ne automaticky všechny oblasti pro každý projekt. Při explicitním vizuálním/full-site browser auditu načti specializaci 13 spolu s relevantními oblastmi 06 a 03, ne pouze obecnou statickou kontrolu.
2. **Podezření → důkaz:** hledej konkrétní cesty selhání. Ověřuj kontext implementace a rozděl chybu, riziko a návrh experimentu; nevybírej nálezy jen podle keywordů.
3. **Volitelný skener:** až když je spuštění Pythonu autorizováno a klasické hledání nestačí, spusť `scripts/audit_scan.py <project_root>` relativně k této skill základně. `0` = kompletní scan, `2` = incomplete/error. Ani `0 matches` neznamená bezpečný projekt. Reálné `.env` se nečte.
4. **Report:** scope/evidence coverage, sažba závažnosti podle dopadu a ověřitelnosti, matice ID + source/evidence kind + scénář + dopad + návrh + regression risk + verification. Uveď kladné doložené stránky a vše, co nebylo spuštěno.
5. **Čekání na schválení:** prioritizuj P0–P2 dávky, ale neprezentuj návrh již provedenou prací. Implementace, benchmark a externí operace jsou nová explicitní oprávnění.

Pro externí databázi, manuální WCAG stand, uživatelské testování nebo produkční výkon, které nešly bezpečně ověřit, netahej závěry z pouhé existence této reference.

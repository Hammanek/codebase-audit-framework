### ÚLOHA: Kompletní audit a návrh testovací sady (Backend Unit/Integrace + Frontend E2E) pro 100% záchrannou síť (READ-ONLY)

Tvým cílem je zmapovat celou aplikaci (backend i frontend) a navrhnout ucelenou testovací sadu podle testovací pyramidy (Unit → Integrační → End-to-End), která **kompletně eliminuje riziko skrytých regresí a nahradí manuální testování aplikace** před nasazením do produkce.

Stack, stávající testy i moduly aplikace si zjisti sám z repozitáře (README, `package.json` / `requirements.txt` / `go.mod` / `Cargo.toml`, konfigurační soubory test runnerů, složky `tests/`, `__tests__/`, `e2e/`, `playwright.config.*`, `vitest.config.*`, `jest.config.*` apod.).

---

#### ⛔ STRIKTNÍ BEZPEČNOSTNÍ PRAVIDLA:
1. **REŽIM POUZE PRO ČTENÍ (READ-ONLY):** Za žádných okolností nevytvářej, nemaž, needituj ani nespouštěj zápisové operace v repozitáři.
2. **ŽÁDNÝ KÓD BEZ POTVRZENÍ:** Žádný test nesmí být naimplementován bez předchozího předložení tohoto auditu a mého výslovného souhlasu.
3. **DŮKAZY, NE DOMNĚNKY:** Každé tvrzení o pokrytí či mezeře dolož konkrétním testovacím souborem nebo chybějícím testem s odkazem na soubor a řádek zdrojového kódu (`soubor:řádek`).
4. **KONEC ÚLOHY:** Tvůj výstup končí předložením strukturovaného reportu a čekáním na instrukce.

---

#### ROZSAH ANALÝZY A TESTOVACÍ PYRAMIDA:
Projdi kompletně celý kód aplikace (doménovou a byznys logiku backendu, databázové schéma a migrace, API endpointy a middleware, autentizaci/autorizaci, komponenty a klientský stav, formuláře a E2E toky). Hledej mezery ve všech vrstvách testovací pyramidy:

```text
        /\          E2E (Playwright)
       /  \         Kritické uživatelské toky, auth, vizuální a browser chování
      /----\
     /      \       Backend & Frontend Integrační testy
    /--------\      API kontrakty, DB transakce/queries, middleware, komponenty s kontextem
   /          \
  /------------\    Backend Unit testy
                    Čistá byznys logika, validátory, transformace, stavové automaty
```

---

### OBLAST A: Backend – Unit testy (Rychlé, izolované, bez I/O)
1. **Doménová a byznys logika:**
   - Výpočty cen, daní, slev, fakturace, provizí a limitů.
   - Stavové automaty (state machines) a přechody mezi stavy entit (např. Draft → Pending → Approved → Cancelled).
   - Časové závislosti, expirace, práce s časovými zónami a UTC normalizací.
2. **Validace a transformátory:**
   - Vstupní DTO / schémata (Zod, Joi, Pydantic, marshmallow apod.) – mezní hodnoty, nevalidní formáty, trimování, sanitizace.
   - Serializátory, data mappery a formátovače výstupů.
3. **Pravidla a invarianty:**
   - Porušení byznys pravidel (např. záporný zůstatek, duplicitní přiřazení, neplatná kombinace parametrů).
   - Izolace od vnějších služeb (testy běží v paměti v řádu jednotek milisekund bez reálné DB a sítě).

---

### OBLAST B: Backend – Integrační testy (API, DB, Middleware, Asynchronní úlohy)
1. **API Kontrakty & Routy:**
   - Testování všech HTTP metod (GET, POST, PUT, PATCH, DELETE) i RPC/GraphQL/WebSocket operací.
   - Správnost status kódů (200, 201, 204 vs. 400, 401, 403, 404, 409, 422, 500).
   - Validace těla odpovědí (payload shape/schema) a chybových JSON struktur.
2. **Middleware & Bezpečnostní řetězec:**
   - Autentizační middleware (validní token, expirovaný token, neplatný podpis, chybějící hlavička).
   - Autorizační pravidla (RBAC / ABAC) – přístup s nízkými vs. vysokými právy, přístup k cizím zdrojům (IDOR prevence).
   - Rate limiting, CORS politiky, Content-Security-Policy a hlavičky.
3. **Databázová vrstva & Data Integrity:**
   - Transakční integrita: atomické operace (ACID), ověření rollbacku při chybě uprostřed transakce.
   - Databázové constrainty: unikátní klíče, foreign keys, not null, kaskádové mazání.
   - Složité SQL/ORM dotazy, joiny, agregační funkce, filtrování a paginace.
   - Testování databázových migrací a seedů (up & down).
4. **Externí služby, Webhooky a Fronty:**
   - Simulace a mockování třetích stran (platební brány, emailing, externí API) přes stuby/fakes či Mock Service Worker (MSW).
   - Příjem a ověření signatur příchozích webhooků (např. Stripe/Stripe signature).
   - Zpracování úloh na pozadí (background workers, fronty jako Redis/BullMQ/Celery/RabbitMQ) – úspěch, selhání, retry logika, dead-letter fronta.

---

### OBLAST C: Frontend – Unit & Integrační testy komponent
1. **Klientská logika a správa stavu:**
   - Custom hooky, store akce a reducery (Redux, Zustand, Pinia, Vuex, context).
   - Klientské validace formulářů a sanitizace.
2. **Komponenty v izolaci (React Testing Library / Vue Test Utils):**
   - Správné renderování v různých stavech: Loading (skeleton/spinner), Error (chybový banner), Empty state, Success state.
   - Odchycení uživatelských událostí (kliknutí, psaní do inputu, změna výběru) bez testování implementačních detailů.
   - Přístupnostní atributy (ARIA role, labely, viditelné focus stavy).

---

### OBLAST D: Frontend – E2E testy (Playwright)
1. **Happy Paths & Core User Flows:**
   - Kompletní průchody aplikací od začátku do konce (Registrace → Onboarding → Vytvoření dat/CRUD → Zpracování/Checkout → Odhlášení).
2. **Formuláře a interakce v reálném prohlížeči:**
   - Každé pole: prázdné vstupy, mezní délky, XSS/SQLi injection vstupy v UI, správnost zobrazení chybových hlášek pod poli.
   - Tlačítka: disabled stavy během probíhajícího requestu, prevence double-clicku.
3. **Role a přihlašování v prohlížeči:**
   - Přístup nepřihlášeného na privátní URL (redirect na login a návrat zpět na původní URL po přihlášení).
   - Práva v UI: skrytí nepovolených akcí, zobrazení 403 Forbidden při přímém zadání URL.
   - Expirace session a chování při odhlášení na jiné záložce.
4. **Edge Cases, Síť a Asynchronní stavy:**
   - Chování UI při chybě backendu (HTTP 500, timeout) nebo ztrátě spojení (`context.setOffline(true)`).
   - Toast/Alert notifikace.
   - Paginace, filtrace, řazení a zachování parametrů v URL (query params, reload).
5. **Konkurence a paralelní akce:**
   - Dvě okna prohlížeče (multi-context) editující tutéž entitu současně.
   - Refresh stránky nebo tlačítko Zpět v průběhu rozpracované operace.
6. **Playwright Architektura a Best Practices:**
   - Uživatelsky orientované lokátory: `page.getByRole()`, `page.getByLabel()`, `data-testid` (zákaz křehkých XPath a generovaných CSS).
   - Web-First Assertions: striktní zákaz `waitForTimeout()` a `time.sleep()`; výhradně auto-waiting asserty (`toBeVisible()`, `toHaveText()`).
   - Auth State Reuse: využití `storageState` a setup projektů (`auth.setup.ts`) pro eliminaci opakovaného manuálního přihlašování.
   - Page Object Model (POM) a Custom Fixtures (`test.extend`).
   - Mobilní viewporty a Trace Viewer (`trace: 'on-first-retry'`).

---

### OBLAST E: Testovací data, hygiena a izolace prostředí
1. **Izolace od produkce:** Testy mají striktní zákaz přistupovat k produkční databázi a live produkčním klíčům.
2. **Databázový sandbox:** Dedikovaná testovací databáze (jiný port, test DB schéma, in-memory nebo testcontainers).
3. **Deterministický úklid (Teardown):** Každý test po sobě uklidí svá data (transakční rollback, truncate test tabulek, API cleanup hook). Žádný test nesmí záviset na předchozím testu.
4. **Práce s citlivými mocky:** Reálné platby a emaily se v testech mockují, aby nedocházelo k nechtěnému odesílání externích požadavků.

---

#### POŽADOVANÝ FORMÁT VÝSTUPU:

### 1. Rychlý audit stávajícího stavu
- **Přehled testovacích nástrojů:** Které frameworky v repozitáři existují (pro backend i frontend) a jak jsou nakonfigurovány.
- **Odhad reálného pokrytí (%) podle modulů:**
  - Backend (Byznys logika / API / DB vrstva)
  - Frontend (Komponenty / Stav / E2E toky)
- **Slepá místa (Blind spots):** Klíčové funkce a endpointy, které jsou v současnosti zcela bez testů.
- **Audit kvality stávajících testů:** Flaky testy, umělé spánky (`sleep`, `waitForTimeout`), křehké selektory, chybějící asserty (smoke testy bez ověření výsledku), mrtvé/zakomentované testy.

### 2. Kompletní matice chybějících testů (připraveno pro implementaci)
Navržené testy rozděl do 4 logických kategorií:
- **A) Backend Unit testy** (Domain & Logic)
- **B) Backend Integrační testy** (API, DB, Middleware)
- **C) Frontend Komponentové testy** (Komponenty, Form validace, Store)
- **D) E2E Testy** (Playwright toky v prohlížeči)

U každého navrženého testu uveď:
- **Modul / Komponenta / Endpoint**
- **Priorita:** P0 (Kritický flow, blokátor releasu) / P1 (Vysoká) / P2 (Střední) / P3 (Nice-to-have)
- **Scénář & Cíl testu:** Co přesně se testuje (Happy path / Negativní test / Validace / Edge case / Oprávnění).
- **Vstupní podmínky (Arrange):** Výchozí stav dat, fixture, autentizační role, mockované závislosti.
- **Provedená akce (Act):** Volání metody, HTTP požadavek, kliknutí/vyplnění v prohlížeči.
- **Očekávaný výsledek a assert (Assert):** Přesné ověření návratové hodnoty, status kódu, změny v DB nebo zobrazení v UI.
- **Riziko absence testu:** Konkrétní dopad na byznys nebo bezpečnost, pokud tento test chybí.

### 3. Návrh testovací architektury a konfigurace
- **Backend test runner:** Doporučená konfigurace runneru (Vitest / Jest / Pytest), oddělení unit a integračních běhů, nastavení testovací DB (migrace, seed, in-memory DB / SQLite / testcontainers).
- **Mocking strategie:** Kde použít reálnou testovací DB vs. kde mockovat externí služby (MSW, stubs).
- **Playwright architektura:** Struktura Page Objectů (`pages/`), setup projekt pro autentizaci (`auth.setup.ts`), custom fixtures pro rychlý seed dat přes API.

### 4. Hygiena testovacích dat a CI integrace
- **Strategie resetu dat:** Způsob zajištění čistého stavu mezi testy (transakční rollbacky pro backend, izolované sessions a fixtures pro E2E).
- **CI Pipeline:** Doporučené kroky v CI (paralelizace, sharding, ukládání artefaktů při selhání).

### 5. Definice hotova (DoD) pro testovací sadu
- Měřitelná kritéria připravenosti pro produkci (např. 100 % P0/P1 scénářů pokryto, nula flaky selhání v 5 po sobě jdoucích bězích, běh backend unit testů pod X sekund, celkový běh E2E pod Y minut).

---
Po vygenerování tohoto reportu se zastav a počkej na pokyny uživatele, které testy schvaluje k implementaci.

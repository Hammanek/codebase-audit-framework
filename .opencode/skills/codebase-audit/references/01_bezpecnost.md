# 01 — Bezpečnostní audit (READ-ONLY)

## Cíl

Identifikovat konkrétní cesty ke ztrátě důvěrnosti, integrity, dostupnosti nebo obchodních pravidel. Zaměření je OWASP a skutečná data flow, nikoli seznam keywordů automaticky povýšených na zranitelnost.

## Předpoklady

Zjisti stack, entry pointy, API, auth middleware, session/cookie model, prává role, storage, externí služby a závislosti. Rozhodni `N/A` pro oblasti, které projekt nemá. Audit je **READ-ONLY**; žádný útok na živou službu, exploit, seed ani mutace konfigurace bez samostatného schválení.

Uveď u každého závěru druh důkazu: `observed`, `measured`, `calculated`, `inferred`, externí `settings/policy`, nebo `NOT VERIFIABLE FROM REPOSITORY`. `file:line` patří skutečnému zdroji; chybějící znaky/protektor popiš prohledaným místem. Neologuj ani necituje přečtené tajemství a osobní údaje. Neznámé hodnoty nebo prostředí nejsou důkazem pass/fail.

## Oblasti auditu

1. **Autentizace a session:** password hash/cost/salt, reset flow, cookie `HttpOnly/Secure/SameSite`, JWT algoritmus/audience/expiry/rotace/invalidace, brute-force ochrana. Pověření jen v klientovi není serverová kontrola.
2. **Autorizace:** server-side pravidla na každé relevantní akci, RBAC/ABAC, tenant boundary, IDOR/BOLA, horizontální/vertikální eskalace, privilegované funkce.
3. **Injekce a data flow:** sleduj untrusted zdroj → transformace → sink. Prověř SQL/NoSQL parametrizaci, command argumenty/shell, path canonicalization/traversal, header/SSRf a mass assignment. `eval`, `pickle` nebo `shell=True` je kandidát k důkazu kontextu a trust boundary, ne automaticky prokázaná injekce.
4. **XSS a výstup:** user-data do `innerHTML`, HTML/script/URL/context sinks, encoding dle kontextu, `textContent` kde patří, DOM vs. stored XSS, CSP jako doplněk místo náhrady escapingu. String v dokumentaci není provedení kódu.
5. **CSRF/CORS/webhooky:** u ambient cookie/session autority vyžaduj na state-changing operaci efektivní obranu (CSRF token, ověřený Origin nebo ekvivalent). U explicitního Bearer tokenu posuď skutečnou autoritu a CORS předpoklady; token CSRF není plošně povinný. Podepsané webhooky včetně replay/retence a invalidace.
6. **DoS a limity:** bruteforce, drahé exporty/reset, payload velikost, upload limity, rate/fairness politika, per-operation timeouts a bounded retries. Samotná existence rate limiteru nedokazuje ochranu concurrency/race.
7. **Úniky a storage:** stacktrace/debug, `.bak`, `.env`, debug endpointy, access/Sentry logy, URL tokeny, komentáře s tajemstvím; upload MIME/size/canonical target mimo webroot a bezpečné MIME servírování.
8. **Kryptografie:** TLS, entropy, standardní knihovny, šifrovat vs. hashovat. MD5 nebo SHA1 je bezpečnostní problém podle použití pro integritu/heslo/podpis, ne automaticky u nezabezpečeného checksum identifikátoru; DES a vlastní kryptografické konstrukce vyhodnoť jasně s kontextem.
9. **Supply chain/platforma:** známá CVE balíčků, lock/pin action/base image, HTTP security headers (CSP, HSTS, clickjacking protection, Referrer-Policy), PWA/Service Worker cache citlivých dat a `localStorage` trust boundary.
10. **Business a concurrency:** znaménko, přeplatek/refund, duplicate submission, ID generation, clone bypass, TOCTOU, limity transakce a race pod sdíleným zápisem. Osamocená kritická logická chyba je nález i bez systematického opakování.

## Struktura reportu

- Scope, pokrytí a nedostupné zdroje; ne tvůj numerický health score.
- `SEC-XX`, `soubor:řádek` nebo externí zdroj, kategorie, závažnost, evidence kind, ověřená cesta/předpoklady a dopad.
- Navrhovaná náprava jako neprovedený návrh, relevantní test/regression risk a explicitní `estimate`, pokud odhaduješ práci/rychlost. Exploit scénář píš jen tam, kde je podložen; jinak `inferred` a potřebný důkaz.
- Prioritizované dávky P0–P2 a doložené pozitivní chování. Poukaz na `NOT VERIFIABLE FROM REPOSITORY` není kladný posudek.

Report předej a čekej na schválení. Nespouštěj útočný test, neimplikuj kompletní bezpečnost z nulového scanner výstupu a neimplementuj před schválením.

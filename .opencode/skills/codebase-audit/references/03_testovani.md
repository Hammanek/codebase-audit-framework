# 03 — Audit testovací strategie a mezer (READ-ONLY)

## Cíl

Zhodnotit, zda testovací pyramida ověřuje rizika změn, chování kontraktů i kritické uživatelské toky. Testy snižují riziko regrese; nemohou kompletně eliminovat skryté chyby ani nahradit relevantní manual, exploratory, usability, accessibility a release ověření.

## Předpoklady

Zmapuj stack, build/test runner, existující testy, API/UI plochy a podmínky oprávněného běhu. Frontend E2E nevyžaduj u projektu bez frontendu, backendové integrace u pouhé dokumentační změny ani test proces během **READ-ONLY** auditu. Oblasti označ `N/A`, pokud plocha neexistuje. Test absenci dolož prohledanými soubory/konvencemi; číselné pokrytí `not measured`, dokud není měřicí běh s nástrojem a výstupem.

Používej důkazy `observed`, `measured`, `calculated`, `inferred`, `settings/policy`, `NOT VERIFIABLE FROM REPOSITORY`. Jednotlivé chování testu je relevantní k riziku změny, ne plošný požadavek „všude backend i E2E“.

## Oblasti auditu

1. **Unit fast/small scope:** business pravidla, stavové přechody, výpočty/čas/UTC, validátory, serializace, meaningful boundaries. Záměrné chyby boundary a degenerované vstupy; neokrádáni testů o výsledek pouhým `does not throw`.
2. **Integrace a kontrakty:** middleware/auth/permissions, status+payload+error code, databázové constraints/transakce, rollback, ORM/query výsledky i ordering, middleware a async workers. Integrace zachovává reálné boundary chování, mock jen potřebnou vnější závislost.
3. **Components:** chování React/Vue/… podle projektu, hook/store, role přístupných elementů, loading/error/empty/success stavy, user akce, rozbité vstupy, nekřehké asserty přes role/labely.
4. **E2E/Playwright:** kritické flow, permission/expiry, races/multi-context, offline/timeouts/retry/double-click a browser states. Použij web-first asserty (`toBeVisible`, `toHaveText`), explicitní state přechody a relevantní lokátory; `waitForTimeout` nebo `time.sleep` jako synchronization hack je kandidát na důkaz potřeby, ne automaticky zakázaná hodnota timeout budgetu API.
5. **Test kvalita:** snapshot/overmock implementační detailu, tiché catch/teardown, shared-state závislosti, stochastika/flaky evidence, viewport/horizontální/diacritic/extreme data. Jedna absentní unit kontrola v kritickém error path může být významnější než navržení dalších desítek happy paths.
6. **Migrace a fixture:** downgrade/**down migration** testuj **only where supported** migračním frameworkem na povoleném disposable zástupci původních verzí. U podporované migrace ověř data výsledku a kompatibilitu; noop rollback nemá být označen úspěchem. Testuj getter statusů a reálné parametry očekávané external volání, ne pouze existence mocků.

## Verified Beyond Mocks

Mock/stub dokazuje chování aplikace vůči modelu závislosti vytvořenému autorem double. Nedokazuje, že model odpovídá skutečné závislosti; stejný chybný předpoklad mohou sdílet produkční kód i mock. Princip platí nezávisle na jazyce, SDK, frameworku, databázi, transportu nebo browseru.

### 1. Identifikuj skutečnou hranici a její kontrakt

Při každé významnější změně externího rozhraní zmapuj externí SDK/knihovnu, synchronous či asynchronous volání, network/file/database transport, browser/DOM/API runtime i vlastní wrapper, adapter, cache, queue, retry, lifecycle a shutdown. Významnost odvoď od uživatelského rizika a změněného chování, ne od existence libovolné knihovny.

Zjisti kontrakt z **installed implementation** konkrétní verze, **authoritative documentation** téže verze nebo kontrolovaného runtime průchodu. Neodvoď jej z tvaru mocku ani z produkční implementace, kterou právě ověřuješ. Porovnej reálnou závislost, produkční kód i doubles v těchto bodech, pokud jsou relevantní:

- vstupy, výstupy, typy, synchronous versus asynchronous chování a **concurrency** (konkurence);
- výjimky/chybové stavy a **data variants**, které může produkce skutečně vracet;
- **cancellation**, **timeout**, **close**, **retry**, lifecycle a pořadí událostí;
- **shared state**, transakce, ownership a uklizení všech prostředků včetně chybových cest.

### 2. Vyžaduj minimální reálný důkaz u významných wrapperů

U každého významného wrapperu požaduj **minimal executable real dependency contract** test proti reálné implementaci dostupné v běžném prostředí, ne jen source review nebo shodu s mockem. V read-only auditu navrhni konkrétní test, cíl, bezpečnostní hranice a očekávaný důkaz; nespouštěj jej bez oprávnění. Ve schválené implementaci spusť nejlevnější věrohodnou kontrolu včetně potřebného setup → použití → jedna typická událost → **cleanup**.

Vrstvy se nesmí zaměňovat:

- **A. Static review:** pozorované kódové vzory, kontrakt v dokumentaci a limity analýzy; ne živé chování.
- **B. In-memory/dependency contract test:** skutečné datové typy a runtime mechanismy daného prostředí; nemusí používat externí službu nebo skutečný transport.
- **C. Real integration smoke:** skutečná transportní/integrační cesta v minimálním rozsahu setup → použití → typická událost → cleanup.
- **D. Live external verification:** pouze bezpečná, dostupná a uživatelem povolená kontrola existující externí služby. Nikdy neprováděj irreversible nebo **paid** operace pro zvýšení pokrytí.

Preferuj nejlevnější důkaz, který stále testuje skutečnou hranici: instalovanou verzi a runtime objekt, lokální server přes skutečný HTTP transport, dočasnou složku se skutečnými filesystem/atomic operacemi, izolovanou databázi/kontejner nebo skutečný browser. Opt-in live smoke pouze po samostatném schválení, s read-only či bezpečným rozsahem a kontrolovaným cleanup.

### 3. Kalibrace doubles a regrese

Rychlé unit testy ponech. Mock/stub odvoď od dohledaného chování reálné závislosti a při změně kontraktu zkontroluj, zda doubles nezachovávají starý nebo neexistující model. Regression test musí reprodukovat skutečný mechanismus selhání; nesmí pouze potvrdit chtěný výsledek jednodušším mockem. Pokud kontrakt nelze věrohodně simulovat, označ jej `NOT VERIFIED` místo iluze jistoty.

Pokud služba nebo **credentials** nejsou dostupné, ověř maximální bezpečný rozsah lokálně a zbytek označ `not verified / not run`. Nepřepisuj test tak, aby úspěch vypadal jednodušeji než realita; neinicializuj službu z neznámé konfigurace a nikdy neloguj credential hodnoty. Samotná existence mock/unit PASS neurčuje vyšší úroveň důkazu.

## Fail-closed izolace cíle

Před spuštěním jakéhokoli test runneru vyžaduj:

- **explicitly approved disposable** target s jednoznačnou identitou account/host/database/schema;
- **allowlist** tohoto cíle a **non-production credentials** bez přístupu k produkci;
- blokované či faked live externí služby včetně plateb/e-mailu/webhooků a postranních cleanup kanálů;
- oddělené test artifacts, bezpečný teardown namespace a absence spoléhání na jiný port jako důkaz izolace.

Pokud je konfigurace chybí, produkční, production-like, nebo nejasná, **abort before test discovery**, setup importů, conftest/pluginů, hooks, migrace, seedu či cleanupu. Jinak může samotná inicializace frameworku spustit destruktivní operaci. `TRUNCATE` nebo down migrace na sdíleném cíli není sanitizovaný teardown. V read-only audit fázi tyto podmínky zdokumentuj, neobcházej vynucení spuštěním.

## Struktura reportu

1. Plochy a runnery, relevantní pozorované mezery, `not measured` pokrytí; nedostupný cílový stav není důkaz absence testů.
2. Matice navržených testů: ID, plocha, riziko, priority P0–P3, Arrange–Act–Assert, přesná očekávání výsledku/chyb/side effects. Uveď varování pro produkční target a test možnosti bez závislosti na předchozím testu.
3. Architektura fixture/connection/test cleanup: oddělené namespace, stavy existující history, kontrakt migrace a policy globálního resetu. Nevytvářej reálná data v audit fázi.
4. CI plán odděluje unit/integraci/E2E jen pro aplikovatelné povrchy, timeout budgets a deterministické artefakty. Definition of Done: **relevant** tests zdůvodněné a všechny skutečně spuštěné relevantní kontroly uspěly podle doloženého výstupu; žádný univerzální počet běhů nebo nulový regresní claim bez důkazu.

Po reportu počkej na schválení nových testů/případného běhu a cíle. Neuváděj nespustěnou sadu jako `passed`.

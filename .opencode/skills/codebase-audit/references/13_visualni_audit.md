# 13 — Vizuální audit webu (READ-ONLY před schválením)

## Cíl

Pro požadavky jako „vizuální audit webu“, „vizuální kontrola všech stránek“ nebo full-site visual/browser review doložit **skutečně vykreslené a prohlédnuté chování**, nikoli pouze zdrojový kód či existenci screenshotů. Navazuje na 06 (obecné UX/UI) a 07 (přístupnost).

## Závazný postup

1. **Bezpečný scope:** urči project root, base URL nebo start command, role, dodané routes, povolené procesy a akce. Artefakty ukládej mimo auditovaný projekt do schváleného dočasného adresáře. Chybějící přístup nebo nejasnou konfiguraci označ jako blocker; neinicializuj cizí služby. Neprováděj destruktivní, placené ani produkční akce pro zvýšení pokrytí.

**Nerušivý běh a cleanup:** při nerušivém běhu použij vlastní headless runtime; jinak minimalizuj jen vlastní okno. V `chrome-devtools` použij `background: true`, jedinečný `isolatedContext` a `emulate`; flag sám nedokládá OS focus. Okamžitě registruj vlastní taby/processy a v `finally` je po úspěchu i chybě zavři. Nepoužívej plošné `Stop-Process -Name chrome` a neuzavírej uživatelův Chrome, cizí taby ani sdílený runtime. Ověř `list_pages`/PID a reportni cleanup či blocker.

2. **Coverage inventura před procházením:** slouč route config, navigaci, sitemap/same-origin odkazy a uživatelem dodané skryté routes. Plánuj `route × role × viewport × relevantní stav`. Není-li projektový rozsah určen, použij desktop 1440×900 a mobil 390×844. Nepředpokládej, že navigace nebo manifest automaticky obsahuje úplnou množinu stránek.

3. **Reálný browser review:** každou dostupnou položku vykresli a výsledek skutečně vizuálně prohlédni. Uložený, ale neprohlédnutý screenshot není vizuální důkaz. Posuď smysl obsahu, layout, překryvy, oříznutí, typografii, navigaci, responzivitu a relevantní loading/error/empty/success stavy. Proklikej bezpečné uživatelské toky. Zaznamenej příslušné page/console/network chyby bez cookies, tokenů, hesel ani PII. Zdrojová analýza slouží k vysvětlení pozorovaného problému, ne jako náhrada renderu.

4. **Coverage truthfulness:** u každé položky použij příslušný stav:
   - `rendered-reviewed`: vykresleno a vizuálně posouzeno v uvedeném rozsahu;
   - `source-only`: zdroj dohledán, render neposouzen;
   - `blocked`: cíl znám, ale přístup či instrumentace chybí;
   - `not run`: cíl znám, kontrola nebyla vykonána.

   Zvlášť uveď meze discovery; nedohledanou route nelze považovat za pokrytou. Nula chyb v jednom viewportu není sitewide pass. Negarantuj nalezení všech skrytých routes nebo všech chyb.

5. **Report a stop:** uveď scope, verzi/prostředí, coverage matici, použité důkazy a všechny `not verified/not run` hranice. Nálezy prioritizuj P0–P2 pomocí findings ID, URL, viewportu/role, repro scénáře, pozorovaného dopadu, screenshotu/runtime důkazu a relevantního `file:line`, je-li dostupný. Odděl `inferred` source kandidáta od vizuálně pozorovaného defektu. Přidej doložené funkční plochy a `tests/processes not run`, pokud se relevantní procesy nespustily. `ZERO FINDINGS` použij jen s přesným rozsahem.

6. **Report → schválení → oddělená implementace:** i při původním „auditni a rovnou vše oprav“ předej report a čekej na explicitní schválení konkrétních findings ID nebo priorit. Během auditu nic neupravuj. Automatický vizuální nástroj nebo accessibility scan předává kandidáty, nikoli certifikaci UI/WCAG.

## Schválené opravy

Implementuj pouze schválenou dávku. Před změnou chování použij `test-driven-development`: reprodukuj konkrétní problém selhávajícím relevantním testem a ověř očekávané RED. Po minimální opravě spusť všechny relevantní autorizované kontroly a cílený before/after browser review se skutečně prohlédnutými výsledky. Uveď provedené běhy a jejich výstupy; lokální úspěch není důkaz absence regresí na celém webu. Rozšiřující redesign nebo další nálezy nepřidávej bez schválení.

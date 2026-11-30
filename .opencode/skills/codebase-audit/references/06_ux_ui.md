# 06 — Audit UX a UI (READ-ONLY)

## Cíl

Zhodnotit konkrétní UI prvky a uživatelské toky: orientaci, dokončení úkolu, zpětnou vazbu, chyby a responzivitu. Bez uživatelského výzkumu/telemetrie popisuj možné překážky a **potential user impact**, ne prokázanou frustraci všech uživatelů.

## Předpoklady

Zjisti reálnou platformu, routing, obrazovky, user roles a týmové/designové konvence z repozitáře. `N/A` pro neexistující frontend, flow anebo médium. **READ-ONLY**: žádný redesign nebo spuštění browseru, pokud není autorizován; zdrojová deklarace a vykreslené chování nemají být zaměňovány. Nepoužívej generické doporučení bez navigace konkrétního úkolu.

Důkazy označ `observed`, `measured`, `calculated`, `inferred`, `settings/policy`, `NOT VERIFIABLE FROM REPOSITORY`. U runtime uživatelského testu dolož skutečný scénář a prostředí. Výstup časů/čísel nákladů je `estimate` plus verification, nikoli nadějná fakta. WCAG posouzení patří specializované 07, ne jen barevnému pocitu.

## Oblasti auditu

1. **Navigace a informační architektura:** poloha v appce, zpět/up/resume, konzistence akcí/ikon/terminologie, URL odpovídající flow stavu, chybící vypnutí režimu, ochrana rozpracované práce.
2. **Formuláře a validace:** jasné labely/povinné vstupy, uložení hodnot, skupiny, kontextově vhodné ověření. Reaguj na **blur**, po prvním submitu, nebo během psaní jen když je feedback užitečný a stabilní; nehlas chybu nedokončeného ještě validního prefixu. Zvládni **IME composition**, klávesnici, focus stability, `aria-describedby` a live announcement emailu nebo příkladu, nikoli novou zprávu po každém znaku.
3. **Asynchronní odpovědi:** out-of-order responses nesmí přepsat novější vstup nebo jinou operaci; resubmit, cancellation/stale response a timeout retry mají jednoznačný stav. Spinner/disabled button neoznamuje uložení, které ještě neproběhlo.
4. **Feedback/error/empty:** loading bez ticha, human-readable chyba s opravitelnou akcí, offline/server/no-data a retry/návrat. Empty state má vysvětlovat důvod a další krok, ne jen absenci řádků.
5. **Keyboard a composite widgets:** všechny funkce ovládat klávesnicí podle očekávaného widget patternu, včetně **arrows**, **roving** tabindex/`aria-activedescendant` u menu/tabs/radiogroup/grid. Nevynucuj Tab stop na každé položce. Dialog má focus trap/restore a Escape, ne style hover jako jedinou cestu.
6. **Responzivita a touch:** viewport, horizontální overflow, lokální scroll oblasti, obsah a dotykové cíle s mezerami; 44×44 CSS px může být usability doporučení, nikoli obecně WCAG 2.2 AA práh (viz 07). Extremní text/jazyk/emoji/IME/rotace a počítání layout změn.
7. **Optimistic UI a transakce:** sync pouze se zjevným **rollback**/reconciliation a indikací chyby/pending při reject, timeout, offline, retry, duplicate. **Irreversible**, finance/permissions/destructive sharing nemá být optimistické jen proto, že selhání je nepravděpodobné. U ukládání rozhodni pending/success/durability kontrakt.
8. **Onboarding a text:** první akce, context help, diakritika, terminologie formální/konzistentní, chyba objasná bez stacktrace. Nezamlčuj administrativní/nevratné operace za jednoduché „OK“ bez následku.

## Struktura reportu

- Scope obrazovky/flow a typ důkazů (source inference vs. observed rendered/manual/user behavior); nevyznačuj všeobecnou libost za naměřený stav.
- `UX-XX`, obrazovka/flow, prvek+kód `soubor:řádek`, uživatelský scénář selhání/exaktní očekávané chování, vážnost, possible vs. observed dopad.
- Návrh stavu před/po, fallback/recovery a test symbolů: IME, blur/resubmit, **out-of-order**, arrow/roving focus, rejection/retry/offline/duplicate. Odhad času a dopadu výslovně **estimate**.
- Inventura loading/error/empty dle pouze existujících toků a dávky se samostatným schválením.

Report předej a čekej. Nepřepisuj style guide ani neimplementuj redesign před schválením.

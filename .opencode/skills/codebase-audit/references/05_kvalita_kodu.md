# 05 — Audit kvality kódu (READ-ONLY)

## Cíl

Zhodnotit čitelnost, udržovatelnost, architekturu a chybové hranice podle konvencí a reálného dopadu na změnu. Hledat opakující se vzory **i isolated high-impact defect**, například jediné spolknutí výjimky v kritickém finančním nebo bezpečnostním procesu.

## Předpoklady

Zjisti stack, architecture entry pointy, style/lint/type konfigurace a existující test kontrakty. Nepřikazuj jiný framework v **READ-ONLY** auditu. Projekty bez konkrétní vrstvy mají relevantně `N/A`, ne uměle vytvořený dluh. Označ důkaz `observed`, `measured`, `calculated`, `inferred`, externí `settings/policy`, `NOT VERIFIABLE FROM REPOSITORY`; statický kandidát není prokázaná budoucí regrese.

## Oblasti auditu

1. **Architektura a dependency direction:** odpovědnost modulů, separation UI/business/data, coupling/cycles, sdílený mutable state, invariant hranic, API kontrakty. Drobná odchylka od vzoru není automaticky architektonický dluh.
2. **Error handling a bezpečnost:** prázdný catch, potlačené read/parse errors, absence kontextu/status finalization, fail-secure a fail-closed stavy, tajemství/PII v logu. Jedna chyba bez opakování může být kritický **isolated high-impact** nález.
3. **Duplikace a mrtvý kód:** ověřené copy-paste/near-duplicate implementace, utility konflikty, unused imports/exports, zakomentované či nepoužívané implementace. Specifické semanticky rozdílné fáze neslučuj pro povrchní DRY.
4. **Komplexita a testovatelnost:** line count, parameter count a nesting slouží jen jako **signal** k přečtení a důkazu rizika. Dlouhá jednoduchá funkce není defect jen kvůli limitu. Navrhni rozklad, pokud zhoršuje rozumění, rozšiřitelnost, nezávislé testování nebo vedlejší efekty; zdůvodni scénářem změny.
5. **Typová bezpečnost a data:** neprověřené vstupy u serializace/deserializace, `any`/dynamic mezery, přetypování, nullable/undefined handling, mutable aliasing, kontrakt chybové návratové hodnoty. Knihovna může veřejný export potřebovat i bez lokálního volání.
6. **Naming a konvence:** pojmenování záměru/side-effectu, konzistentní env key/config a formátování, terminologie domény. Neduplikuj generický SOLID komentář k očividné funkci; clean code je pragmatický, ne maximální počet abstrakcí.
7. **Komentáře a build/dependencies:** nejasný invariance/eligibility boundary verbose TODO bez vlastníka/kontextu, lock/build warnings, reálně nepoužívané, zastaralé a deprecated balíčky i chybový path. Public API dokumentuje kontrakt, ne každou implementační řádku.
8. **Chyby skriptů a evidence:** silent `except/pass`, no-process restrictions, explicitní status a chyba neúplné operace. Nepřehlasuj nulový výstup z nevalidního kořene nebo nástroje za kvalitní codebase.

## Struktura reportu

- Scope a architektura/konvence; doložené priority s ohledem na change frequency a dopad.
- `CODE-XX`: `soubor:řádek`, konkrétní příklad/selhací scénář, izolovaný vs. opakovaný mechanismus, závažnost a evidence kind. U systémového vzorce uveď reprezentativní instance a způsob hledání rozsahu.
- Navrhovaný change surface, nízký/vysoký regression risk a **verification** (které chování se musí nezměnit). Čas a dopad označ **estimate**; každá rychlá oprava má ohodnocené možné regresní riziko.
- Dávky bez nepřiměřeného framework rewrite: první fail-closed/error chování, potom opakovaná odchylka, refaktoring jen s relevantními testy. Pozitivně uveď konvence a malé jasné moduly, které nemají být přepisovány.

Po reportu se zastav pro schválení. Přečíslení thresholdů není důkaz zdraví projektu ani povolení k přepisu.

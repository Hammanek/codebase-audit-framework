# Audit reference — výběr metodiky

READ-ONLY reference návazné na hlavní `SKILL.md`. Nejprve identifikuj projekt, jeho cíl a reálné plochy; neprovozuj univerzální checklist jako důkaz kalidad každé aplikace. Každá oblast používá `N/A`, evidence `observed` / `measured` / `calculated` / `inferred`, externí `settings/policy` a `NOT VERIFIABLE FROM REPOSITORY` pro neznámý stav.

## 11 základních oblastí

| Soubor | Oblast | Rozsah a poznámky |
| :--- | :--- | :--- |
| [01_bezpecnost.md](01_bezpecnost.md) | Bezpečnost | OWASP, auth a sessions, RBAC/IDOR, data flow/injection/XSS/CSRF, storage, supply chain |
| [02_databaze.md](02_databaze.md) | Databáze a data | Constraints, transakce, migrace dle nástroje, obnovení, NoSQL/cache/fronty |
| [03_testovani.md](03_testovani.md) | Testování | Relevantní pyramidové mezery, Verified Beyond Mocks pro skutečné dependency/runtime hranice, fail-closed disposable test cíl a teardown, komponenty/E2E jen když existují |
| [04_vykon.md](04_vykon.md) | Výkon | Celý operation pipeline, call/byte/memory evidence, DB/backend/frontend/network |
| [05_kvalita_kodu.md](05_kvalita_kodu.md) | Kvalita kódu | Architektura, izolované kritické chyby i vzory, duplikace, mrtvý kód, complexity jako signal |
| [06_ux_ui.md](06_ux_ui.md) | UX a UI | Navigace, formuláře/validace vhodná ke kontextu, feedback, IME/async/optimistic recovery |
| [07_pristupnost.md](07_pristupnost.md) | Přístupnost | Kognitivní/motorické/zrakové bariéry, správné WCAG 2.2 SC, rendered/manual testy; není kompletní certifikace |
| [08_dokumentace.md](08_dokumentace.md) | Dokumentace | Role/task evidence, onboarding/API/runbook/model dle applicability, prohledané lokace chybějících dat |
| [09_devops_cicd.md](09_devops_cicd.md) | DevOps a CI/CD | Workflows, secrets/minimal scopes, pinned actions, Docker final stage a externí branch/environment evidence |
| [10_compliance_privacy.md](10_compliance_privacy.md) | Privacy | Technický privacy gap, PII/logy, minimalizace/retence/restore/consent a jurisdikce, ne právní certifikace |
| [11_profilovani_sql_dotazu.md](11_profilovani_sql_dotazu.md) | SQL profilování | Engine-specifické plány, read-only connection, result equivalence, indexace, správný benchmark/SLO |

## Volitelná specializace

| Soubor | Kdy ji použít | Hlavní bezpečnostní hranice |
| :--- | :--- | :--- |
| [12_nativni_windows_vykon.md](12_nativni_windows_vykon.md) | **volitelná** reference pro Windows/native filesystem/cleanup procesy včetně mechanismů probíraných u W11 Deep Cleaner | Capture vs. fresh final mutation gate, per-path reparse/ancestor/process, bounded cancellation/drain, shell/multi-path audit, DISM exclusivity, bez reálných destruktivních benchmarků |
| [13_visualni_audit.md](13_visualni_audit.md) | „vizuální audit webu“, „vizuální kontrola všech stránek“ nebo full-site visual/browser review | Reálně vykreslené a prohlédnuté důkazy, route × role × viewport × state coverage, artefakty mimo projekt, žádné opravy před schválením reportu |

Specializované reference nejsou povinnou součástí každého auditního režimu. W11 implementace nebo experimenty nespouštěj pouze na základě načtení reference 12. Browser review a interakce spouštěj pouze v autorizovaném rozsahu reference 13; samotné načtení není důkaz vykreslení.

## Doporučený řetězec

1. Uživatelský cíl a **scope** (backend, frontend, data, native I/O, CI, compliance, UX).
2. **Aplikovatelnost:** relevantní oblast/technology, důkaz z repozitáře a nedostupné zdroje, seznam `N/A`.
3. Analýza od kritických → doporučovaných oblastí; ne nutně všechny čtyři role tam, kde plocha neexistuje.
4. **Volitelný Python skener:** `scripts/audit_scan.py <root>` relativně k skill base; spuštění musí být autorizováno. Výstup je heuristický kandidát s počty/error stavy, ne důkaz bezpečnosti.
5. **Report:** source `soubor:řádek` pro obsah, externí evidence/settings nebo přesně prohledané entry pointy pro absence, druh evidence, dopad, estimate, dávka opravy a verification.
6. Předání uživateli a čekání na schválení konkrétních dávek. Implementace a mutující měření jsou ošetřené samostatně.

## Časté chybné praxi, kterou reference odmítají

- `EXPLAIN ANALYZE`, migrace, truncate či PRAGMA setter považovat za read-only inspekci.
- Měřená čísla/user dopady/health score vymýšlet z pouhé existence kódu nebo patternu.
- Každý scanner hit převést na prokázaný exploit, absenci nastavení mimo repozitář na existentní kód, a menší line count na kvalitu.
- Zelene mock/unit testy vydávat za důkaz shody se skutečnou externí závislostí; reálná local contract/integration evidence a neověřený live scope mají oddělené stavy.
- Při optimalizaci delete/cleanup odstranit fresh identity/reparse boundary, pending drain, exact per-path account nebo safeness pro zkrácení času.
- Prezentovat zkopírované pokyny jako globální instrukci přepsáním cizího OpenCode configu; instalace má spravované umístění a bezpečnostní transakci.

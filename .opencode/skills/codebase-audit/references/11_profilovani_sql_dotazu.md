### ÚLOHA: Hloubkový audit profilování a optimalizace SQL a databázových dotazů (READ-ONLY)

Tvým cílem je provést kompletní **profilovací a optimalizační audit všech databázových dotazů** v aplikaci.
Audit se nezaměřuje pouze na syntaktickou kontrolu kódu, ale aktivně analyzuje **reálný prováděcí plán dotazů (Execution Plan)**, chování databázového optimizeru, indexační pokrytí, paměťovou a I/O náročnost, latenci prvního výsledku (Time to First Result) a škálovatelnost na extrémních datech (99. percentil).

DB engine (SQLite, PostgreSQL, MySQL, DuckDB, MongoDB atd.), schéma a ORM/driver si zjisti sám z repozitáře (DB moduly, modely, migrace, konfigurace spojení).

---

#### ⛔ STRIKTNÍ PRAVIDLA AUDITU:
1. **REŽIM POUZE PRO ČTENÍ (READ-ONLY):** Za žádných okolností neměň existující kód ani neprováděj zápisy (INSERT, UPDATE, DELETE, ALTER, DROP) do produkčních či vývojových databází.
2. **BEZPEČNÉ MĚŘENÍ A PROFILOVÁNÍ:** Pro měření používej neinvazivní nástroje (`EXPLAIN`, `EXPLAIN QUERY PLAN`, `EXPLAIN ANALYZE`), read-only transakce (`PRAGMA query_only = ON`, `BEGIN TRANSACTION READ ONLY`) a dočasné paměťové benchmarky.
3. **DŮKAZY PŘED DOMNĚNKAMI:** Každý identifikovaný problém musí být podložen konkrétním prováděcím plánem, naměřenou latencí (v milisekundách) a odkazem na `soubor:řádek`.
4. **KONEC ÚLOHY:** Tvůj výstup končí předložením strukturovaného profilovacího reportu a čekáním na instrukce. Žádný kód se neupravuje automaticky.

---

#### ROZSAH ANALÝZY A PROFILOVACÍ METODIKA:

Audit projde veškeré dotazy v aplikaci a prověří je podle následujících 9 klíčových pilířů:

1. **Kompletní katalog dotazů a datových přístupů:**
   - Zmapuj všechny SQL dotazy, ORM volání a databázové operace v kódu.
   - Zařaď je do logických skupin (Vyhledávání, Agregace & Statistiky, Detail entity, Listovací pohledy, Dávkové exporty / Joby).

2. **Analýza prováděcích plánů (`EXPLAIN / EXPLAIN QUERY PLAN`):**
   - **Full Table Scany:** Identifikuj jakékoliv `SCAN TABLE` nebo Sequential Scany na rostoucích tabulkách.
   - **Dočasné třídění na disku/paměti:** Odhal `USE TEMP B-TREE FOR ORDER BY` nebo `USE TEMP B-TREE FOR GROUP BY` (situace, kdy databáze musí miliony řádků vytáhnout a seřadit mimo index).
   - **Index Skip Scany & Spills:** Prověř, zda optimizer správně využívá indexy, nebo zda dochází k hash spillu / temp-file spillu při velkých operacích.

3. **Optimalizace řazení a složených indexů (Composite Indexes):**
   - **Leftmost prefix pravidlo:** Ověř, zda pořadí sloupců v indexu odpovídá filtrům (`WHERE column_a = ? AND column_b >= ? ORDER BY column_c`).
   - **Třídění v databázi vs. třídění v aplikaci:** Prověř, zda náročné `ORDER BY` v SQL nenutí databázi k dočasnému B-Tree řazení, pokud by seřazení již vyfiltrovaných stovek řádků v paměti aplikace (Python/Node.js) provedlo za zlomek milisekundy.
   - **Index-only scans (Krycí indexy):** Prověř možnost přidat často čtené sloupce do krycích indexů, aby se eliminoval nákladný lookup do hlavní tabulky.

4. **Časové řezy, streamování a latence prvního výsledku (Time to First Result):**
   - **Time-Slicing nad velkou historií:** Pokud aplikace prohledává desítky milionů řádků, ověř, zda jsou dotazy děleny do progresivních časových řezů (od nejnovějších k nejstarším) místo jednoho obřího zasekávajícího dotazu.
   - **Paralelizace a prefetching:** Prověř, zda pipeline přednačítá další časové řezy (např. přes worker pool), zatímco klient již přijímá a vykresluje první dávku dat.

5. **Integrita a linearita ukazatele průběhu (Progress Integrity):**
   - **Monotónnost a plynulost:** Prověř matematiku výpočtu průběhu (SSE / WebSocket). Ukazatel průběhu nesmí skákat erraticky (např. z 15 na 52) podle počtu nalezených shod, ale musí lineárně a předvídatelně odrážet prozkoumaný fond dat / časové úseky.
   - **Prevence zamrznutí:** Ověř, že průběžný progress je odesílán i v případě, že daný časový řez nebo blok neobsahuje žádné odpovídající záznamy (nulové výsledky nesmí způsobit freeze ukazatele).

6. **I/O a paměťové ladění embedded databází (SQLite / DuckDB):**
   - **Memory-Mapped I/O:** Ověř nastavení `PRAGMA mmap_size` (doporučeno min. 256 MB pro vícesetmegabajtové až gigabajtové soubory) pro přímé čtení z OS page cache bez režie syscallů `read()`.
   - **Cache a dočasná úložiště:** Prověř velikost mezipaměti (`PRAGMA cache_size = -64000` až `-128000`) a přesun dočasných tabulek do RAM (`PRAGMA temp_store = MEMORY`).
   - **WAL a Concurrency:** Ověř `PRAGMA journal_mode = WAL` a `PRAGMA synchronous = NORMAL` umožňující souběžné čtení více vlákny bez blokování.
   - **Connection Lifecycle:** Prověř, zda se v cyklech neotevírají a nezavírají nová spojení; ověř thread-local reuse.

7. **Zátěžové testování na 99. percentilu (Worst-Case Profiling):**
   - Otestuj chování dotazů nejen na prázdném nebo průměrném stavu, ale na reálném maximu dat:
     - **Extrémní entity:** Největší kanál / uživatel / tenant v systému (stovky tisíc až miliony záznamů).
     - **Vysoko-frekvenční filtry:** Vyhledávání nejčastějších stop-slov nebo generických výrazů (`"ahoj"`, `"the"`, `%a%`).
     - **Neexistující data:** Vyhledávání neexistujících entit (musí skončit okamžitě, nesmí provést neomezený full scan).

8. **Odstranění neefektivních stringových operací v podmínkách:**
   - Prověř dotazy obsahující `SUBSTR()`, `LOWER()`, `INSTR()`, `LIKE '%...%'` aplikované na milionech řádků.
   - Odhal situace, kde by funkcionální index, FTS5 fulltextová tabulka nebo přesunutí filtrace do paměti po prvotním indexovém ořezu ušetřilo sekundy výpočetního času CPU.

9. **Nadbytečný přenos dat a deserializace (Over-fetching):**
   - Prověř zbytečné `SELECT *` u tabulek s velkými textovými či JSON poli.
   - Zkontroluj režii serializace výsledků do JSONu při velkých dávkách (např. 50 000 záznamů v jednom SSE chunku).

---

#### POŽADOVANÝ FORMÁT VÝSTUPU:

### 1. Rychlé shrnutí stavu (Executive Summary)
- Celková známka výkonnosti datových dotazů (**Vynikající / Akceptovatelná / Kritická úzká hrdla**).
- Shrnutí celkového potenciálu zrychlení (např. *„Zkrácení latence klíčových vyhledávání z 5,1 s na 1,8 s (-65 %)"*).
- TOP 3 nejzávažnější úzká hrdla (např. *„Chybějící index pro `ORDER BY` nutí SQLite k `TEMP B-TREE` nad 500k řádky"*, *„Chybějící `mmap_size` způsobuje I/O bottleneck na disku"*).

### 2. Matice profilovaných dotazů a naměřených latencí
| ID | Operace / Endpoint | Soubor a řádek | Původní čas (Baseline) | Stav prováděcího plánu | Identifikovaný bottleneck |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Q-01** | Hledání klíčového slova | `db.py:240` | 5 140 ms | `USE TEMP B-TREE FOR ORDER BY` | Chybí index na čas, SQLite třídí v paměti |
| **Q-02** | Statistiky kanálu | `stats.py:535` | 1 920 ms | `SEARCH USING INDEX (channel, time)` | Dva separátní GROUP BY nad 500k řádky |

### 3. Detailní rozbor nálezů a optimalizační návrhy
U každého identifikovaného dotazu:
- **Kód dotazu a jeho prováděcí plán (`EXPLAIN QUERY PLAN`)**
- **Konkrétní příčina zpomalení:** (např. filesort, full scan, neoptimální spojení, zbytečná konverze řetězců)
- **Navrhované řešení:** (úprava indexu, přeuspořádání klauzulí, Python in-memory sort, zavedení streamovaných řezů)
- **Ověřené / očekávané zrychlení:** před vs. po (např. `690 ms -> 355 ms`)

### 4. Rychlé opravy (Quick Wins)
- Změny s minimálním rizikem regrese proveditelné do 15 minut (např. přidání `PRAGMA mmap_size`, odstranění zbytečného `ORDER BY`, přidání krycího sloupce).

### 5. Doporučené dávky oprav (Batches)
- **Dávka 1: Indexace a prováděcí plány** (eliminace `TEMP B-TREE` a full-scanů)
- **Dávka 2: Streaming, paralelní řezy a plynulost ukazatele průběhu**
- **Dávka 3: Paměťová konfigurace DB enginu a connection poolu**

### 6. Finální ověřovací benchmark a srovnání časů (Před vs. Po) — POVINNÉ
Po schválení a implementaci optimalizací agent **VŽDY spustí nový srovnávací benchmark**, exaktně přeměří latence dotazů (alespoň 20–40 opakovaných měření pro výpočet průměru i 95. percentilu) a na konci předloží přehlednou srovnávací tabulku před vs. po:

| Operace / Dotaz | Původní čas (Avg / P95) | Optimalizovaný čas (Avg / P95) | Zrychlení Avg (%) | Zrychlení P95 (%) | Doložený stav (Prováděcí plán) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Q-01** | 5 140 ms / 6 200 ms | 1 120 ms / 1 450 ms | **-78,2 %** | **-76,6 %** | `SEARCH USING INDEX` (TEMP B-TREE eliminován) |

> 🔴 **Pravidlo verifikace (Evidence before assertions):** Žádná optimalizace nesmí být považována za dokončenou bez reálného spuštění nového testu/benchmarku a doložení exaktního rozdílu naměřených časů před a po úpravě.

---

Po vygenerování prvotního auditního reportu se zastav a počkej na schválení konkrétních optimalizací. Neupravuj kód bez potvrzení. Po schválení a realizaci úprav vždy povinně proveď krok 6 (nové srovnávací měření a zápis rozdílu časů).

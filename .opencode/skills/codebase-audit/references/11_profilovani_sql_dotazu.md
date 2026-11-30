# 11 — SQL profilování a optimalizace (READ-ONLY)

## Cíl

Zmapovat databázové operace a prověřit plány, indexace, datové volumen, latenci prvního/celého výsledku a streamování podle konkrétního engine. Statický kandidát není plán a plán není měření reálné latence. Bez schváleného prostředí/fixture nespouštěj profil ani cílový kód.

## Předpoklady

Zjisti engine+verzi, ORM/driver, dotazy, bind parametry, triggery/functions a connection target. Při absenci DB označ `N/A`, při absenci přístupu nebo reprezentativního fixture `NOT VERIFIABLE FROM REPOSITORY`. Produkční data nekopíruj ani neloguj; použij syntetická/anonymizovaná autorizovaná data bez ukládání citlivých bind/result hodnot. READ-ONLY znamená i zákaz příkazů se skrytým nebo externím efektem.

Uveď `observed`, `measured`, `calculated`, `inferred`, `settings/policy`, `NOT VERIFIABLE FROM REPOSITORY`. Nevyžaduj vždy naměřené ms; bez běhu uveď **not measured** a výsledek optimalizace neprohlašuj za ověřený. Plán a rychlost jsou závislé na engine/config/execution stavu, ne univerzálním slibu.

## Výchozí povolené operace

Pouze zdrojově identifikovaný a důvodně bezpečný SELECT lze zkontrolovat v **read-only připojení ke schválenému read-only, disposable, non-production fixture**:

- PostgreSQL **`EXPLAIN`** bez analyze, pokud je dotaz a použité funkce/planner behavior ověřený bez nepovolených efektů;
- SQLite **`EXPLAIN QUERY PLAN`**, nikoli automatické nahrazení syntaxí jiného engine;
- metadata či read-only query verze `PRAGMA query_only;`, `PRAGMA journal_mode;`, `PRAGMA mmap_size;`, `PRAGMA cache_size;`, `PRAGMA temp_store;` a `PRAGMA synchronous;`.

PostgreSQL read-only transaction je omezená na daný engine/connection. `PRAGMA query_only = ON` omezuje SQLite connection, není to univerzální cross-engine ochrana ani prostředek k odvolání externích efektů. Definici funkce, network volání nebo OS side-effect povožuj za neověřené a vykonání neautorizuj. Neznámá operace ani DML zabalené v transakci/savepointu se nestávají bezpečnými tímto zápisem.

## Operace mimo read-only audit

**EXPLAIN ANALYZE u PostgreSQL/MySQL spouští příkaz.** DML může změnit data a SELECT může volat funkce s DB/external vedlejšími efekty. SQLite nemá tentýž příkazový kontrakt. Nepovažuj transakci/savepoint za způsob, jak odvolat odeslaný e-mail, síťový call nebo jiný externí efekt.

Skutečné vykonání vyžaduje **samostatného schválení**, disposable non-produkční target a ověřenou neškodnost příkazu i volaných funkcí. Neprováděj takovou operaci automaticky pro splnění číselného reportu.

`PRAGMA journal_mode = WAL`, `PRAGMA synchronous = NORMAL`, změny `mmap_size`, `cache_size` nebo `temp_store` jsou setters/state changes, až odděleně schválený experiment. WAL dovoluje čtenáře vedle jedného writeru, ne obecně nekonečné threads. `synchronous=NORMAL` ve WAL změňuje power-loss **durability** tradeoff. `mmap_size` nemá univerzální minimum, velká cache temp v RAM může zvýšit memory pressure/**OOM**. Měř vliv na konkrétní data/OS a zachovej zálohu/plán rollbacku dle schváleného provozu.

## Oblasti auditu

1. **Catalog a matice relevance:** SQL/ORM/raw calls podle search/statistics/detail/export jobs operation; lazy queries/iterators, bindy bez hodnot secretů, result contract a query count phases.
2. **Plán/index/sort:** SEC scans/TEMP B-TREE/spills podle datasetu, leftmost prefix, filtrování/kardinálita, composite/covering/partial index a index-only scan. Plánovaný scan je kandidát do doložení workloadu ne automaticky kritiká chyba. Index nové write/lock latency vyžaduje skutečný operational measurement.
3. **Řazení v DB vs. aplikaci:** nemigruj `ORDER BY` do Pythonu automaticky. U `LIMIT`, keyset/page streamingu a **collation** by došlo ke změně result top-N nebo další page. Proveď result/value/order/error contract ekvivalenci před speed testem.
4. **Streamování a progress:** time-slice/prefetch potřebuje stable keyset/**snapshot**/merge ordering, stejnou collation a absence duplicates/omissions při concurrent inserts/deletes. Progress je monotónní vzhledem k vyhlášené estimated/completed práci; **nemusí být lineární** s různě velkými partition a skok 15→52 není automaticky chyba. Nula výsledků nesmí zastavit terminál phase/progress signal.
5. **String/search:** `LOWER/SUBSTR/INSTR/LIKE '%…%'` mohou bránit běžnému B-tree seek, ale **trigram**, FTS5, jiný engine index nebo functional index mohou fungovat. Ověř engine plan, collation, stop words, selectivity a authorization před přidáním FTS.
6. **Dataset/tail:** largest tenant/high frequency/low selectivity i absence data v synthetic representative fixture. Definuj **missing-data deadline:** povolenou latency/timeout budget; požadavek „neexistující data musí skončit okamžitě bez scanu“ není obecný technický kriterium.
7. **Connection a overhead:** chyby connection poolů, opakované připojení v cyklu/transaction lifetime, locks, result transfer/deserializace velkých JSON/text/SSE dávek. Embedded/DuckDB concurrency měř dle workloadu; nepřeváděj jeden pattern do PostgreSQL/LRU cache plan.
8. **SLO a measurement design:** workload/**SLO**, distribuce datasetu, environment, cache **warm** versus **cold**, **sample size**, variance, interleaving/baseline candidate a bounds timeout/retry. P95/P99/worst case jsou různé pojmy; P99 není maximum/worst case a malý počet opakování neposkytuje robustní P99. Reportuj percentile jen při dostatečném reprezentativním vzorku a vysvětli nejistotu.

## Struktura reportu

1. Prostředí/data/evidence coverage; nedostupné plány, log/measurement absence a explicitní unknowns, ne vymyšlená celková známka či % zrychlení.
2. Matici dotazů: `Q-XX`, source, operation, engine, plan (pokud naměřen), latency `not measured` při source-only, evidence druh, workload/srovnání. **Neplň fiktivní výsledky před/po.**
3. Hypotézu řešení/invariants: index/migration/lock/cost, data/time/cursor/collation/selection, exact rows/values/error semantics a guaranteed ordering před/po. Kandidátní query rewrite není ekvivalentní automaticky.
4. Schválený ověřovací design: alespoň relevantní funkční regresní + benchmark s baseline/current stejným fixture, order reversal/interleaving, cache a warm/nonwarm opakováním, median a vybraný percentile dle SLO/sample. Sleduj i DB writes/side effects/triggers/guarantees, ne pouze trvání zpracování v aplikaci.
5. Dávky: first proof of contract, read-only/plan verification na povoleném fixture, teprve potom index migration/query rewrite pro další schválení. Migration/krycí index není automaticky bezpečný 15min quick win; uváděj estimate a rollback/lock verification.

Po reportu se zastav pro samostatné schválení. Když nelze bezpečně změřit, uváděj omezení, ne simulovaná data a čísla.

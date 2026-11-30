### ÚLOHA: Kompletní audit databáze a datové vrstvy aplikace (READ-ONLY)

Tvým cílem je prověřit databázovou a datovou vrstvu — schéma, dotazy, transakce, migrace, zálohování, integritu dat, NoSQL úložiště, cache a fronty zpráv — a odhalit vše, co ohrožuje dostupnost, konzistenci nebo výkon dat.

DB engine (PostgreSQL, MySQL, SQLite, MongoDB, Redis atd.), ORM/query builder, migrační strategii i worker infrastrukturu si zjisti sám z repozitáře (DB moduly, migrační skripty, seed skripty, DB access layer, queue handlery).

---

#### ⛔ STRIKTNÍ PRAVIDLA AUDITU:
1. **REŽIM POUZE PRO ČTENÍ (READ-ONLY):** Za žádných okolností nevytvářej, nemaž, needituj ani nespouštěj zápisové operace do databáze ani repozitáře. Ani „jen ověřovací" INSERT/UPDATE/DELETE.
2. **ŽÁDNÉ MIGRACE / INDEXY BEZ POTVRZENÍ:** Žádná změna schématu ani přidání indexu nesmí být provedena bez mého výslovného souhlasu.
3. **PRODUKČNÍ DATA:** Pokud audit přistupuje k reálným datům, nesmí být kopírována, exportována ani logována.
4. **KONEC ÚLOHY:** Tvůj výstup končí předložením strukturovaného reportu a čekáním na instrukce.

---

#### ROZSAH ANALÝZY:
Projdi databázové schéma, všechny dotazy v kódu, DB konfiguraci, migrační skripty, seed skripty, caching a logiku zpráv z pohledu těchto oblastí:

1. **Schéma a modelování (SQL):**
   - Správné datové typy, NULL/NOT NULL, DEFAULT hodnoty, unique constraints, absence nebo nadbytek PK/FK.
2. **Integrita dat:**
   - Foreign keys (existují a jsou vynuceny?), ON DELETE/UPDATE akce, check constraints, triggery.
3. **Dotazy a optimalizace SQL:**
   - N+1 dotazy a DB volání v cyklech, chybějící `WHERE` v `UPDATE`/`DELETE` (ovlivní celou tabulku), `SELECT *` (over-fetching velkých textů/JSONů), absence indexů na JOIN/WHERE/ORDER BY sloupcích.
   - **Bypass read-modelu / agregací:** Pokud aplikace používá denormalizované tabulky, materializované pohledy či agregace pro rychlé čtení, prověř, zda existují cesty/filtry v UI (např. chybějící parametr, kombinace filtrů), které tuto vrstvu tiše obcházejí a vynucují skenování surových transakčních dat.
   - **Partition / Category looping:** Prověř, zda aplikační kód nerozděluje dotazy v cyklu/threadech podle kategorií/entit/kanálů, když by bylo řádově efektivnější nechat vyhodnocení na jednom konsolidovaném dotazu databáze.
   - Neefektivní `LIKE '%…%'` a regexy (vynucený full table scan), pomalé korelované subdotazy, zbytečné či neefektivní CTE (Common Table Expressions) a náročné window funkce.
   - Neoptimalizované agregace (`GROUP BY` / `HAVING`), implicitní přetypování a volání funkcí na indexovaných sloupcích v podmínkách (např. `WHERE LOWER(email) = ...`, které zneplatní běžný B-Tree index bez existence funkcionálního indexu; alokace stringů v paměti při volání string funkcí pro miliony řádků).
4. **Transakce a concurrency:**
   - Multi-step zápisy bez transakcí, race conditions (read → modify → write bez zámku), dlouhotrvající transakce (connection/lock exhaustion), riziko deadlocků, atomické operace.
5. **Migrace:**
   - Konzistentní migrační historie (sériové číslování, žádné skoky), migrace idempotentní (bezpečné spustit dvakrát?), zpětná kompatibilita, validační krok po migraci.
6. **Zálohování a obnova:**
   - Je zálohování implementováno a automatizováno? Bylo testováno skutečné obnovení? Validace záloh (korupce)? Kde jsou zálohy uloženy (stejný disk = žádná záloha)?
7. **Výkon, indexační strategie a škálování:**
   - Pokročilá indexace: chybějící/duplicitní/nepoužívané indexy, správné pořadí sloupců ve složených (composite) indexech (leftmost prefix pravidlo), částečné indexy (partial/filtered indexes pro řídké stavy), krycí indexy (covering indexes / `INCLUDE` pro index-only scans), specializované indexy (GIN/GiST pro JSONB/pole/full-text; SQLite FTS5 s trigram/unicode61 pro substringové i celoslovní fulltexty).
   - Analýza prováděcích plánů: query execution plány (`EXPLAIN` / `EXPLAIN ANALYZE`) u kritických dotazů, odhalení sequential scanů na velkých tabulkách, špatné odhady kardinality (potřeba `ANALYZE` statistik).
   - Paginace a Time-window streaming: neefektivní `OFFSET`/`LIMIT` na velkých sadách dat vs. cursor-based / keyset pagination; u časových řad postupné vyhledávání od nejnovějších dat s možností early-exit nebo streamování namísto čekání na celou historii.
   - Škálování a správa spojení: dimenzování connection poolu (riziko connection starvation/exhaustion), partitioning (dělení obřích tabulek), strategie pro růst a archivaci historických dat.
   - **Specifika Embedded DB (SQLite/DuckDB):** Prověř, zda konkurence čtecích vláken (ThreadPool) nezpůsobuje degradaci a I/O thrashing na úrovni souborového systému (paradox, kdy více vláken běží pomaleji než 1 konsolidovaný dotaz). Ověř thread-local reuse spojení místo otevírání nového spojení v cyklech a nastavení WAL režimu, mmap a cache_size.
8. **Bezpečnost dat:**
   - Citlivé sloupce (hesla, tokeny) — hashování/správné uložení? PII — přístup omezený? Úniky v logách nebo error odpovědích?
9. **Seed a testovací data:**
   - Seed data konzistentní s produkčními daty, testy používají izolované DB, žádná test data neproniknou do produkce.
10. **NoSQL a Document Stores (MongoDB, DynamoDB, Firestore):**
    - Absence schématové validace na úrovni DB/aplikace, nebezpečné JSON dotazy (NoSQL Injection přes objekty `$gt`, `$ne`, `$where`), neindexované dotazy v polích a subdokumentech, riziko překročení limitu velikosti dokumentu (např. 16 MB u MongoDB).
11. **Caching vrstva (Redis, Memcached):**
    - Chybějící TTL (hrozba nekonečného růstu paměti a OOM pádu), Cache Invalidation strategie (jak se aktualizuje cache při změně v DB?), Cache Stampede (dog-piling efekt při expiraci klíče pod vysokou zátěží), nebezpečná deserializace (např. ukládání surového Python `pickle` objektu do Redisu).
12. **Fronty zpráv a Background Workery (RabbitMQ, Kafka, Celery, BullMQ):**
    - Zajištění idempotence konzumenta (co nastane, když je stejná zpráva doručena opakovaně?), Poison Pill zprávy (zpráva shazující worker, která se nekonečně vrací do fronty), nastavení Dead Letter Queue (DLQ), správné ošetření výpadku spojení a backpressure.

---

#### POŽADOVANÝ FORMÁT VÝSTUPU:

### 1. Rychlé shrnutí stavu
- Celkové hodnocení databázové vrstvy (škála: **kritická rizika ztráty dat / vážné nedostatky / zdravá DB vrstva**).
- TOP 3–5 rizik (např. „žádné zálohy", „transakce bez atomicity", „chybějící TTL u cache", „nekonečná smyčka ve frontě zpráv").

### 2. Matice nálezů
U každého nálezu uveď:
- **ID:** DB-XX
- **Soubor / Oblast:** `soubor:řádek` nebo název DB objektu (tabulka, index, dotaz, queue)
- **Kategorie:** (Schéma / Integrita / Dotazy / Transakce / Migrace / Zálohy / Výkon / Bezpečnost / NoSQL / Cache / Fronty)
- **Závažnost:** kritická (hrozí ztráta/korupce dat) / vysoká / střední / nízká
- **Popis + konkrétní ukázka (dotaz, část schématu, kód)**
- **Dopad:** co přesně hrozí
- **Navrhovaná oprava:** krátce, bez implementace

### 3. Rychlé opravy (quick wins)
- Nálezy, kde oprava < 15 minut a dopad výrazný.

### 4. Doporučené dávky oprav
- Logické celky, každý samostatně schvalovatelný. U každé dávky: riziko regrese a riziko ztráty dat.

### 5. Provozní checklist
- Co monitorovat (velikost DB, paměť Redisu, velikost front zpráv, pomalé dotazy, pády workerů), jak často zálohovat, jak ověřit integritu po incidentu.

---
Po vygenerování reportu se zastav a počkej, až ti jednotlivé dávky schválím. Neimplementuj nic.

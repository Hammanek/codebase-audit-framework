# 02 — Audit databáze a datové vrstvy (READ-ONLY)

## Cíl

Posoudit integritu, konzistenci, dostupnost, bezpečnost, obnovitelnost a výkon datové vrstvy podle skutečně přítomných SQL/NoSQL/cache/queue technologií.

## Předpoklady

Identifikuj engine, ORM/driver, migrace, seed execution, transakční hranice, connection pool a worker infrastrukturu. `N/A` znamená odůvodněnou absenci subsystému; nevytvářej nález o chybějící databázi u projektu, který ji nemá. **READ-ONLY** znamená žádný INSERT/UPDATE/DELETE/DDL, seed, migraci, setter PRAGMA ani externí efekt. Nové spojení nemá být považováno za bezpečné jen pro jiný port nebo název schématu.

Každý nález má `observed`, `measured`, `calculated`, `inferred`, `settings/policy` či `NOT VERIFIABLE FROM REPOSITORY`. Statická absence runtime plánu není důkazem času; bez oprávněného fixture použij `not measured`. Produkční data/exporty se nekopírují ani nelogují. Podrobný SQL mechanismus je v [11_profilovani_sql_dotazu.md](11_profilovani_sql_dotazu.md).

## Oblasti auditu

1. **Schéma a integrita:** typy, NULL/DEFAULT, PK/FK, unikátní a check constraints, ON DELETE/UPDATE, trigger invarianty, enforcement FK připojení i oprávnění.
2. **Dotazy a request access:** N+1/batch hranice, chybějící WHERE u update/delete, over-fetch velkých polí, neutrální SELECT jako potenciální datum nebo automatická katastrofa, JOIN/agregace/CTE i bypass read-modelu.
3. **Indexace a výkon:** existence/benefit/duplicita indexů vůči workloadu, leftmost prefix, partial/filtered/covering indexy, GIN/GiST/FTS5/trigram podle enginu. `LIKE '%…%'` **často znemožní obyčejný B-tree seek**, ale specializovaný trigram nebo jiný engine index může pomoci; ověř plán, ne automatickou vuln.
4. **Transakce a concurrency:** read-modify-write, atomicita více kroků, retry, deadlocks, lock duration, pool exhaustion, queue atomicity, idempotent consumer at-least-once doručení a DLQ/poison messages.
5. **Migrace:** kontroluj **tool-specific** historii, **duplicate revisions**, **divergent history**, rozchod applied/schema a kompatibilitu. Timestamp názvy a Alembic revision ID nemají být přečíslovány pro iluzi gap-free čísel; nepožaduj opakovatelnost/idempotenci, pokud framework garantuje záznam v patch historii jiným mechanismem. Ověř clean install a **upgrades** z reprezentativních předchozích stavů na povoleném disposable fixture. Down migrace a znovuspouštění jen tam, kde nástroj kontrakt podporuje; applied historii nepřepisuj kvůli mezerám.
6. **Zálohy a obnova:** nezávislá kopie mimo zdroj, kontrola integritu, retenční a access ochrana, obnovená konzistence, obnovení cizího sistému a RPO/RTO. **same-disk copy** chrání proti některým logickým chybám, ne proti ztrátě disku/hostu/ransomware. **independent** copy a kontrolovaný **restore** test jsou operace až se samostatným schválením.
7. **SQL/embedded I/O:** prováděcí plány podle enginu, temp B-tree/spills, paginace s deterministickým klíčem, safe snapshot/cursor a přenos dat. U SQLite kontroluj dotazy `PRAGMA journal_mode;`, `PRAGMA mmap_size;`, `PRAGMA cache_size;`, `PRAGMA temp_store;`, `PRAGMA synchronous;` v návaznosti 11, nikoli přiřazení jako read-only důkaz. Thread-local spojení nemění souběžnost jednoho connection/transaction.
8. **Cache a NoSQL:** TTL, memory budget/OOM, invalidace, stampede/backpressure, nebezpečná deserializace, schema validace dokumentů, operátor injection a indexace subdokumentů. Použitelná oblast záleží na skutečném engine.
9. **Bezpečnost a seed:** heslo/token/PII v datech, logu a api chybách; testovací seed izolovaná identita, nedůvěryhodné strukturované payloady až bezpečný test harness. Produkční konzistence seed dat není kódové tvrzení bez důkazu.

## Struktura reportu

- Scope matice subsystem vs. `N/A`, nepřístupné DB důkazy a explicitní hranice měření.
- `DB-XX`, source `soubor:řádek` či DB objekt/metrika, typové scénáře, závažnost/dopad a rozdíl risk vs. measured latency.
- Navrhované funkce/index migrace, lock/storagetradeoff, rollforward/rollback argumenty a verification s odhadovaným (`estimate`) časem/dopadem.
- Dávky s datovým rizikem a provozní checklist monitoring/backpressure/backups/restore; neprovedená obnova není označena jako funkční.

Po reportu čekej na samostatné datové operace a implementaci schválených dávek. Nedeklaruj nulový počet dotazů za zdravou databázi.

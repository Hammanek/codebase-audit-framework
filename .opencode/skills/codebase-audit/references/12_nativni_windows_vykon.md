# 12 — Volitelný Windows/native filesystem profiling (READ-ONLY)

## Cíl

Použij pouze pro backend, desktop či Windows/native operaci se souborovým systémem, procesy, Shell/cleanup nebo systémovým nástrojem. Tato reference **nenahrazuje ani nezmenšuje rozsah obecné 04**; doplňuje ji o celkovou pipeline, bezpečnostní fresh gates a auditu výsledku, nikoli o univerzální počet workerů.

Referenční mechanismus vychází ze samostatně ověřeného rozšíření **performance-profiling 1.1.2 / backend-windows.md**. Není to schválení k úpravě W11 Deep Cleaner ani měření reálného Temp/Recycle Bin. Pro projekt bez této plochy označ `N/A`.

## Předpoklady

Audit je READ-ONLY ve zvoleném projektu. Neprováděj delete/move/Shell recycle, DISM, process enumeraci/profiling nebo benchmark reálných uživatelských Temp/browser/system složek bez nového explicitního schválení a izolovaného fixture/fake adaptéru. Read-only proces spouštěj jenom s oprávněním. `N/A` u neexistujících kategorií napovídá rozsah, ne nutnost profilovat všechny.

Označ `observed`, `measured`, `calculated`, `inferred`, externí `settings/policy`, `NOT VERIFIABLE FROM REPOSITORY`; bez fixture/baseline uveď `not measured`. Předej operation scope, target type/mode, ownership locks a jasné rozlišení identity/error/cancel invariants. Na W11 konkrétně mapuj permanent files, generic strict directories, Temp/custom walkers, Shell recycle a exclusive DISM odděleně.

## Oblasti auditu

### 1. operation-stage/invariant map

Nejprve pro každou kategorii/populaci cesty:

| Stage | Změř/dokaž |
| :--- | :--- |
| Preview/capture | items, bytes/read/full snapshot, tree walks, held locks/identity, metadata auditu |
| Execute/global preflight | nová kontrola celé selection, ordering, first failure před mutací |
| Scheduler/prefetch | accepted roots, bounded groups, queue/active/max workers, overlap/duplicate roots |
| Per-item preparation | fresh stat, canonical/ancestor/reparse checks, required process enumeration a identita |
| Final mutation authorization | svěží obsah/content-file identita a kontrola ancestor spojená na jednu konkrétní mutaci |
| Mutation | calls/bytes/walks, Shell cesty/call, parallel/exclusive cesty |
| Reconciliation | per-path post-state/remaining bytes, pending/partial/locked/cancel classifications |

Stejný helper nebo podobný tree walk nedokazuje redundantnost. Capture, whole-selection preflight a fresh final authorization mají odlišné bezpečnostní role. Capture evidence nesmí nahradit čerstvý mutation gate.

### 2. Konkrétní místa u W11 cleanup operace

- U **permanent ordinary-file capture** spočítej **full content reads** (a SHA bytes během capture). Dvě kompletní čtení přímo ve stejné capture větvi jsou kandidát na sdílení jednoho úplného evidence objektu na požadované úrovni. Zachovej ověřenou canonical identitu a následnou fresh identity kontrolu před mutací; toto není důvod k jejímu odstranění.
- U generic strict directories rozliš chráněné potomky, volatility/disappearance, canonical reparse/ancestor a remaining-size audit. Nespojuj několik `stat`/reparse/tree walks podle jejich podobného názvu. U Temp hlídej lexical path shortcuts jako nedostatečnou náhradu canonical identity.
- Sekvenční nezávislé read-only evidence (sizing/path capture/global preflight) porovnej s omezeným 1/2/4… worker kandidátem až podle měření. Stejná **final mutation authorization** zůstane pro každý vybraný cíl čerstvá. Nezačni maximálním číslem: „16 workers“ není konstanta rychlosti ke každému disku/cíli.
- U Shell recycle zaznamenej počet Shell calls a zda má adapter multi-path variantu. Sleduj per-path identity/přesun/result; náročný Shell call není nutně největší časem pokud dominuje capture/hash nebo lock contention.
- DISM a ostatní exclusive/non-cancellable systémové procesy zůstanou serial/exclusive; merge/parallelismus nesmí dovolit zároveň mutace se stejným zdrojem nebo obejít power/OS safety.

### 3. Instrumentace před optimalizací

Zaznamenávej bajty a full SHA reads, stat/lstat/reparse calls, ancestor components walked, exact tree counts, fresh process enumerations, Shell calls + paths per call, locks a queue time/in-flight bytes. Profil (`cProfile` pro Python, ETW/pprof či příslušný platform profiler) je orientace; nízkorozpočtové reálné counters rozhodují místo. Jsou potřeba k identifikaci skutečného úzkého místa, ne screenshot GUI jako důkaz dokončení.

Neruš ownership lock kolem dlouhého capture I/O bez náhrady rezervace zachovávající identitu objektu. Fresh required process missing (`None`) fail-closed; žádná job-global cache pozorovaných process pid/assert pro již kratší výkon podle reportu. Existující UI heartbeat/root counter není začátek ani dokončení práce v rootu.

### 4. Deterministické experimenty a read-only bounded concurrency

- Nejprve porovnej benign single content evidence proti duplicitní capture; test identity/bytes/failure/file recreate, ne jen selektivní steady benign.
- Kandidátní workers dostaňte původní input index, vlastní error precedence a indexové slots. Výsledky read-only workers po cancel/drain nepovažuj automaticky za přijatý aktuální snapshot; čas pořízení a zpracování je součást důkazu. Samotná mutace začne až po dokončení a join všech started workers.
- Při chybě/cancel už nerozesílej novou skupinu; zkus cancel pending, **drain**/join started. Record submitted/started/drained/CANCELLED_PENDING/OBSERVED_DRAINED/NOT_SUBMITTED. `Future.cancel() == True` neznamená vykonaná práce, `False` nebo potvrzený běh nesmí být „unattempted“. Ordered post-join reduction dodrží precedence předchozího input erroru, ne první exception podle času.
- Parallelism na delete nebo per-item recycled sloty nezaváděj jako extrapolace read-only rychlosti. Safe traversal/mutation fresh reparse identity+ancestor a typical locked/missing/recreated/replaced testy musí zůstat.

### 5. Fixtures, Shell/batch a exact accounting

Připrav ekvivalentní disposable fixtures s many small/few big files, batch hranicemi, deep/broad trees, locked/missing/replaced/reparse targets. Benchmark nikdy proti reálnému Temp, reálnému Recycle Bin, WinSxS nebo cizí aplikaci. **Fake** Shell adapter ovládá success, partial moved, aggregate exception a blocked calls; dokazuje scheduling/accounting, nikoli skutečnou Shell nebo disk propustnost. **warm** opakování není **cold** důkaz; udej cache a order reversal/interleaving, variance, environment.

- Batch success, global exception text nebo počet submitted cest nedokazuje vlastní stav každé položky. Proveď explicitní **per-path reconciliation** ze svěží post-state/remaining-size, root set identity a completed/pending/failed/partial records.
- Při nejasném/partial batch neslepo opakuj global call ani nepřepínej defaultně permanent fallback. Submitted se vrátí s vyznačením výsledku, stav disku a zamčení je vysvětlen, cancellation abort audit nesmí lhát done count.
- `kept set` a dedup implementuj podle prvního výskytu/původních objektů, až s confirmed memory/runtime scenario; nezraň unikátní path identity ani přeskoč protected targets.

## Struktura reportu

- Kategorie/mode, pipeline map a scopes of scopes; naměřené/observed call counts, stages bytes+cache+lock details vs. source-only hypothesis a unknown measurement.
- `PERF-WIN-XX`, source `soubor:řádek`, phase, evidence kind, fixture isolation a failure model. Zvlášť fresh required identity no-follow/reparse/process guard, které nejsou redundantním kandidátem.
- Kandidátní experiment s exact per-path/mutation gate, selection cancellation audit, equivalent batch results, volume/in-flight bound, owner-exclusive behavior a bounded retry/timeout. Mezi „I/O reduced“ a „actual faster“ rozliš předpoklady a měření.
- Before/current: fixture category/count/bytes, selected workers (samé optimized algoritmy), vars/cache controls, elapsed+phase/CPU/memory/tail, passed result-equivalence a specific mutate-boundary tests. Udej limitace fake/fixture **warm** vs. actual cold impact.
- Prioritní dávka obvykle obsahuje omezený read-only experiment; kandidát na sloučení duplicitních benign capture vyžaduje samostatný důkaz ekvivalence. Širší filesystem rewrite nebo nebezpečný parallel write vyžaduje nové schválení. Effort/expected impact je odhad, ne garance.

Report předej a čekej. Nespouštěj W11 optimalizace, real cleanup nebo DISM touto instrukcí a neslíb přesný percent improvement bez ověření celého operation contractu.

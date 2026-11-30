# 04 — Audit výkonu aplikace (READ-ONLY)

## Cíl

Najít a ověřit mechanismus plýtvání výkonem v celém operation pipeline. Oddělit statické indikace od měřeného bottlenecku a porovnat kandidátní změnu se zachovanou korektností, nikoli jen hledat pomalé řádky.

## Předpoklady

Zmapuj stack, operation/fází, hot paths, datové objemy a workload podle repozitáře či existujících reportů. Neodvozuj skutečné zařízení, zátěž nebo frustraci uživatelů jen z kódu. Nepřítomnou distribuci/zátěž označ `N/A` či `NOT VERIFIABLE FROM REPOSITORY`. **READ-ONLY**: žádná optimalizace, aktivní load test, čištění nebo reálná produkční měření bez samostatného schválení a izolovaného fixture.

Každý závěr označ `observed`, `measured`, `calculated`, `inferred`, `settings/policy`, `NOT VERIFIABLE FROM REPOSITORY`; nezměřené časy/pokrytí jsou `not measured`. U `measured` povinně fixture, prostředí, metoda, baseline, variance a warm/cold podmínky. Bez telemetrie/uživatelského výzkumu používej **potential user impact**, ne pozorovanou frustraci. Quick win má být `estimate` plus verification/regression risk, ne garantovaná práce.

## Oblasti auditu

1. **Backend/pipeline:** fáze capture/preflight/prep/mutation/reconciliation podle typů, N+1, call/byte counters, synchronní I/O, serializace, pool/lock/queue, over-fetching, opakované výpočty a evidence plnění. Neidentifikuj dvě stejná volání jako redundantní, pokud mají jinou fresh safety roli.
2. **Databáze:** index/workload shoda, neomezené dotazy, paginace, temp sort, connection/lock time, query-count scaling a velikosti datasetů. Koordinuj s 11, nespouštěj implicitně `EXPLAIN ANALYZE`.
3. **API/network/cache:** payload velikost, alternativní representation, komprese/HTTP cache s ohledem na data sensitivity, TTL/invalidace/stampede a multiplex/spojení. Přidaná cache není defaultně vhodná pro každou odpověď.
4. **Bundle/loading:** JS/CSS rozpočet, nepoužívané dependencies dle skutečného build výstupu, code splitting jen pro doložený zbytečný eager payload, fonty a critical path. Jiný bundler size není automaticky LCP dopad.
5. **Rendering/UI:** DOM/layout/style invalidace, listeners/intervals/leaks, re-rendered context, event handler práce. Měř konkrétní user flow, nikoli předpoklad, že každý `debounce/throttle` zrychlí UI.
6. **Obrázky/fonty/media:** pravděpodobný **LCP** obrázek nech eager a objevitelný; `loading="lazy"` spíše pro **below-the-fold**. Ověř **intrinsic dimensions** proti CLS a bytes/AVIF/WebP výměnu proti skutečné kvalitě/potřebě; SVG nebo optimalizovaný asset není automaticky chyba. Responzivní `srcset/sizes` a cache policy relevantně k workloadu.
7. **PWA/offline:** service-worker cache/update fallback, citlivá data, storage quota a edge/offline správnost rychlosti „cache-first“ za cenu zastaralosti.
8. **Škálování:** operace růstem dat, paralelismus vs. overhead, memory a queue budget, tail degradace, počáteční výsledek proti celkovému dokončení. U filesystem/native Windows workflow načti [12_nativni_windows_vykon.md](12_nativni_windows_vykon.md) až po ověření relevance; nenařizuj univerzální thread count ani destruktivní měření.

## Struktura reportu

- Scope, workload a maps fází; TOP nálezy zdůvodněné mechanismem a doloženým pokrytím, ne „uživatel reálně pozná“ bez dat.
- `PERF-XX`: source `soubor:řádek`, operation phase, evidence kind, measurements/baseline vs. inference, byte/call/memory metrics, očekávaný (`calculated`/`inferred`) dopad a limity.
- Kandidátní experiment, zachované functional/safety invariants, fixture, impact/effort `estimate` s regression risk. Nezaokrouhluj jeden warm run na univerzální P95/P99 nebo % zrychlení.
- Metriky po schválené změně: correctness, phase/end-to-end, throughput/latency, variance, tail a bezpečná accounting. Změřené kladné vylepšení uveď s týmž kontextem jako baseline.

Na závěr auditu předej report, uveď nespustěná měření a počkej na schválení konkrétního experimentu/optimalizace.

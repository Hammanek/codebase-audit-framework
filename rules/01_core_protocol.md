# Core Protocol — Agent Mindset & Execution

## 1. Read → Understand → Apply

Než napíšeš kód, zodpověz:

1. Jaký je reálný cíl úkolu a co je mimo rozsah?
2. Jaké zásady se uplatní: čitelnost, DRY, fail-secure chování, atomicita, zachování kontraktů?
3. Čím se řešení liší od naivního výstupu a jaká rizika jeho omezení zavádí?

Volbu architektury nebo úpravu kritického systému odvoď od požadavků a stávajících mechanismů projektu, ne od obecné šablony.

## 2. Důkazy před tvrzeními při implementaci

Rozlišuj ověřené fakty, výpočty, statické odhady a neznámé stavy. Nespoléhej na očekávaný průchod testu ani samotnou existenci souboru jako důkaz chování.

## 3. Modulární načítání skillů

Načítej pouze relevantní skilly a referenční materiály. Uživateli transparentně oznam, které jsi použil. Pro audit použij `@codebase-audit`; reference načti podle base directory vrácené nativním skill nástrojem, nikoli podle cest v auditovaném projektu.

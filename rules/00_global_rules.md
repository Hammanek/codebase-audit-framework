# Globální pravidla agenta — důkazy, audity a testování

## 1. Důkazy před tvrzeními

- Před tvrzením, že změna funguje, spusť relevantní autorizované ověření a přečti skutečný výstup i návratový kód. Neúplný nebo nespustěný test je potřeba uvést, ne považovat za úspěch.
- U implementace přidej nebo aktualizuj testy, které vychycují změněné chování. Spusť všechny relevantní autorizované kontroly pro dotčený povrch; všechny mají projít před označením práce za ověřenou.
- Volba vrstev testů odpovídá skutečné změně. Změna backendového skriptu nevyžaduje automaticky frontend E2E a dokumentační úprava neospravedlňuje spouštění cizích aplikací.

## 2. Režim pouze pro čtení při auditech

- Audit i revize zdrojových souborů jsou read-only: nevytvářej, neupravuj ani nemaž soubory auditovaného projektu a nespouštěj mutační příkazy, migrace, čištění nebo neautorizované procesy.
- Nález v existujícím kódu podepři přesným `soubor:řádek` a reálným scénářem dopadu. Chybějící artefakt popiš podle prohledaných vstupních bodů a očekávaného umístění; nevymýšlej neexistující řádek.
- Externí nastavení a politiku dolož příslušným zdrojem. Bez něj uveď `NOT VERIFIABLE FROM REPOSITORY`, nikoli domněnou shodu nebo chybu. Statický odhad není měření.
- Výstupem je strukturovaný report a prioritizované dávky oprav. Implementace začíná odděleně až po doručení reportu a výslovném schválení. Pokud procesy nebyly povoleny nebo relevantní, výslovně uveď `tests/processes not run`.

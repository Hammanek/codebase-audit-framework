# 08 — Audit dokumentace a znalostní báze (READ-ONLY)

## Cíl

Prověřit, zda cílová **role** dokáže bezpečně vykonat svůj **task** s aktuální dokumentací: spustit, rozšiřovat, používat, provozovat nebo obnovit aplikaci. Dokumentace nemá kopírovat celý zdrojový kód ani každý projekt nutit k DB/API/deployment/GDPR příručce.

## Předpoklady

Zjisti typ projektu (app, library, CLI, prototype), uživatele/operátora, publikační/kontrakt povinnosti a existující indexy. Nejprve **applicability matrix**: `N/A` pro neexistující systém, například projekt **without a database** nemá dostat kritičnost za chybějící DB migration runbook. **READ-ONLY**, bez úprav dokumentace před schválením.

Druhy důkazů: `observed`, `measured`, `calculated`, `inferred`, `settings/policy`, `NOT VERIFIABLE FROM REPOSITORY`. Chybný text má `soubor:řádek`. Absenci dolož **searched entry points**, například README + docs index + očekávaná `/docs/deployment.md`, nikoli vymyšleným řádkem neexistujícího souboru. Externí policy knowledge zdroj udej bez tajemství.

## Oblasti auditu

1. **README a onboarding:** účel/scope/stack, requirements, setup, run/dev/test, entry points. Such runbook popisuj podle evidence aktuální konfigurace, ne generickým příkazem který host nepodporuje.
2. **Architektura a rozhodnutí:** modulové hranice, datová/request flow, ADR a tradeoff/proč. Malý projekt může mít popis v README; rozsáhlý diagram není povinnost sama o sobě.
3. **API/publikační kontrakt:** pouze pokud existuje veřejné API/library/CLI; supply/request/response/auth/chyby/verze, function options/side-effects a příklady, které jsou zkontrolovatelné. Interní funkci nedokumentuj uměle jako veřejnou API, pokud není.
4. **Deployment a operace (pokud existují):** legit target prerekvizity, env názvy/defaults bez secret hodnot, release/config order, monitoring, backup, migration a rollback/runbook. Jména skutečných skriptů a cílových Operačních systémů musí odpovídat repozitáři.
5. **Data/lifecycle/model:** existující datová schémata/entity, retention/ownership/PII, queue/dedup/fixtures. NoSQL nemá být přemalován na relační tabulku pro checklist; embedded program nemá nutně diagram distribuované DB.
6. **Bezpečnost, privacy a recovery:** auth hranice a odpovědnost, secret handling link, logová data, legal/policy reference a oprávnění, incident/kontakt. Framework report není legal certification; chybějící GDPR sekce u knihovny bez PII je `N/A`.
7. **Inline a API docs:** veřejné API/komplikované invariants/stavové preconditions/cancellation, podle potřeby. Komentář že inkrementuje číslo je šum; chybějící rozpracování netriviální safety role je konkrétní mezera.
8. **Uživatelské úkoly a releases:** všední/edge i failure path pro end user/support, FAQ/screenshots pokud pomáhají, changelog/release migration podle projektu. Desktop app a developer SDK mají odlišné potřeby.

## Struktura reportu

- Applicability map role/task → expected doc → observed location nebo odůvodněné `N/A`; shrnutí blokujících úkolů nikoli automaticky „žádná dokumentace = kritické“.
- `DOC-XX`: špatný `soubor:řádek`, nebo prohledané vstupní body a očekávané umístění chybějícího obsahu. Kategorie, role/task, důkaz a konkrétní nevykonatelný krok.
- Doplněný text/struktura jako návrh: zodpovědná role, zdrojový odkaz a podmínky/překážky. Effort/dopad označ `estimate` a doprovod konkrétní verification (např. nováček dokáže bezpečně spustit fixture, odkazy existují, příkaz odpovídá aktuální platformě).
- Cílová minimální struktura pro tento typ projektu, dávky s prioritou a zachování platných částí. Nezačínej s kompletní přepis všech Markdown souborů.

Report předej a čekej na schválení. Neprohlašuj dokumentaci úplnou z její existence nebo dokumentačního checklistu.

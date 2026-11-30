# 09 — Audit DevOps, CI/CD a kontejnerizace (READ-ONLY)

## Cíl

Posoudit build/deployment integritu, nejmenší oprávnění, tajemství, supply chain, kontejnery a skutečně vymáhané externí kontroly. Zaměřit se na konkrétní zneužitelnou propagaci cizího kódu, secretu nebo neověřeného bootloaderu do release.

## Předpoklady

Zjisti CI platformu, triggery, build scripts, image/stage inheritance, Compose/Kubernetes/cloud/orchestrator a packaging. Neexistující pipeline/platforma dostane `N/A`. **READ-ONLY**: neměnit workflows, netagovat, nepushovat, nespouštět deployment/build v audit fázi. Tajemství nikdy necitovat ani nevypisovat, mask logů není důkaz neexistence úniku.

Označ druh důkazu `observed`, `measured`, `calculated`, `inferred`, `settings/policy`, `NOT VERIFIABLE FROM REPOSITORY`. Externí branch/environment protection je ověřitelná relevantním repository/cloud exportem/screenshotem/API dokladem, nikoli vymyšleným soubor:řádek. Nepřeváděj automaticky neznámý stav na fail/pass.

## Oblasti auditu

1. **CI event a secrets trust boundary:** kombinace `pull_request_target`/fork checkout/privileged context, environment approvals, cache/artifact poisoning a reusable workflow kontrakt. Kde je neověřený vstup oddělit od tajemství, spočítej skutečnou cestu ne jen název triggeru.
2. **Least privilege:** explicitní pouze potřebné scope, typicky `contents: read` pokud stačí. `read-all` není nejmenší oprávnění pro úlohu, která potřebuje jeden scope; přidělovat `write` jen právě potřebnému jobu/stepu s důvodem. OIDC a deploy role auditovat stejně.
3. **Action a dependency pinning:** externí akce pinnout plným commit SHA, například ukázkově `org/action@0123456789abcdef0123456789abcdef01234567` (jen formát 40 hex, při opravě použij skutečný ověřený commit). Tag/branch není immutable důkaz. `uses: ./local` je lokální zdroj v rámci jeho vlastní integrity. Docker obraz má jiný `digest`, nenech se zmást jednou alias hash kontrolou.
4. **Script injection:** issue/PR titul/branch/webhook vstup přímo do `run` nebo JavaScript eval escapování shellu nesmí být spoléháno; použij environment přenos a bezpečný literal quoting podle runner interpreteru. Prověř interpolaci, race checkoutu a permissions.
5. **Secrets a artefakty:** vault/environment references, `env` dump/`echo`, postraní build logs, přenosné third party artifact hashes, lockfile and deterministic install, vulnerability report. Nespouští automatické security scanner job in read-only; vyhodnoť dostupný výstup nebo jeho mezeře.
6. **Docker stages/runtime:** finální stage efektivní `USER`, zděděný alias/non-root proti root/UID 0, neznámá USER proměnná nebo base default, multi-stage build separace SDK, minimální potřebný dependency set, image version/digest. Static check je kandidát; effective runtime UID/config vyžaduje image/host evidence podle oprávnění.
7. **Health, resource a network:** HEALTHCHECK relevantní mechanismus v Dockerfile, **Compose**, **Kubernetes** nebo platformě; chybějící Dockerfile instrukce není automaticky absence funkce. CPU/memory/pids limity, read-only fs, secret mounts, network binding a interní DB/cache portu. `0.0.0.0` je kandidát vystavení, ne důkaz chybějící auth.
8. **`.dockerignore` a konfigurace:** build context vyloučí `.git`, skutečné `.env`, lokální logs, privátní klíče, node_modules; example placeholder oddělit. Relevantní rootless/capability no-new-privileges a entrypoint signal/hanging proces.
9. **Branch protection/release integrity:** cloud/repo required checks/reviews/direct pushes, required signing pokud politika požaduje, environment protection/reviewers. To jsou externí settings doklady, ne povinná deklarace v YAML. Proveď ověření jen autorizovaným read-only způsobem; výchozí doporučení neoznačuj ověření maturity.

## Struktura reportu

- Map trigger→token→artifact→deploy, runtime platforma a konkrétní N/A pro orchestrator/není CI.
- `OPS-XX`: `soubor:řádek` pro konfiguraci nebo settings/policy zdroj pro externí stavy, scénář fork/secrets/permissions/authorization s reálným dopadem. Imaging plány u root jen jako kandidát, když chybí runtime.
- Náprava least privilege + immutable refs + boundary + validation venue. Dávka deployment/changes **estimate** effort a regression risk, test na bezpečné CI sandbox/images, nikoli přímý commit/push do produkce audit fáze.
- Pozitivně doložené pinning/protektory a explicitní `NOT VERIFIABLE FROM REPOSITORY` pro nepřístupný environment.

Report předej a počkej na schválení. Neprováděj build a nezapisuj workflow změnu automaticky.

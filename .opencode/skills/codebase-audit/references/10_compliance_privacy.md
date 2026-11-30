# 10 — Technický privacy-gap review (READ-ONLY)

## Cíl

Mapovat osobní data, tok do logů/třetích stran, ukložení/retenci/mazání a technické ovládací prvky soukromí. Toto je **technical privacy-gap review**, **not a legal certification** a ne odhad pokut z pouhého kódu.

## Předpoklady

Zjisti PII map, cookies/trackery, Sentry/log backends, DB/cache/backups a účel/konfiguraci zpracování. Závěry GDPR/CCPA/ePrivacy dělej podle **jurisdiction**, subjektu a skutečného datového toku. **Legal basis**, record of processing, required consent nebo exception vyžadují odpovídající settings/policy dokument; bez něj `NOT VERIFIABLE FROM REPOSITORY` a doporučení k právnímu přezkumu, ne domnělá absence.

Nepošli sebevědomou pravdu o všech právech: agent provede READ-ONLY technickou analýzu a doloží `observed`, `measured`, `calculated`, `inferred`, `settings/policy`. Pro audit nekopíruj produkční data a reálné PII v reportu maskuj/neagreguj zbytečně. Vynechaná oblast může být `N/A` jen po analýze aktuální služby.

## Oblasti auditu

1. **PII v logách:** hesla, tokeny, platby/CVV, zdraví, osobní dokumenty a auth/reset parametry URL, gateway/CLI args, SQL bind hodnoty, prod stacktrace/Sentry externí příjemci. U body fields posuď lack redaction a skutečný log path, ne pouze název `logger.info` jako důkaz vytištění tajemství.
2. **Minimalizace a retence metadata:** ukládej jen účel/nutnost/deletion schedule/least privilege. **IP** v audit/security logu může mít opodstatnění, ale není plošně požadována; přebytečná plná IP bez základu je kandidát minimization/retention policy, ne bezpodmínečná povinnost anonymizovat vše.
3. **Ukládání a přístup:** hash hesla vs. encryption for personal docs, tenant permissions a modulové omezení, backup/logging access, secret storage a transport klíčů. Zachovej role minimization místo centralizace všech PII do audit nástroje.
4. **Deletion a životní cyklus:** delete/neověření account/session/reset token/retention soft-delete vs. fyzická/anonymizace. **Article 17 GDPR** obsahuje důvody/výjimky práva na výmaz; rozsah a právní priorita řeší příslušná politika, ne univerzální slib „smaž vše ihned“. Cache/replika/stream mají own lifecycle link.
5. **Zálohy a obnova:** dokumentuj eliminaci identifikátoru z deletion indexu, **rotation**/expiry a zabránění opětovnému revival při **restore**. V deferred backup deletion modelu dej claimej stav, restorability a suppress list/proces; nežádej zásah do reálných záloh během auditu ani neslibuj okamžitý fyzický výmaz každé zálohy.
6. **Access a portability:** **Article 20 GDPR** má podmínky a rozsah automatizovaně zpracovaných poskytnutých dat; neexistují univerzální povinnost exportovat všechna interní/security data či backend metadata pod každým právem. Export view/sanitization redactions identita/auth/rate limit oddělit od CSV všech tabulek.
7. **Cookies a trackery:** nezbytné vs. analytics/marketing, load timing a anonymous identifiers u externích příjemců, granular volba a stejně dostupné odmítnutí. GDPR/ePrivacy opt-in není beze změny CCPA pravidlo; posuď skutečnou jurisdiction/consent dokument/region behavior, registraci consent verze/update.
8. **Audit trail a neměnnost:** kdy/kdo/jaká operace, hash/sign/append-only efektivne, minimum důkaz na forensic potřebu. Změna účtu, export PII, admin permissions; ne nutně všechno navěky. Retence auditního logu podléhá minimalizaci stejně jako ostatní data.

## Struktura reportu

- Data inventory: PII typ→zdroj→úložiště/příjemce→retence→tech control; jurisdikce/legal-policy chybějící doklady a `N/A`.
- `PRIV-XX`: `soubor:řádek` nebo `settings/policy`, konkrétní tok/exposure scénář, závažnost a evidence druh. Technický risk uveď odděleně od právního názoru a neznámých závěrů.
- Návrh redaction/minimization/consent/candidate deletion flow + roláda obnovy a retain conditions. Nedeklaruj nutnost odstranit IP nebo všechny backups bez evidence required purpose.
- Dávky s implementačním a privacy/regression risk, test logu bez reálných PII, závazný legal/owner decision u Article 17/20 a ověření restore nevrátí invalidovaná data. Effort/estimate není certifikovaný termín nápravy.
- Doložené pozitivní klády/controls a čekání na schválení vlastník/datovým odborníkem.

Počkej po reportu na schválení. Do auditního logu nezasírej vlastní tajemství a nevyhlašuj právní shodu, certifikaci ani pokutu z pouhého patternu.

# Codebase Audit Framework

Auditní skill pro OpenCode a kompatibilní agenty: 11 základních oblastí a volitelných specializací, konzistentní pravidla důkazů, metodika **Verified Beyond Mocks** a lehký heuristický skener v Pythonu bez externích závislostí.

**Framework revision: 2.0.0.** Audit je vždy nejdřív read-only. Report odděluje skutečné nálezy, statické kandidáty, mock/unit ověření, reálné dependency/integration důkazy a neověřitelné stavy; automatická oprava začíná až po schválení. Skener ani zelené mock testy nejsou důkazem bezpečnosti či shody s externí závislostí.

## Obsah

```text
├── AGENTS.md                         # P0 pravidla a použití @codebase-audit
├── opencode.json                     # Pouze projektové instruction cesty
├── framework.json                    # Revize a SHA-256 vlastněných zdrojů
├── rules/                            # Proporcionální testování a protokol
├── scripts/                          # Preview/Apply wrapper a transakční engine
├── .opencode/skills/codebase-audit/
│   ├── SKILL.md                      # Nativně objevilný skill
│   ├── scripts/audit_scan.py         # Kandidáti, ne důkaz bezpečnosti
│   └── references/                   # 11 oblastí + volitelný Windows a vizuální browser návod
└── tests/                            # Skener, zdroje a sandbox instalace
```

Přehled oblastí a jejich výběr je v [references/README.md](.opencode/skills/codebase-audit/references/README.md). Nativní instalace do existujícího checkoutu používá `.opencode/skills/codebase-audit/SKILL.md`; žádný globální soubor se při checkoutu nepřepisuje.

## Read-only audit a důkazy

1. Identifikuj rozsah, skutečné uživatelské toky a relevantní oblasti; nepoužitelné označ `N/A`.
2. Nález podepři `soubor:řádek` a reálným scénářem dopadu. U chybějících externích důkazů uveď `NOT VERIFIABLE FROM REPOSITORY`, nikoli domnělou shodu.
3. Předej report a prioritizované dávky. Opravy, migrace, benchmarky, externí služby a destruktivní operace vyžadují samostatné schválení.

U významných externích knihoven, transportů, databází, souborových systémů, browserů i concurrency wrapperů platí [Verified Beyond Mocks](.opencode/skills/codebase-audit/references/03_testovani.md#verified-beyond-mocks). Mock ověřuje model svého autora; minimální vhodný kontraktový test ověřuje skutečnou implementaci.

| Stav | Co skutečně dokazuje |
| :--- | :--- |
| `source/static only` | Dohledaný kód/dokumentace, ne živé chování |
| `mock/unit verified` | Chování vůči modelu test double, ne jeho shoda s reálnou závislostí |
| `real dependency contract verified` | Minimální kontrakt proti instalované implementaci/runtime objektu |
| `integration smoke verified` | Skutečná integrační/transportní cesta setup → událost → cleanup |
| `live verified` | Bezpečný a povolený rozsah kontroly existující externí služby |
| `not verified / not run` | Neověřeno z důvodu oprávnění, dostupnosti nebo rozhodnutí nespouštět |

Rychlé unit testy zůstávají zachované a doubles se kalibrují podle skutečného kontraktu. Externí live ověření není povinné: vždy se volí nejlevnější věrohodný důkaz, nikdy placená či nevratná operace. Neověřený rozsah se v reportu nesmí proměnit v implicitní PASS ani obecné „ZERO FINDINGS“.

## Použití v OpenCode

Projektový skill je v tomto repozitáři objeven nativně pod ID `codebase-audit`. Vyžádej si audit a případně explicitně načti `@codebase-audit`. Vlastní podpůrné reference se načítají podle relevance z base directory skillu; samotné vyvolání je nezkopíruje všechny do kontextu.

Požadavek „vizuální audit webu“ nebo full-site visual/browser audit vybere volitelnou referenci `13_visualni_audit.md`. Vyžaduje skutečně vykreslené a prohlédnuté důkazy, `route × role × viewport × state` coverage, report před opravami a nerušivý headless/background běh s okamžitou registrací a ověřeným zavřením pouze vlastních tabů a procesů. Sdílený `background` režim sám nedokládá OS focus.

V jiném projektu lze složku `.opencode/skills/codebase-audit` zkopírovat pouze do dosud nepoužitého cíle `.opencode/skills/codebase-audit`. Pokud cíl existuje, nepřepisuj jej příkazem `Copy-Item -Force`; nejprve zjisti jeho vlastnictví a použij spravovanou aktualizaci. `opencode.json` z repozitáře je projektová konfigurace — **nikdy jej nekopíruj přes globální `opencode.json(c)`**.

```powershell
# PowerShell: bezpečné ruční přidání do nepoužitého cíle
$source = 'C:\cesta\codebase-audit-framework\.opencode\skills\codebase-audit'
$destination = 'C:\cesta\projekt\.opencode\skills\codebase-audit'
if (Test-Path -LiteralPath $destination) { throw 'Cíl již existuje; nepřepisuj cizí skill.' }
New-Item -ItemType Directory -Path (Split-Path -Parent $destination) -Force | Out-Null
Copy-Item -LiteralPath $source -Destination $destination -Recurse
```

```bash
# Bash: stejně bezpečné ruční přidání do nepoužitého cíle
set -euo pipefail
source="$HOME/cesta/codebase-audit-framework/.opencode/skills/codebase-audit"
destination="$HOME/cesta/projekt/.opencode/skills/codebase-audit"
[ ! -e "$destination" ] || { echo 'Cíl již existuje' >&2; exit 1; }
mkdir -p "$(dirname "$destination")"
cp -R "$source" "$destination"
```

Globální instalace zachovává cizí nastavení i instrukce. Používá označený blok v globálním `AGENTS.md` a vlastněný skill v `~/.config/opencode/skills/codebase-audit`. Spravovaný PowerShell installer a jeho sandbox testy jsou součástí revizované integrace; vždy nejprve spusť náhled:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\install-opencode.ps1
```

Pouze explicitní `-Apply` zapisuje. Odinstalace má stejný náhledový výchozí režim a ke změně vyžaduje `-Uninstall -Apply`; `opencode.json(c)` ani ostatní cizí soubory instalátor nemění.

```powershell
# Pouze náhled bez zápisů
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\install-opencode.ps1

# Instalace nebo plánovaná aktualizace
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\install-opencode.ps1 -Apply

# Náhled a samotná odinstalace
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\install-opencode.ps1 -Uninstall
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\install-opencode.ps1 -Uninstall -Apply
```

Vstupní wrapper předává operace Python 3.10+ stdlib enginu `scripts/install_opencode.py`. Všechny kandidátské payloady se nejprve porovnají proti manifestu a kontrola vlastnictví pokrývá celý skill strom, nikoli jen existenci adresáře.

- `Apply` přidává pouze managed blok do globálního `AGENTS.md`; všechny tři pravidlové dokumenty zachovává v bloku podle jejich zdrojových bajtů. Původní prefix/suffix souboru, BOM, CRLF/LF i stav bez koncového newline se dohledají a zachovají. Existující nebo nevalidní UTF-16 vstup se odmítne, nikoli automaticky překóduje.
- Opětovné spuštění beze změn nevytváří novou transakci. Aktualizace maže jen soubory, které byly v předchozím manifestu a souhlasí s jeho hašem. Chybějící managed soubor nebo blok se opraví jen proti platnému manifestu a ownership důkazům; modifikovaný či nepopsaný extra soubor nebo adresář transakci zablokuje. Prázdný existující skill root bez validního ownership stavu se nikdy neadoptuje.
- Odinstalace odstraní jen byte-souhlasící skill payload a managed blok. Jakýkoli drift, extra soubor, upravená AGENTS baseline nebo chybějící payload znamená celkové přerušení před mutací.
- Před každým zápisem se znovu kontroluje identita cíle i ancestor/reparse hranice. U existujících souborů se ověří očekávané bajty a file identity pod deny-write handlem na Windows a whole-file `flock` na POSIX; náhrada probíhá z ověřeného same-volume staging přes Windows `ReplaceFileW` s nulovými replace flags, jinde přes `os.replace`. Nepoužívá se `REPLACEFILE_WRITE_THROUGH`, protože Microsoft tuto hodnotu označuje jako nepodporovanou. Ani `ReplaceFileW` není prezentován jako durability záruka: jeho dokumentované chybové stavy mohou vyžadovat dohledání jmen souborů a transaction journal zůstává fail-closed. Smazání ověřuje očekávaný obsah pod stejnou hranicí. State a uložená AGENTS baseline používají snapshot z plánování, nikoli později znovu načtené neověřené bajty. Nejde o slib ochrany proti procesu či administrátorovi obcházejícímu filesystem pravidla ani o dokonalou single-file či multi-file crash atomicitu; staged name replacement a rollback handled exceptions jsou oddělené mechanismy. Zbývající OS race mezi poslední kontrolou a názvovou operací a nepodporované filesystem operace selžou uzavřeně podle dostupných kontrol. Rollback detekuje konflikt a pozdější obsah nepřepíše.
- `.codebase-audit-framework` obsahuje hash manifest, transaction journaly a lokální zálohy. `UNINSTALLED` a historie se po odinstalaci zachovají; nová instalace ovšem začíná jako nová transakce. U `ROLLBACK_CONFLICT` další spuštění vyžaduje manuální dohledání stavu, ne slepé přepsání.
- Reparse test je na Windows pouze v unikátním `caf-installer-test-*` rootu. Veřejné přepínače `-Test*` slouží výhradně pro izolované sandbox failure injection testy, ne pro normální globální instalaci.

## Volitelný heuristický skener

Nejprve si projdi projekt a vyber relevantní referenční oblasti. Skener spouštěj pouze tehdy, je-li spuštění procesu povoleno a užitečné:

```powershell
python -B .opencode\skills\codebase-audit\scripts\audit_scan.py C:\cesta\k\projektu
```

- Python (`ast`) pozná vybraná volání `subprocess`, `eval` a `pickle` včetně importovaných aliasů.
- Dockerfile posuzuje efektivního uživatele poslední stage, včetně známého aliasu předchozí stage. Neznámý výraz uživatele není důkaz non-root nastavení.
- Externí GitHub Actions porovnává s plným 40místným commit SHA; komentáře a lokální akce ignoruje.
- Hlásí pouze kandidáty k manuálnímu ověření toku dat a kontextu. `shell=True` nebo `0.0.0.0` samo o sobě neprokazuje injekci či chybějící autentizaci.
- Nečte skutečné `.env`; příklady `.env.example` jsou povoleny. Vývojové/build adresáře přeskakuje. Parsovací a čtecí chyby nikdy nepotlačuje jako čistý projekt.
- Podporované textové extenze jsou `.py`, `.js`, `.ts`, `.jsx`, `.tsx`, `.yml`, `.yaml`, `.json`, `Dockerfile` a `.env.example`. `.php` se nečte, protože pro něj scanner nemá podporovaná pravidla.
- Python AST aliasy jsou rychlý statický kandidát, ne kompletní scope resolution/data-flow analýza; lokální shadowing může změnit výsledek. JavaScript maskuje komentáře/stringy jen heuristicky, nikoli kompletním JS parserem. `Popen` vyžaduje kontrolu `wait()`/`communicate(timeout=...)`, nikoli falešný `Popen(timeout=...)` konstruktor.
- Docker kontroluje známý stage alias a deklarovaný `USER`, neefektivního uživatele staženého obrazu ani jeho user mapu. Lokální akce se liší od externího `uses`; Docker digest se neshoduje s 40hex action commit kontrolou.

Návratový kód `0` znamená **kompletní scan**, i pokud obsahuje kandidáty. Kód `2` znamená neplatný kořen či `INCOMPLETE` po chybě čtení/parsování. Výstup uvádí počet objevených a skenovaných souborů a chyb. Nula kandidátů mezi úspěšně skenovanými soubory není důkaz bezpečnosti.

Rozhraní `scan_project(root_path)` zůstává kompatibilní se seznamem nálezů. Nové `scan(Path(root_path))` vrací také počty a chyby; `main()` obsahuje překlad do CLI návratového stavu.

## Vývoj a ověření

Python 3.10+ a PowerShell bez balíčkových závislostí. Testy běží na dočasných souborech a sandboxovaném `ConfigRoot`, nikdy nejprve proti skutečné globální konfiguraci. Release sandbox vyžaduje nula failed i nula skipped; jakýkoli skip vrací nonzero, protože neprovedený reparse fixture se nesmí vydávat za ověřenou bezpečnostní kontrolu.

```powershell
python -B -m unittest discover -s tests -p "test_*.py" -v
python -B tests\framework_support.py
powershell -NoProfile -ExecutionPolicy Bypass -File tests\install-opencode.Tests.ps1
```

U každé změny ověř dotčené chování a všechny relevantní vrstvy; nepožaduj automaticky frontend E2E pro backend skript nebo spuštění procesů během read-only auditu. Před vydáním aktualizuj `framework.json` deterministickým generátorem `tests/write_framework_manifest.py` a diff zkontroluj `git diff --check`. Manifest obsahuje SHA-256 všech 16 souborů skill payloadu a vybraných repository metadata. Hash cizí globální konfigurace není součástí veřejného manifestu.

### Ověřený stav této revize

- **50/50 Python testů** a **26/26 PowerShell installer skupin**, 0 skipped.
- Deterministický manifest odpovídá 16 souborům skill payloadu a 6 metadata souborům.
- Self-scan: 13 objevených a skenovaných souborů, 0 kandidátů, 0 errors; to není certifikace bezpečnosti.
- Behaviorální evaluace externích hranic pokryla SDK objekt a výjimku, skutečný loopback HTTP transport a cleanup, reálný deferred filesystem replace a drain a opakování baseline.
- Vizuální browser evaluace pokryla statické routes na desktopu/mobilu, parametrizovanou route s povolenou/blokovanou rolí, screenshot review, dedikovaný headless cleanup i schválenou B1 opravu s RED→GREEN regresí; `chrome-devtools` sentinel přežil success i induced-failure cleanup. Jde o izolované fixtures, nikoli důkaz produkčního webu.
- Nativní neutral-session discovery globálního skillu ověřila base directory, revizi, čitelnost všech referencí i tří spravovaných pravidlových dokumentů.

Nezávislé reviews posoudily zdroj a evidenci, samy runtime gate neopakovaly. Produkční databáze i externí služby, produkční web, plná WCAG shoda, OS focus sdíleného `chrome-devtools`, jiné OS/filesystems a crash/power-loss chování jsou `not verified / not run`. Volitelná reference [12_nativni_windows_vykon.md](.opencode/skills/codebase-audit/references/12_nativni_windows_vykon.md) je určená jen pro relevantní filesystem/cleanup audit; neobsahuje povolení k reálnémut čištění nebo optimalizaci konkrétní aplikace.

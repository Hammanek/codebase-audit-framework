# Codebase Audit Framework

Auditní skill pro OpenCode a kompatibilní agenty: 11 základních oblastí, konzistentní pravidla důkazů a lehký heuristický skener v Pythonu bez externích závislostí.

**Framework revision: 2.0.0.** Audit je vždy nejdřív read-only. Report odděluje skutečné nálezy, statické kandidáty, měření a neověřitelné stavy; automatická oprava začíná až po schválení. Skener ani checklist nejsou bezpečnostní, právní ani WCAG certifikací.

## Obsah

```text
├── AGENTS.md                         # P0 pravidla a použití @codebase-audit
├── opencode.json                     # Pouze projektové instruction cesty
├── framework.json                    # Revize a SHA-256 vlastněných zdrojů
├── rules/                            # Proporcionální testování a protokol
├── .opencode/skills/codebase-audit/
│   ├── SKILL.md                      # Nativně objevilný skill
│   ├── scripts/audit_scan.py         # Kandidáti, ne důkaz bezpečnosti
│   └── references/                   # 11 oblastí + volitelný Windows návod
└── tests/                            # Skener, zdroje a sandbox instalace
```

Přehled oblastí a jejich výběr je v [references/README.md](.opencode/skills/codebase-audit/references/README.md). Nativní instalace do existujícího checkoutu používá `.opencode/skills/codebase-audit/SKILL.md`; žádný globální soubor se při checkoutu nepřepisuje.

## Použití v OpenCode

Projektový skill je v tomto repozitáři objeven nativně pod ID `codebase-audit`. Vyžádej si audit a případně explicitně načti `@codebase-audit`. Vlastní podpůrné reference se načítají podle relevance z base directory skillu; samotné vyvolání je nezkopíruje všechny do kontextu.

V jiném projektu lze složku `.opencode/skills/codebase-audit` zkopírovat pouze do dosud nepoužitého cíle `.opencode/skills/codebase-audit`. Pokud cíl existuje, nepřepisuj jej příkazem `Copy-Item -Force`; nejprve zjisti jeho vlastnictví a použij spravovanou aktualizaci. `opencode.json` z repozitáře je projektová konfigurace — **nikdy jej nekopíruj přes globální `opencode.json(c)`**.

Globální instalace zachovává cizí nastavení i instrukce. Používá označený blok v globálním `AGENTS.md` a vlastněný skill v `~/.config/opencode/skills/codebase-audit`. Spravovaný PowerShell installer a jeho sandbox testy jsou součástí revizované integrace; vždy nejprve spusť náhled:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\install-opencode.ps1
```

Pouze explicitní `-Apply` zapisuje. Odinstalace má stejný náhledový výchozí režim a ke změně vyžaduje `-Uninstall -Apply`; `opencode.json(c)` instalátor nemění.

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

Python 3.10+ a PowerShell bez balíčkových závislostí. Testy běží na dočasných souborech a sandboxovaném `ConfigRoot`, nikdy nejprve proti skutečné globální konfiguraci.

```powershell
python -B -m unittest discover -s tests -p "test_*.py" -v
python -B tests\framework_support.py
powershell -NoProfile -ExecutionPolicy Bypass -File tests\install-opencode.Tests.ps1
```

U každé změny ověř dotčené chování a všechny relevantní vrstvy; nepožaduj automaticky frontend E2E pro backend skript nebo spuštění procesů během read-only auditu. Před vydáním aktualizuj `framework.json` deterministickým generátorem a nezávadný diff zkontroluj `git diff --check`. Hash cizí globální konfigurace není součástí veřejného manifestu.

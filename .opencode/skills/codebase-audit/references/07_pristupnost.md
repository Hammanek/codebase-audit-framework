# 07 — Audit přístupnosti (READ-ONLY)

## Cíl

Prověřit použitelný přístup k obsahu a operacím pro klávesnici, čtečky, zoom, dotykové ovládání, různé percepční/motorické/kognitívni potřeby. Reference rozdělují statický kandidát, manuální/runtime důkaz a příslušné WCAG kritérium.

## Předpoklady

Zjisti HTML/komponenty/js interakce, rendered state možnosti, cílová zařízení a asistivní technologie. Bez UI označ `N/A`; z pouhého souboru nelze vždy ověřit layout, animaci, kontrast podle opacity/obrázku, focus nebo čtečku. **READ-ONLY**, žádná úprava komponentu ani nemocný runtime bez oprávnění. U externí browser/AT tool použij odpovídající measurement/manual evidence.

Uveď druh důkazu `observed`, `measured`, `calculated`, `inferred`, `settings/policy`, `NOT VERIFIABLE FROM REPOSITORY`. Přesný N/A u mezerové role obrazovky chybí například media nebo auth. Malý seznam prověrek **not a complete WCAG 2.2 AA conformance audit**; samotný axe/Lighthouse nebo znalost deklarované CSS hodnoty není certifikace. Při cílení plné shody použij úplnou množinu relevantních SC a normativní dokumentaci WCAG.

## Oblasti auditu

1. **Sémantika a jména/role/stavy:** `button` místo onclick div, landmarks/headings, labely/fieldset, accessible name icon tlačítka, expanded/invalid/required states, dialog name/deskripce. Zbytečná nesprávná ARIA nahrazuj správnou sémantikou.
2. **Klávesnice a focus:** logická sekvence/skip link/visible focus, focus management dialog/escape/restore. Komponenty používají očekávaný pattern: radio/tablist/menu/grid často jeden Tab stop plus **arrows**/roving focus, nikoli Tab pro každý detail. Prověř 2.4.11 Focus Not Obscured při sticky headeru/dialogu a viditelnost fókusu bez outline náhrady.
3. **Nekontrastní text a alternativy:** u informativního/funkčního obrázku kontextový alt, u dekorativního výslovné **alt=""** (ne redundantní hlášku). U komplexního obrázku/grafu přiměřená delší alternativa/text. Přepiš popisky podle účelu a screen reader accessibility tree.
4. **Kontrast a barva:** text **4.5:1** pro běžný text / 3:1 za podmínek velkého textu s ověřeným renderem/stavy. U non-text 3:1 jde o **visual information** nutnou k identifikaci komponent/stavu, ne automaticky každý border, když text/ikona již prvek identifikuje; u disabled/UA prvků aplikuj příslušné výjimky. Barva nesmí být jediný informační nosič a gradient/opacity/background image vyžaduje skutečný měřený/observed kontext.
5. **Dotykové cíle a dragging:** WCAG 2.2 AA SC **2.5.8 Target Size (Minimum) používá 24×24 CSS px** s mezerovou, inline, ekvivalentní, UA a essential výjimkou. Silnější **44×44 CSS px** lze doporučit pro touch ergonomii a odpovídá AAA **2.5.5**, není to AA práh. Prověř těsně sousedící cíle/offset a skutečný hit target. SC **2.5.7** vyžaduje nedragging alternativu, která nevyžaduje přesný path, pokud není dragging podstatné.
6. **Text resizing vs. Reflow:** Resize Text test **200%** bez ztráty obsahu/operace, odděleně od Reflow **320 CSS px width** pro vertikální a **256 CSS px height** pro horizontální scrolling obsah. Obecný stůl nevyjímá okolní heading/filter/pagination; pouze skutečně dvojrozměrná data mohou být ve své lokální oblasti scrollovatelná.
7. **Formuláře/chyby:** asociace `aria-describedby`/instructions/errors, text nápravy ne jen barva, focus/announcement ve stabilním okamžiku. SC **3.3.7 Redundant Entry** minimalizuje opakované zadání už dostupných údajů, SC **3.3.8 Accessible authentication** chrání proti povinné kognitivní funkci bez alternativy (s vymezenými výjimkami). Live validation nevyvolávej při každém IME prefixu.
8. **Média/help/motion:** titulky/transcript/operace klávesnicí, reduced motion, pause-auto content a dostupnost skrytého titulu/dd. SC **3.2.6 Consistent Help** při opakovaném mechanismu pomoci; nekategorické medicínské podmínky nebo kognitivní požadavky nepředjímej bez uživatelského důkazu.
9. **Manuální test scénáře:** vše klávesnicí s očekávanými hotkeys, zoom/reflow/text resize, touch hit target, screen reader **NVDA**/**VoiceOver** s relevantním OS/browserem. axe/Lighthouse je doplněk, nikoli zástupný plný verdict.

## Struktura reportu

- Scope zařízení/obrazevk a výčet provedených či neprovedených testů; žádný vypočtený bod přístupnosti bez rubriky.
- `A11Y-XX`: source/screenshot/test došlý element, normativní SC a A/AA/AAA, evidence kind, scénář bránění a impact. U 24×24 výslovně spacing/inline/equivalent/UA/essential předpoklady; u 44×44 označ recommendation/AAA se správným účelem.
- Náprava a ověření relevantním runtime/manual scénářem včetně NVDA/VoiceOver/prohlížeče, focus po otevření/zavření, dekorační/funkčním alt a reflow okolního obsahu. Odhad práce/jistoty je **estimate**.
- Dávky podle blokujících bariér s ověřením, ne pouhou změnou barevného tokenu nebo univerzální ARIA na všechno.

Po reportu počkej na schválení. Nevydávej WCAG certifikaci z těchto omezených pravidel ani nespustěné automatické kontroly.

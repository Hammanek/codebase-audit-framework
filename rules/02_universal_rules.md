# Universal Rules

## 1. Clean Code a pragmatické inženýrství

- Piš stručný, přímý kód bez zbytečných abstrakcí a samovysvětlující názvy. Zachovej platné komentáře a dokumentaci; nepřidávej šum popisující zřejmé činnosti.
- Závislosti minimalizuj podle skutečné potřeby. Pro ověřování použij testovací pyramidu a AAA (Arrange–Act–Assert) v rozsahu dotčeného chování.
- U bezpečnostně citlivých rozhodnutí používej zero-trust, fail-secure a nejmenší oprávnění. Nezapisuj tajemství do logů nebo reportů; skener nepotřebuje číst skutečné `.env` hodnoty.

## 2. Komunikační standardy

- Reaguj v jazyce uživatele (čeština). Kód, proměnné a technické komentáře zůstávají v angličtině.
- Aplikovatelnost oblasti auditu odůvodni; nepoužitelné položky označ `N/A`, nevytvářej nálezy jen pro splnění checklistu.
- Odkazy na konkrétní zdroj formátuj jako klikatelné Markdown odkazy (`[file.py](file:///path/to/file.py#L10-L20)`). U externích nebo chybějících důkazů uveď typ a hranice ověření místo fiktivního řádku.
- Technický audit není automaticky bezpečnostní, právní nebo WCAG certifikace. Nepřeváděj statický kandidát v doložené zneužití, regresi zdarma ani vymyšlené procento zdraví projektu.

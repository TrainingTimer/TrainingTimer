# Protokół telefon → zegar (wersja 1)

Łączność: tylko Bluetooth LE. Wi-Fi w Pico nie jest włączane.

## Trening

Lista od 1 do 100 wpisów. Wpis to 3 bajty:

| Bajty | Znaczenie |
|---|---|
| 1 | typ: 0 = praca, 1 = przerwa, 2 = opóźnienie przed startem (tylko jako pierwszy wpis) |
| 2–3 | czas w sekundach, od 1 do 5999 (99:59), młodszy bajt pierwszy |

Suma kontrolna: CRC-16/CCITT-FALSE (start 0xFFFF, wielomian 0x1021) ze wszystkich wpisów po kolei.

## Usługa Bluetooth

| Co | UUID | Kierunek |
|---|---|---|
| usługa | `e9975f4b-fac6-4491-854d-44f60a413c00` | |
| polecenia | `3aaa59a2-ba5b-4e78-960b-19d11e4e5140` | telefon → zegar (zapis z potwierdzeniem) |
| stan | `b0d864f4-6461-43f9-9625-75ac81252d42` | zegar → telefon (odczyt i powiadomienia) |

## Ramka polecenia

`[polecenie] [długość danych] [dane…]`, razem najwyżej 20 bajtów. Telefon wysyła jedną ramkę
i czeka, aż w stanie zmieni się licznik odpowiedzi.

| Kod | Polecenie | Dane |
|---|---|---|
| 0x01 | WITAJ | klucz telefonu, 4 bajty |
| 0x02 | PIN | PIN (2 bajty), klucz telefonu (4 bajty) |
| 0x10 | POCZĄTEK | liczba wpisów (1), CRC (2) |
| 0x11 | WPISY | numer pierwszego wpisu (1), od 1 do 5 wpisów po 3 bajty |
| 0x12 | ZAPISZ | brak |
| 0x20 | START | brak |
| 0x21 | PAUZA | brak |
| 0x22 | NASTĘPNY | brak |
| 0x23 | OD POCZĄTKU | brak |

## Stan, 12 bajtów

| Bajt | Znaczenie |
|---|---|
| 0 | wersja protokołu = 1 |
| 1 | 0 brak treningu, 1 gotowy, 2 odlicza, 3 pauza, 4 koniec |
| 2 | wynik ostatniego polecenia: 0 OK, 1 potrzebny PIN, 2 zły PIN, 3 błędne dane, 4 zegar zajęty odliczaniem, 5 telefon niesparowany |
| 3 | licznik odpowiedzi, rośnie o 1 po każdym poleceniu (po 255 wraca do 0) |
| 4 | numer bieżącego wpisu, od 0 |
| 5 | liczba wpisów |
| 6 | typ bieżącego wpisu |
| 7 | flagi: +1 = telefon sparowany, +2 = trening zaczyna się od opóźnienia |
| 8–9 | pozostały czas wpisu w sekundach |
| 10–11 | CRC treningu zapisanego w zegarze |

## Parowanie

1. Telefon po połączeniu wysyła WITAJ ze swoim kluczem (losowe 4 bajty, zapisane w telefonie).
2. Zegar zna klucz → OK. Nie zna → pokazuje na wyświetlaczu 4-cyfrowy PIN i odpowiada „potrzebny PIN”.
3. Telefon wysyła PIN. Dobry PIN → zegar zapamiętuje klucz (do 8 ostatnich telefonów).
4. Po 5 złych próbach albo po 60 s bez parowania zegar rozłącza telefon.

PIN chroni przed przypadkowym sterowaniem cudzym zegarem. Transmisja nie jest szyfrowana.

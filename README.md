# Minutnik treningowy

[![CI/CD](https://github.com/TrainingTimer/TrainingTimer/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/TrainingTimer/TrainingTimer/actions/workflows/ci-cd.yml)

Zegar MM:SS na Raspberry Pi Pico WH, do którego trening układa się w telefonie i wysyła przez Bluetooth.

| Folder | Co w nim jest |
|---|---|
| `zegar/` | program do Pico WH w MicroPythonie |
| `aplikacja/` | aplikacja na telefon: strona, którą otwiera się w przeglądarce |
| `raspberry/` | udawany zegar na Raspberry Pi 5: prawdziwy Bluetooth, cyfry na ekranie |
| `testy/` | testy programu zegara na komputerze, bez Pico |
| `PROTOKOL.md` | co dokładnie telefon wysyła do zegara |

## Aplikacja na komputerze

W głównym folderze repozytorium uruchom:

```powershell
python -m http.server 8123 --bind 127.0.0.1 --directory aplikacja
```

i otwórz w Chrome adres http://localhost:8123. Bez zegara wybierz „Połącz z zegarem”, potem „Użyj zegara próbnego”.

## Aplikacja na telefonie

Adres: https://trainingtimer.github.io/TrainingTimer/. Strona musi mieć adres `https://`, inaczej przeglądarka nie da jej dostępu do Bluetooth.

- Android: Chrome.
- iPhone: darmowa aplikacja Bluefy. Safari i Chrome na iPhonie nie dają stronom dostępu do Bluetooth.

## Program w Pico

1. Wgraj MicroPythona w wersji dla **Pico W**.
2. Skopiuj wszystkie pliki z `zegar/` do głównego folderu Pico, na przykład programem Thonny.
3. Włącz zasilanie. `main.py` uruchomi się sam, a zegar pokaże migający dwukropek: działa, ale nie ma jeszcze treningu.

## Raspberry Pi 5 zamiast zegara

Działa tu ten sam program co w Pico. Różni się tylko obsługa Bluetooth i to, że cyfry, lampki i dźwięk widać w oknie terminala.

1. Pobierz program na Raspberry Pi:

   ```bash
   git clone https://github.com/TrainingTimer/TrainingTimer.git
   ```

2. Raz zainstaluj dwie biblioteki (często już są):

   ```bash
   sudo apt install python3-dbus python3-gi
   ```

3. Uruchom zegar:

   ```bash
   python3 TrainingTimer/raspberry/udawany_zegar.py
   ```

Po chwili powinno się pojawić „Telefony widzą zegar pod nazwą „Minutnik””. Ctrl+C wyłącza zegar.

**Pierwsza próba bez strony w internecie:** zainstaluj w telefonie darmową aplikację nRF Connect i włącz szukanie urządzeń. Na liście powinien być „Minutnik”. Do pełnej próby z naszą aplikacją strona musi mieć adres `https://`.

Trening i sparowane telefony są w folderze `raspberry/dane`. Po jego usunięciu zegar zaczyna od zera.

Gdy coś nie działa:

- **Telefon prosi o sparowanie w swoim systemie:** odmów. Zegar tego nie potrzebuje, PIN wpisuje się tylko w aplikacji.
- **iPhone po tej odmowie się rozłącza:** w pliku `/etc/bluetooth/main.conf`, w części `[General]`, ustaw `ReverseServiceDiscovery = false`, a potem wykonaj `sudo systemctl restart bluetooth`. Przy Androidzie tego nie zmieniaj, bo może utrudnić ponowne łączenie.
- **Raspberry Pi nie zastępuje próby z Pico.** Pico ma inny układ i inne oprogramowanie Bluetooth.

## Lampki

- Pomarańczowa (GP11): opóźnienie przed startem, w aplikacji pierwszy wiersz treningu, domyślnie 10 s.
- Zielona (GP10): przerwa.

## Testy

```powershell
python testy/test_zegara.py
```

Potrzebny jest Python i Node.js. Testy biorą ramki z prawdziwego kodu aplikacji i podają je programowi zegara.

Wersję na Raspberry Pi sprawdza się w Linuksie. Bluetooth nie jest do tego potrzebny:

```bash
python3 testy/test_raspberry.py
```

W prawdziwym MicroPythonie, bez sprzętu:

```bash
micropython testy/test_micropython.py
```

## CI/CD

GitHub Actions (`.github/workflows/ci-cd.yml`) po każdej zmianie w gałęzi `main` i w każdym pull requeście wykonuje kolejne etapy. Gdy któryś się nie uda, następne nie ruszają.

| Etap | Co robi |
|---|---|
| Jakość kodu | szuka błędów w Pythonie i JavaScripcie |
| Testy | trzy zestawy naraz: zegar z aplikacją, MicroPython, Raspberry Pi |
| Paczki | tworzy `minutnik-pico.zip` i `minutnik-raspberry.zip` oraz pakuje stronę |
| Publikacja aplikacji | tylko `main`: wystawia stronę na GitHub Pages |
| Kontrola strony | sprawdza, czy pod adresem strony jest nowa wersja |
| Wydanie | tylko tag, np. `v1.0`: tworzy wydanie z paczkami do pobrania |

Stan na 2026-12-25: na prawdziwym Pico, Raspberry Pi i telefonie nic nie było jeszcze uruchamiane.

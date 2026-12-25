# Wykonuje polecenia z telefonu: parowanie PIN-em, zapis treningu, sterowanie.
import struct
import minutnik as m
import protokol as p

CZAS_NA_PAROWANIE_MS = 60000
MAKS_PROB = 5


class Sterownik:
    def __init__(self, minutnik, pamiec, losowe_bajty):
        self.minutnik = minutnik
        self._pamiec = pamiec
        self._losowe = losowe_bajty
        self._licznik = 0
        self._wynik = p.OK
        self._crc = 0
        minutnik.wczytaj(pamiec.czytaj_trening())
        self._policz_crc()
        self.rozlaczono()

    def polaczono(self):
        self.rozlaczono()
        self._polaczony = True

    def rozlaczono(self):
        self._polaczony = False
        self._sparowany = False
        self._czeka_ms = 0
        self._proby = 0
        self._liczba = 0
        self._oczekiwane_crc = 0
        self._odebrane = b''
        self.pin = None  # liczba 1000–9999, gdy zegar ma ją pokazać

    def krok(self, ms):
        """Zwraca True, gdy trzeba rozłączyć telefon, który się nie sparował."""
        if not self._polaczony or self._sparowany:
            return False
        self._czeka_ms += ms
        return self._czeka_ms >= CZAS_NA_PAROWANIE_MS or self._proby >= MAKS_PROB

    def polecenie(self, kod, dane):
        self._wynik = self._wykonaj(kod, dane)
        self._licznik = (self._licznik + 1) & 0xFF

    def stan(self):
        t = self.minutnik
        flagi = (1 if self._sparowany else 0) | (2 if t.z_opoznieniem else 0)
        return struct.pack('<BBBBBBBBHH', p.WERSJA, t.stan, self._wynik, self._licznik,
                           t.indeks, len(t.wpisy), t.typ, flagi,
                           t.sekundy, self._crc)

    def _wykonaj(self, kod, dane):
        if kod == p.WITAJ:
            return self._witaj(dane)
        if kod == p.PIN:
            return self._sprawdz_pin(dane)
        if not self._sparowany:
            return p.NIESPAROWANY
        if kod == p.POCZATEK:
            return self._poczatek(dane)
        if kod == p.WPISY:
            return self._wpisy(dane)
        if kod == p.ZAPISZ:
            return self._zapisz()
        if kod == p.START:
            self.minutnik.start()
        elif kod == p.PAUZA:
            self.minutnik.pauza()
        elif kod == p.NASTEPNY:
            self.minutnik.nastepny()
        elif kod == p.OD_POCZATKU:
            self.minutnik.od_poczatku()
        else:
            return p.BLEDNE_DANE
        return p.OK

    def _witaj(self, klucz):
        if len(klucz) != 4:
            return p.BLEDNE_DANE
        if klucz in self._pamiec.czytaj_telefony():
            self._sparowany = True
            self.pin = None
            return p.OK
        if self.minutnik.stan == m.ODLICZA:
            return p.ZAJETY  # PIN zasłoniłby trwający trening
        if self.pin is None:
            self.pin = 1000 + struct.unpack('<I', self._losowe(4))[0] % 9000
        return p.POTRZEBNY_PIN

    def _sprawdz_pin(self, dane):
        if len(dane) != 6 or self.pin is None:
            return p.BLEDNE_DANE
        if struct.unpack('<H', dane[:2])[0] != self.pin:
            self._proby += 1
            return p.ZLY_PIN
        self._pamiec.dodaj_telefon(dane[2:])
        self._sparowany = True
        self.pin = None
        return p.OK

    def _poczatek(self, dane):
        if self.minutnik.stan == m.ODLICZA:
            return p.ZAJETY
        if len(dane) != 3 or not 1 <= dane[0] <= m.MAKS_WPISOW:
            return p.BLEDNE_DANE
        self._liczba, self._oczekiwane_crc = struct.unpack('<BH', dane)
        self._odebrane = b''
        return p.OK

    def _wpisy(self, dane):
        if len(dane) < 4 or (len(dane) - 1) % 3 or dane[0] * 3 != len(self._odebrane):
            return p.BLEDNE_DANE
        if len(self._odebrane) + len(dane) - 1 > self._liczba * 3:
            return p.BLEDNE_DANE
        self._odebrane += dane[1:]
        return p.OK

    def _zapisz(self):
        if self.minutnik.stan == m.ODLICZA:
            return p.ZAJETY
        dane = self._odebrane
        if not dane or len(dane) != self._liczba * 3 or p.crc16(dane) != self._oczekiwane_crc:
            return p.BLEDNE_DANE
        wpisy = p.z_bajtow(dane)
        if not m.poprawny(wpisy):
            return p.BLEDNE_DANE
        self._pamiec.zapisz_trening(wpisy)
        self.minutnik.wczytaj(wpisy)
        self._policz_crc()
        self._liczba = 0
        self._odebrane = b''
        return p.OK

    def _policz_crc(self):
        self._crc = p.crc16(p.na_bajty(self.minutnik.wpisy)) if self.minutnik.wpisy else 0

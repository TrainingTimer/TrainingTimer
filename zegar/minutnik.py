# Logika odliczania. Bez sprzętu, więc można ją testować na komputerze.

PRACA = 0
PRZERWA = 1
OPOZNIENIE = 2  # czas na przygotowanie, tylko na początku treningu

BRAK = 0
GOTOWY = 1
ODLICZA = 2
PAUZA = 3
KONIEC = 4

MAKS_WPISOW = 100
MAKS_SEKUND = 5999  # 99:59


def poprawny(wpisy):
    if not 1 <= len(wpisy) <= MAKS_WPISOW:
        return False
    for i, (typ, sekundy) in enumerate(wpisy):
        if typ not in (PRACA, PRZERWA, OPOZNIENIE) or not 1 <= sekundy <= MAKS_SEKUND:
            return False
        if typ == OPOZNIENIE and i > 0:
            return False
    return True


class Minutnik:
    def __init__(self):
        self.wpisy = []
        self.stan = BRAK
        self.indeks = 0
        self._zostalo_ms = 0

    def wczytaj(self, wpisy):
        self.wpisy = list(wpisy)
        self.od_poczatku()

    def od_poczatku(self):
        self.stan = GOTOWY if self.wpisy else BRAK
        self._ustaw(0)

    def start(self):
        if self.stan == KONIEC:
            self.od_poczatku()
        if self.stan in (GOTOWY, PAUZA):
            self.stan = ODLICZA

    def pauza(self):
        if self.stan == ODLICZA:
            self.stan = PAUZA

    def nastepny(self):
        if self.stan in (GOTOWY, ODLICZA, PAUZA):
            if self.indeks + 1 < len(self.wpisy):
                self._ustaw(self.indeks + 1)
            else:
                self._zakoncz()

    @property
    def sekundy(self):
        # Zaokrąglenie w górę: "3:00" widać przez całą pierwszą sekundę.
        return (self._zostalo_ms + 999) // 1000

    @property
    def typ(self):
        return self.wpisy[self.indeks][0] if self.wpisy else PRACA

    @property
    def z_opoznieniem(self):
        return bool(self.wpisy) and self.wpisy[0][0] == OPOZNIENIE

    def trwa(self, typ):
        return self.stan in (ODLICZA, PAUZA) and self.typ == typ

    def krok(self, ms):
        """Przesuwa czas o ms. Zwraca dźwięki do zagrania: 'krotki', 'dlugi', 'koniec'."""
        dzwieki = []
        if self.stan != ODLICZA:
            return dzwieki
        przed = self.sekundy
        self._zostalo_ms -= ms
        while self._zostalo_ms <= 0:
            nadmiar = self._zostalo_ms
            if self.indeks + 1 >= len(self.wpisy):
                self._zakoncz()
                dzwieki.append('koniec')
                return dzwieki
            self._ustaw(self.indeks + 1)
            self._zostalo_ms += nadmiar  # spóźnienie pętli nie kumuluje się
            dzwieki.append('dlugi')
            przed = self.sekundy
        if self.sekundy != przed and self.sekundy in (1, 2):
            dzwieki.append('krotki')
        return dzwieki

    def _ustaw(self, indeks):
        self.indeks = indeks
        self._zostalo_ms = self.wpisy[indeks][1] * 1000 if self.wpisy else 0

    def _zakoncz(self):
        self.stan = KONIEC
        self._zostalo_ms = 0

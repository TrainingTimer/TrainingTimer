# Łączy wszystko: odliczanie, telefon, cyfry, lampki i buzzer.
import os
import minutnik as m
import wyswietlacz as w
from buzzer import Buzzer
from lacze import Lacze
from pamiec import Pamiec
from protokol import Odbiornik
from sterownik import Sterownik


class Zegar:
    def __init__(self, folder=''):
        self.minutnik = m.Minutnik()
        self.sterownik = Sterownik(self.minutnik, Pamiec(folder), os.urandom)
        self.wyswietlacz = w.Wyswietlacz()
        self.buzzer = Buzzer()
        self.lacze = Lacze()
        self._odbiornik = Odbiornik()
        self._czas_ms = 0
        self._wyslany = None

    def krok(self, ms):
        self._czas_ms = (self._czas_ms + ms) % 1000
        for polaczono in self.lacze.zmiany():
            self._odbiornik.wyczysc()
            if polaczono:
                self.sterownik.polaczono()
            else:
                self.sterownik.rozlaczono()
        for kod, dane in self._odbiornik.dodaj(self.lacze.odbierz()):
            self.sterownik.polecenie(kod, dane)

        for dzwiek in self.minutnik.krok(ms):
            self.buzzer.graj(dzwiek)
        self.buzzer.krok(ms)
        self._pokaz()

        stan = self.sterownik.stan()
        if stan != self._wyslany:
            self._wyslany = stan
            self.lacze.wyslij_stan(stan)
        if self.sterownik.krok(ms):
            self.sterownik.rozlaczono()
            self.lacze.rozlacz()

    def _pokaz(self):
        t = self.minutnik
        miga = self._czas_ms < 500
        if self.sterownik.pin is not None:
            self.wyswietlacz.pokaz(w.cyfry_liczby(self.sterownik.pin), False)
        elif t.stan == m.BRAK:  # sam migający dwukropek = zegar działa, ale nie ma treningu
            self.wyswietlacz.pokaz((w.PUSTA,) * 4, miga)
        else:
            dwukropek = miga if t.stan == m.PAUZA else True
            self.wyswietlacz.pokaz(w.cyfry_czasu(t.sekundy), dwukropek,
                                   t.trwa(m.PRZERWA), t.trwa(m.OPOZNIENIE))

# Uruchomienie z głównego folderu repozytorium: micropython testy/test_micropython.py
# Sprawdza w prawdziwym MicroPythonie parowanie, wysłanie treningu, odliczanie i pamięć.
import os
import struct
import sys

sys.path.insert(0, 'zegar')
import minutnik as m
import protokol as p
from pamiec import Pamiec
from sterownik import Sterownik

PLIKI = 'test_micropython_'  # początek nazw plików tymczasowych
KLUCZ = b'\x01\x02\x03\x04'
TRENING = [(2, 10), (0, 180), (1, 60), (0, 5999), (1, 30), (0, 20)]


def usun_pliki():
    for nazwa in ('trening.bin', 'telefony.bin'):
        try:
            os.remove(PLIKI + nazwa)
        except OSError:
            pass


def ramka(kod, dane=b''):
    return bytes((kod, len(dane))) + dane


def wyslij(sterownik, bajty):
    for kod, dane in p.Odbiornik().dodaj(bajty):
        sterownik.polecenie(kod, dane)
    return sterownik.stan()[2]


def test():
    assert p.crc16(b'123456789') == 0x29B1

    s = Sterownik(m.Minutnik(), Pamiec(PLIKI), os.urandom)
    s.polaczono()
    assert wyslij(s, ramka(p.START)) == p.NIESPAROWANY
    assert wyslij(s, ramka(p.WITAJ, KLUCZ)) == p.POTRZEBNY_PIN
    assert 1000 <= s.pin <= 9999
    assert wyslij(s, ramka(p.PIN, struct.pack('<H', s.pin) + KLUCZ)) == p.OK

    dane = p.na_bajty(TRENING)
    assert wyslij(s, ramka(p.POCZATEK, struct.pack('<BH', len(TRENING), p.crc16(dane)))) == p.OK
    for i in range(0, len(TRENING), 5):
        assert wyslij(s, ramka(p.WPISY, bytes((i,)) + dane[i * 3:i * 3 + 15])) == p.OK
    assert wyslij(s, ramka(p.ZAPISZ)) == p.OK

    t = s.minutnik
    assert t.wpisy == TRENING and t.sekundy == 10 and t.z_opoznieniem
    wyslij(s, ramka(p.START))
    assert t.trwa(m.OPOZNIENIE)
    dzwieki = []
    for _ in range(1000 + 18000):
        dzwieki += t.krok(10)
    assert t.trwa(m.PRZERWA) and t.sekundy == 60
    assert dzwieki == ['krotki', 'krotki', 'dlugi'] * 2

    po_wlaczeniu = Sterownik(m.Minutnik(), Pamiec(PLIKI), os.urandom)
    assert po_wlaczeniu.minutnik.wpisy == TRENING
    po_wlaczeniu.polaczono()
    assert wyslij(po_wlaczeniu, ramka(p.WITAJ, KLUCZ)) == p.OK


usun_pliki()
try:
    test()
finally:
    usun_pliki()
print('OK:', sys.implementation)

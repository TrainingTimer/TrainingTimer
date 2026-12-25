# Zamiana treningu i poleceń na bajty i z powrotem. Opis: ../PROTOKOL.md
import struct

WITAJ = 0x01
PIN = 0x02
POCZATEK = 0x10
WPISY = 0x11
ZAPISZ = 0x12
START = 0x20
PAUZA = 0x21
NASTEPNY = 0x22
OD_POCZATKU = 0x23

OK = 0
POTRZEBNY_PIN = 1
ZLY_PIN = 2
BLEDNE_DANE = 3
ZAJETY = 4
NIESPAROWANY = 5

WERSJA = 1
MAKS_DANYCH = 18


def crc16(dane):
    crc = 0xFFFF
    for bajt in dane:
        crc ^= bajt << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021 if crc & 0x8000 else crc << 1) & 0xFFFF
    return crc


def na_bajty(wpisy):
    return b''.join([struct.pack('<BH', typ, sekundy) for typ, sekundy in wpisy])


def z_bajtow(dane):
    return [struct.unpack('<BH', dane[i:i + 3]) for i in range(0, len(dane), 3)]


class Odbiornik:
    """Składa ramki z bajtów przychodzących w dowolnych kawałkach."""

    def __init__(self):
        self._bufor = b''

    def wyczysc(self):
        self._bufor = b''

    def dodaj(self, dane):
        self._bufor += bytes(dane)
        ramki = []
        while len(self._bufor) >= 2:
            dlugosc = self._bufor[1]
            if dlugosc > MAKS_DANYCH:
                self._bufor = b''
                break
            if len(self._bufor) < 2 + dlugosc:
                break
            ramki.append((self._bufor[0], self._bufor[2:2 + dlugosc]))
            self._bufor = self._bufor[2 + dlugosc:]
        return ramki

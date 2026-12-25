# Trening i sparowane telefony w pamięci flash. Zostają po wyłączeniu zasilania.
import os
import struct
import minutnik as m
import protokol as p

PLIK_TRENINGU = 'trening.bin'
PLIK_TELEFONOW = 'telefony.bin'
MAKS_TELEFONOW = 8


class Pamiec:
    def __init__(self, folder=''):
        self._folder = folder

    def czytaj_trening(self):
        dane = self._czytaj(PLIK_TRENINGU)
        if len(dane) % 3:
            return []
        wpisy = p.z_bajtow(dane)
        return wpisy if m.poprawny(wpisy) else []

    def zapisz_trening(self, wpisy):
        self._zapisz(PLIK_TRENINGU, p.na_bajty(wpisy))

    def czytaj_telefony(self):
        dane = self._czytaj(PLIK_TELEFONOW)
        return [dane[i:i + 4] for i in range(0, len(dane), 4)]

    def dodaj_telefon(self, klucz):
        klucz = bytes(klucz)
        telefony = [t for t in self.czytaj_telefony() if t != klucz] + [klucz]
        self._zapisz(PLIK_TELEFONOW, b''.join(telefony[-MAKS_TELEFONOW:]))

    def _czytaj(self, nazwa):
        try:
            with open(self._folder + nazwa, 'rb') as plik:
                calosc = plik.read()
        except OSError:
            return b''
        if len(calosc) < 2 or struct.unpack('<H', calosc[-2:])[0] != p.crc16(calosc[:-2]):
            return b''
        return calosc[:-2]

    def _zapisz(self, nazwa, dane):
        # Najpierw nowy plik obok, potem zamiana. Zanik zasilania nie zniszczy starego.
        tymczasowy = self._folder + nazwa + '.nowy'
        with open(tymczasowy, 'wb') as plik:
            plik.write(dane + struct.pack('<H', p.crc16(dane)))
        try:
            os.rename(tymczasowy, self._folder + nazwa)
        except OSError:
            os.remove(self._folder + nazwa)
            os.rename(tymczasowy, self._folder + nazwa)

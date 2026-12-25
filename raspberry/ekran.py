# Rysuje zegar w terminalu na podstawie tego, co program wystawił na nóżki Pico.
import sys
from collections import deque
import machine
import piny

# Segmenty, które zapala 74LS47. Szóstka nie ma górnej kreski, a dziewiątka dolnej.
SEGMENTY = {0: 'abcdef', 1: 'bc', 2: 'abdeg', 3: 'abcdg', 4: 'bcfg',
            5: 'acdfg', 6: 'cdefg', 7: 'abc', 8: 'abcdefg', 9: 'abcfg', 15: ''}

CZERWONY, POMARANCZOWY, ZIELONY, SZARY, KONIEC = (
    '\x1b[91m', '\x1b[38;5;208m', '\x1b[92m', '\x1b[90m', '\x1b[0m')


def rysuj_cyfre(cyfra):
    s = SEGMENTY[cyfra]

    def poziomy(x):
        return '  ████  ' if x in s else ' ' * 8

    def pionowe(lewy, prawy):
        return ('██' if lewy in s else '  ') + '    ' + ('██' if prawy in s else '  ')

    return [poziomy('a')] + [pionowe('f', 'b')] * 2 + [poziomy('g')] + [pionowe('e', 'c')] * 2 + [poziomy('d')]


def rysuj_cyfry():
    """Siedem linii: dwie cyfry, dwukropek, dwie cyfry."""
    if machine.wypelnienie[piny.SCIEMNIACZ] == 65535:  # DIM wysoki = cyfry zgaszone
        cyfry = [15] * 4
    else:
        minuty, sekundy = machine.rejestry[-1]
        cyfry = [minuty >> 4, minuty & 15, sekundy >> 4, sekundy & 15]
    a, b, c, d = [rysuj_cyfre(x) for x in cyfry]
    kropka = '██' if machine.wypelnienie[piny.DWUKROPEK] else '  '
    dwukropek = [kropka if i in (2, 4) else '  ' for i in range(7)]
    return ['  '.join(linia) for linia in zip(a, b, dwukropek, c, d)]


def _lampka(numer, kolor, opis):
    return kolor + '● ' + opis + KONIEC if machine.nozki[numer] else SZARY + '○ ' + opis + KONIEC


class Ekran:
    def __init__(self):
        self._komunikaty = deque(maxlen=10)
        self._pokazane = None
        sys.stdout.write('\x1b[?25l\x1b[2J')  # bez kursora, czysty ekran

    def powiedz(self, tekst):
        self._komunikaty.extend(tekst.split('\n'))

    def rysuj(self):
        linie = ['', '  ' + _lampka(piny.POMARANCZOWA, POMARANCZOWY, 'opóźnienie')
                 + '    ' + _lampka(piny.ZIELONA, ZIELONY, 'przerwa')
                 + '    ' + ('♪ BIIIP' if machine.nozki[piny.BUZZER] else ''), '']
        linie += ['  ' + CZERWONY + linia + KONIEC for linia in rysuj_cyfry()]
        linie += ['', '  Ctrl+C wyłącza zegar.', '']
        linie += ['  ' + k for k in self._komunikaty]
        if linie != self._pokazane:
            self._pokazane = linie
            sys.stdout.write('\x1b[H' + ''.join(linia + '\x1b[K\n' for linia in linie) + '\x1b[J')
            sys.stdout.flush()

    def zamknij(self):
        sys.stdout.write('\x1b[?25h')
        sys.stdout.flush()

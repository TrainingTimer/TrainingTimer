# Cyfry (2 x 74HCT595 + 4 x 74LS47), dwukropek i dwie lampki.
from machine import Pin, PWM, SPI
import piny

PUSTA = 15  # 74LS47 dla kodu 15 gasi wszystkie segmenty


def cyfry_czasu(sekundy):
    minuty, sekundy = divmod(sekundy, 60)
    dziesiatki = minuty // 10
    return (dziesiatki if dziesiatki else PUSTA, minuty % 10, sekundy // 10, sekundy % 10)


def cyfry_liczby(liczba):
    return (liczba // 1000 % 10, liczba // 100 % 10, liczba // 10 % 10, liczba % 10)


class Wyswietlacz:
    def __init__(self, jasnosc=100):
        # Najpierw ciemno, żeby po włączeniu nie mignęły przypadkowe cyfry.
        self._sciemniacz = PWM(Pin(piny.SCIEMNIACZ, Pin.OUT, value=1), freq=1000, duty_u16=65535)
        self._dwukropek = PWM(Pin(piny.DWUKROPEK, Pin.OUT, value=0), freq=1000, duty_u16=0)
        self._zielona = Pin(piny.ZIELONA, Pin.OUT, value=0)
        self._pomaranczowa = Pin(piny.POMARANCZOWA, Pin.OUT, value=0)
        self._zatrzask = Pin(piny.ZATRZASK, Pin.OUT, value=0)
        self._spi = SPI(0, baudrate=1000000, polarity=0, phase=0,
                        sck=Pin(piny.SCK), mosi=Pin(piny.DANE))
        self._jasnosc = jasnosc
        self._pokazane = None
        self.pokaz((PUSTA, PUSTA, PUSTA, PUSTA), False)
        self._sciemniacz.duty_u16(65535 - 65535 * jasnosc // 100)

    def pokaz(self, cyfry, dwukropek, zielona=False, pomaranczowa=False):
        nowe = (cyfry, dwukropek, zielona, pomaranczowa)
        if nowe == self._pokazane:
            return
        self._pokazane = nowe
        a, b, c, d = cyfry
        self._spi.write(bytes((a << 4 | b, c << 4 | d)))  # minuty do U2, sekundy do U1
        self._zatrzask.value(1)
        self._zatrzask.value(0)
        self._dwukropek.duty_u16(65535 * self._jasnosc // 100 if dwukropek else 0)
        self._zielona.value(1 if zielona else 0)
        self._pomaranczowa.value(1 if pomaranczowa else 0)

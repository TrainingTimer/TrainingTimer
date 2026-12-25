# Dźwięki bez zatrzymywania programu. Liczby to na przemian: gra, cisza (ms).
from machine import Pin
import piny

WZORY = {
    'krotki': (150,),
    'dlugi': (800,),
    'koniec': (800, 300, 800, 300, 800),
}


class Buzzer:
    def __init__(self):
        self._pin = Pin(piny.BUZZER, Pin.OUT, value=0)
        self._wzor = ()
        self._zostalo = 0

    def graj(self, nazwa):
        self._wzor = WZORY[nazwa]
        self._nastepny_odcinek(True)

    def krok(self, ms):
        if self._zostalo > 0:
            self._zostalo -= ms
            if self._zostalo <= 0:
                self._nastepny_odcinek(not self._gra)

    def _nastepny_odcinek(self, gra):
        self._gra = gra and bool(self._wzor)
        self._pin.value(1 if self._gra else 0)
        self._zostalo = self._wzor[0] if self._wzor else 0
        self._wzor = self._wzor[1:]

# Udawany moduł machine z MicroPythona: zapamiętuje, co program zegara wystawił na nóżki.
from collections import deque

nozki = {}        # stan wyjść GPIO
wypelnienie = {}  # wypełnienie PWM 0–65535
rejestry = deque(maxlen=1)  # ostatni zapis do 74HCT595: minuty, sekundy


class Pin:
    OUT = 1

    def __init__(self, numer, tryb=None, value=None):
        self.numer = numer
        if value is not None:
            nozki[numer] = value

    def value(self, v):
        nozki[self.numer] = v


class PWM:
    def __init__(self, pin, freq, duty_u16):
        self._numer = pin.numer
        self.duty_u16(duty_u16)

    def duty_u16(self, d):
        assert 0 <= d <= 65535
        wypelnienie[self._numer] = d


class SPI:
    def __init__(self, *a, **k):
        pass

    def write(self, dane):
        rejestry.append(bytes(dane))

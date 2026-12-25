# Udawane moduły MicroPythona, żeby program zegara działał na komputerze.
import os
import sys
import types
import uuid

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'raspberry'))
from machine import nozki, wypelnienie, rejestry  # noqa: F401

ble = None


class UUID:
    def __init__(self, tekst):
        self._bajty = uuid.UUID(tekst).bytes[::-1]

    def __bytes__(self):
        return self._bajty


class BLE:
    def __init__(self):
        global ble
        ble = self
        self.powiadomienia = []
        self.oglasza = False
        self.bufor = b''
        self.rozlaczenia = 0

    def active(self, w): pass
    def config(self, **k): pass
    def irq(self, f): self.obsluga = f
    def gatts_register_services(self, u): return ((10, 11),)

    def gatts_set_buffer(self, h, n, dopisuj):
        assert h == 10 and dopisuj

    def gap_advertise(self, us, adv_data=None, resp_data=None):
        assert len(adv_data) <= 31 and len(resp_data) <= 31
        self.oglasza = True

    def gatts_read(self, h):
        dane, self.bufor = self.bufor, b''
        return dane

    def gatts_write(self, h, d): self.stan = d
    def gatts_notify(self, p, h, d): self.powiadomienia.append(d)

    def gap_disconnect(self, p):
        self.rozlaczenia += 1
        self.telefon_odszedl()

    # Ruchy telefonu
    def telefon_przyszedl(self):
        self.oglasza = False
        self.obsluga(1, (64, 0, b'\0' * 6))

    def telefon_odszedl(self): self.obsluga(2, (64, 0, b'\0' * 6))

    def telefon_pisze(self, dane):
        self.bufor += dane
        self.obsluga(3, (64, 10))


bluetooth = types.ModuleType('bluetooth')
bluetooth.UUID, bluetooth.BLE = UUID, BLE
sys.modules['bluetooth'] = bluetooth

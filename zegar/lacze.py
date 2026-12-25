# Bluetooth LE. Wi-Fi nie jest nigdzie włączane.
import bluetooth

NAZWA = 'Minutnik'
USLUGA = bluetooth.UUID('e9975f4b-fac6-4491-854d-44f60a413c00')
POLECENIA = bluetooth.UUID('3aaa59a2-ba5b-4e78-960b-19d11e4e5140')
STAN = bluetooth.UUID('b0d864f4-6461-43f9-9625-75ac81252d42')

_POLACZONO = 1
_ROZLACZONO = 2
_ZAPIS = 3
_ODCZYT_WOLNO = 0x0002
_ZAPIS_WOLNO = 0x0008
_POWIADOMIENIA = 0x0010


def _pole(typ, dane):
    return bytes((len(dane) + 1, typ)) + dane


class Lacze:
    def __init__(self):
        self._telefon = None
        self._dane = bytearray()
        self._zmiany = []
        self._ble = bluetooth.BLE()
        self._ble.active(True)
        self._ble.config(gap_name=NAZWA)
        self._ble.irq(self._zdarzenie)
        uslugi = ((USLUGA, ((POLECENIA, _ZAPIS_WOLNO),
                            (STAN, _ODCZYT_WOLNO | _POWIADOMIENIA))),)
        ((self._polecenia, self._stan),) = self._ble.gatts_register_services(uslugi)
        self._ble.gatts_set_buffer(self._polecenia, 256, True)
        self._oglaszaj()

    def _oglaszaj(self):
        self._ble.gap_advertise(
            250000,
            adv_data=_pole(0x01, b'\x06') + _pole(0x07, bytes(USLUGA)),
            resp_data=_pole(0x09, NAZWA.encode()))

    def _zdarzenie(self, kod, dane):
        if kod == _POLACZONO:
            self._telefon = dane[0]
            self._zmiany.append(True)
        elif kod == _ROZLACZONO:
            self._telefon = None
            self._zmiany.append(False)
            self._oglaszaj()
        elif kod == _ZAPIS and dane[1] == self._polecenia:
            self._dane.extend(self._ble.gatts_read(self._polecenia))

    def zmiany(self):
        """Lista: True = telefon się połączył, False = rozłączył."""
        zmiany, self._zmiany = self._zmiany, []
        return zmiany

    def odbierz(self):
        dane, self._dane = self._dane, bytearray()
        return bytes(dane)

    def wyslij_stan(self, stan):
        self._ble.gatts_write(self._stan, stan)
        if self._telefon is not None:
            try:
                self._ble.gatts_notify(self._telefon, self._stan, stan)
            except OSError:
                pass  # telefon rozłączył się w tej samej chwili

    def rozlacz(self):
        if self._telefon is not None:
            self._ble.gap_disconnect(self._telefon)

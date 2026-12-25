# Raspberry Pi udaje zegar: ten sam program co w Pico, prawdziwy Bluetooth, cyfry na ekranie.
# Uruchomienie: python3 udawany_zegar.py
import os
import sys
import time

TU = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [TU, os.path.join(TU, '..', 'zegar')]
sys.dont_write_bytecode = True

try:
    from dbus.mainloop.glib import DBusGMainLoop
    from gi.repository import GLib
except ImportError:
    sys.exit('Brakuje dwóch bibliotek. Zainstaluj je poleceniem:\n'
             '  sudo apt install python3-dbus python3-gi')

import bluetooth
import protokol as p
from ekran import Ekran
from zegar import Zegar

DANE = os.path.join(TU, 'dane', '')  # trening i sparowane telefony, w Pico pamięć flash

POLECENIA = {p.WITAJ: 'powitanie', p.PIN: 'PIN', p.POCZATEK: 'początek treningu', p.WPISY: 'wpisy',
             p.ZAPISZ: 'zapisz trening', p.START: 'start', p.PAUZA: 'pauza',
             p.NASTEPNY: 'następny', p.OD_POCZATKU: 'od początku'}
WYNIKI = {p.OK: 'OK', p.POTRZEBNY_PIN: 'potrzebny PIN', p.ZLY_PIN: 'zły PIN',
          p.BLEDNE_DANE: 'błędne dane', p.ZAJETY: 'zegar zajęty odliczaniem',
          p.NIESPAROWANY: 'telefon niesparowany'}


def opisuj_polecenia(sterownik, powiedz):
    wykonaj = sterownik.polecenie

    def polecenie(kod, dane):
        wykonaj(kod, dane)
        wynik = sterownik.stan()[2]
        powiedz('Telefon: %s → %s' % (POLECENIA.get(kod, 'nieznane 0x%02x' % kod), WYNIKI[wynik]))

    sterownik.polecenie = polecenie


def main():
    DBusGMainLoop(set_as_default=True)
    os.makedirs(DANE, exist_ok=True)
    petla = GLib.MainLoop()
    ekran = Ekran()
    bluetooth.powiedz = ekran.powiedz
    blad = []
    try:
        zegar = Zegar(DANE)
        opisuj_polecenia(zegar.sterownik, ekran.powiedz)
        poprzednio = time.monotonic_ns() // 1000000

        def krok():
            nonlocal poprzednio
            try:
                teraz = time.monotonic_ns() // 1000000
                zegar.krok(teraz - poprzednio)
                poprzednio = teraz
                ekran.rysuj()
            except Exception as b:  # GLib tylko wypisałby błąd, a zegar stanąłby bez słowa
                blad.append(b)
                petla.quit()
            return True

        GLib.timeout_add(10, krok)
        try:
            petla.run()
        except KeyboardInterrupt:
            pass
        zegar.lacze.rozlacz()
        zegar.lacze._ble.szyna.flush()
    except bluetooth.BladBluetooth as b:
        sys.exit(str(b))
    finally:
        ekran.zamknij()
    if blad:
        raise blad[0]


if __name__ == '__main__':
    main()

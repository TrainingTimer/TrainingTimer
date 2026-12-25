# Uruchomienie w Linuksie z głównego folderu repozytorium: python3 testy/test_raspberry.py
# Prawdziwy udawany_zegar.py rozmawia przez prawdziwy D-Bus z udawanym BlueZ. Bluetooth nie jest potrzebny.
import os
import re
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time
import unittest

import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib

TU = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(TU, '..')
sys.path[:0] = [os.path.join(SRC, 'raspberry'), os.path.join(SRC, 'zegar')]
sys.dont_write_bytecode = True
import protokol as p
from ekran import SEGMENTY

ADAPTER = '/org/bluez/hci0'
KLAWIATURA = ADAPTER + '/dev_AA'
TELEFON = ADAPTER + '/dev_BB'
DRUGI = ADAPTER + '/dev_CC'
WLASCIWOSCI = 'org.freedesktop.DBus.Properties'
CECHA = 'org.bluez.GattCharacteristic1'
KLUCZ = b'\x01\x02\x03\x04'

SZYNA = '''<busconfig><type>system</type><listen>unix:path=%s</listen><policy context="default">
<allow send_destination="*" eavesdrop="true"/><allow eavesdrop="true"/><allow own="*"/></policy></busconfig>'''


class BlueZ(dbus.service.Object):
    """Udaje usługę bluetoothd z jednym adapterem."""

    def __init__(self, szyna):
        self.nazwa = dbus.service.BusName('org.bluez', szyna)
        super().__init__(szyna, '/')
        self.adapter = Adapter(szyna)
        self.urzadzenia = [Urzadzenie(szyna, s) for s in (KLAWIATURA, TELEFON, DRUGI)]

    @dbus.service.method('org.freedesktop.DBus.ObjectManager', out_signature='a{oa{sa{sv}}}')
    def GetManagedObjects(self):
        pusty = dbus.Dictionary(signature='sv')
        return {'/org/bluez': {'org.bluez.AgentManager1': pusty},
                ADAPTER: {'org.bluez.Adapter1': pusty, 'org.bluez.GattManager1': pusty,
                          'org.bluez.LEAdvertisingManager1': pusty}}

    @dbus.service.signal('org.freedesktop.DBus.ObjectManager', signature='oas')
    def InterfacesRemoved(self, sciezka, interfejsy):
        pass


class Adapter(dbus.service.Object):
    def __init__(self, szyna):
        super().__init__(szyna, ADAPTER)
        self.wlaczony = False
        self.program = self.ogloszenie = None
        self.ile_ogloszen = 0

    @dbus.service.method(WLASCIWOSCI, in_signature='ssv', message_keyword='m')
    def Set(self, interfejs, nazwa, wartosc, m=None):
        assert m.get_signature() == 'ssv'  # prawdziwy BlueZ odrzuca inne typy
        assert (interfejs, nazwa) == ('org.bluez.Adapter1', 'Powered')
        self.wlaczony = bool(wartosc)

    @dbus.service.method('org.bluez.GattManager1', in_signature='oa{sv}', sender_keyword='kto',
                         message_keyword='m')
    def RegisterApplication(self, sciezka, opcje, kto=None, m=None):
        assert m.get_signature() == 'oa{sv}'
        self.program = (kto, sciezka)

    @dbus.service.method('org.bluez.LEAdvertisingManager1', in_signature='oa{sv}', sender_keyword='kto',
                         message_keyword='m')
    def RegisterAdvertisement(self, sciezka, opcje, kto=None, m=None):
        assert m.get_signature() == 'oa{sv}'
        assert self.ogloszenie is None, 'drugie ogłoszenie naraz'
        self.ogloszenie = (kto, sciezka)
        self.ile_ogloszen += 1

    @dbus.service.method('org.bluez.LEAdvertisingManager1', in_signature='o', message_keyword='m')
    def UnregisterAdvertisement(self, sciezka, m=None):
        assert m.get_signature() == 'o'
        assert self.ogloszenie[1] == sciezka
        self.ogloszenie = None


class Urzadzenie(dbus.service.Object):
    def __init__(self, szyna, sciezka):
        super().__init__(szyna, sciezka)
        self.rozlaczenia = 0

    @dbus.service.method('org.bluez.Device1')
    def Disconnect(self):
        self.rozlaczenia += 1
        self.polaczone(False)

    @dbus.service.signal(WLASCIWOSCI, signature='sa{sv}as')
    def PropertiesChanged(self, interfejs, zmienione, uniewaznione):
        pass

    def polaczone(self, tak):
        self.PropertiesChanged('org.bluez.Device1', {'Connected': dbus.Boolean(tak)}, [])


class Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.mkdtemp()
        gniazdo = os.path.join(cls.folder, 'szyna')
        with open(os.path.join(cls.folder, 'szyna.conf'), 'w') as plik:
            plik.write(SZYNA % gniazdo)
        cls.demon = subprocess.Popen(['dbus-daemon', '--nofork', '--config-file', plik.name])
        while not os.path.exists(gniazdo):
            time.sleep(0.02)
        os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = 'unix:path=' + gniazdo
        DBusGMainLoop(set_as_default=True)
        cls.szyna = dbus.SystemBus()
        cls.bluez = BlueZ(cls.szyna)

    @classmethod
    def tearDownClass(cls):
        cls.demon.terminate()
        cls.demon.wait()
        shutil.rmtree(cls.folder)

    def setUp(self):
        # Kopia programu, żeby testy nie ruszały zapisanego treningu użytkownika.
        self.kopia = tempfile.mkdtemp()
        for nazwa in ('raspberry', 'zegar'):
            shutil.copytree(os.path.join(SRC, nazwa), os.path.join(self.kopia, nazwa),
                            ignore=shutil.ignore_patterns('dane', '__pycache__'))
        self.adapter = self.bluez.adapter
        self.wlacz()

    def tearDown(self):
        if self.program.poll() is None:
            self.wylacz()
        shutil.rmtree(self.kopia)

    def wlacz(self):
        self.adapter.ogloszenie = self.adapter.program = None
        self.ekran_plik = os.path.join(self.kopia, 'ekran.txt')
        with open(self.ekran_plik, 'wb') as plik:
            self.program = subprocess.Popen(
                [sys.executable, os.path.join(self.kopia, 'raspberry', 'udawany_zegar.py')],
                stdout=plik, stderr=subprocess.STDOUT)
        self.czekaj(lambda: self.adapter.program and self.adapter.ogloszenie)
        nazwa, sciezka = self.adapter.program
        obiekty = self.pytaj(nazwa, sciezka, 'org.freedesktop.DBus.ObjectManager', 'GetManagedObjects')
        self.obiekty = obiekty
        self.nazwa = nazwa
        self.cechy = {str(i[CECHA]['UUID'])[:8]: s for s, i in obiekty.items() if CECHA in i}
        self.powiadomienia = []

    def wylacz(self):
        self.program.send_signal(signal.SIGINT)
        self.czekaj(lambda: self.program.poll() is not None)

    def czekaj(self, warunek, sekundy=5):
        koniec = time.monotonic() + sekundy
        while not warunek():
            self.assertLess(time.monotonic(), koniec, 'za długo: ' + self.ekran()[-1500:])
            GLib.MainContext.default().iteration(False)
            time.sleep(0.002)

    def pytaj(self, nazwa, sciezka, interfejs, metoda, *dane):
        """Wywołanie bez blokowania, bo program może w tym czasie pytać nasz BlueZ."""
        wynik = []
        self.szyna.get_object(nazwa, sciezka, introspect=False).get_dbus_method(metoda, interfejs)(
            *dane, reply_handler=lambda *w: wynik.append(w), error_handler=lambda b: wynik.append(b))
        self.czekaj(lambda: wynik)
        if isinstance(wynik[0], Exception):
            raise wynik[0]
        return wynik[0][0] if wynik[0] else None

    def ekran(self):
        with open(self.ekran_plik, encoding='utf-8', errors='ignore') as plik:
            klatki = plik.read().split('\x1b[J')[:-1]  # bez klatki zapisanej do połowy
        return re.sub(r'\x1b\[[0-9;?]*[A-Za-z]', '', klatki[-1]) if klatki else ''

    def cyfry(self):
        """Odczytuje cyfry z narysowanych segmentów."""
        linie = [linia[2:].ljust(50) for linia in (self.ekran() + '\n' * 10).split('\n')[3:10]]
        wynik = ''
        for x in (0, 10, 24, 34):
            blok = [linia[x:x + 8] for linia in linie]
            zapalone = {'a': blok[0][3], 'f': blok[1][0], 'b': blok[1][7], 'g': blok[3][3],
                        'e': blok[4][0], 'c': blok[4][7], 'd': blok[6][3]}
            segmenty = ''.join(sorted(s for s, znak in zapalone.items() if znak == '█'))
            cyfra = next(c for c, s in SEGMENTY.items() if s == segmenty)
            wynik += ' ' if cyfra == 15 else str(cyfra)
        return wynik

    # Telefon

    def czytaj(self, urzadzenie=TELEFON):
        opcje = dbus.Dictionary({'device': dbus.ObjectPath(urzadzenie), 'mtu': dbus.UInt16(517),
                                 'link': 'LE'}, signature='sv')
        return bytes(self.pytaj(self.nazwa, self.cechy['b0d864f4'], CECHA, 'ReadValue', opcje))

    def pisz(self, bajty, urzadzenie=TELEFON):
        opcje = dbus.Dictionary({'device': dbus.ObjectPath(urzadzenie), 'type': 'request'}, signature='sv')
        self.pytaj(self.nazwa, self.cechy['3aaa59a2'], CECHA, 'WriteValue',
                   dbus.Array(bajty, signature='y'), opcje)

    def polacz(self):
        self.szyna.add_signal_receiver(
            lambda i, z, u: self.powiadomienia.append(bytes(z['Value'])), 'PropertiesChanged',
            WLASCIWOSCI, self.nazwa, self.cechy['b0d864f4'])
        self.pytaj(self.nazwa, self.cechy['b0d864f4'], CECHA, 'StartNotify')
        return self.czytaj()

    def ramka(self, kod, dane=b''):
        licznik = self.czytaj()[3]
        self.pisz(bytes((kod, len(dane))) + dane)
        self.czekaj(lambda: self.powiadomienia and self.powiadomienia[-1][3] == (licznik + 1) & 255)
        return self.powiadomienia[-1][2]

    def sparuj(self):
        self.polacz()
        if self.ramka(p.WITAJ, KLUCZ) == p.POTRZEBNY_PIN:
            self.czekaj(lambda: re.fullmatch('[0-9]{4}', self.cyfry()))
            self.assertEqual(self.ramka(p.PIN, struct.pack('<H', int(self.cyfry())) + KLUCZ), p.OK)

    def wyslij(self, wpisy):
        dane = p.na_bajty(wpisy)
        self.assertEqual(self.ramka(p.POCZATEK, struct.pack('<BH', len(wpisy), p.crc16(dane))), p.OK)
        for i in range(0, len(wpisy), 5):
            self.assertEqual(self.ramka(p.WPISY, bytes((i,)) + dane[i * 3:i * 3 + 15]), p.OK)
        self.assertEqual(self.ramka(p.ZAPISZ), p.OK)

    # Testy

    def test_co_widzi_telefon(self):
        self.assertTrue(self.adapter.wlaczony)
        nazwa, sciezka = self.adapter.ogloszenie
        o = self.pytaj(nazwa, sciezka, WLASCIWOSCI, 'GetAll', 'org.bluez.LEAdvertisement1')
        self.assertEqual(o, {'Type': 'peripheral', 'LocalName': 'Minutnik', 'Discoverable': True,
                             'ServiceUUIDs': ['e9975f4b-fac6-4491-854d-44f60a413c00']})
        usluga, = [s for s, i in self.obiekty.items() if 'org.bluez.GattService1' in i]
        self.assertEqual(self.obiekty[usluga]['org.bluez.GattService1'],
                         {'UUID': 'e9975f4b-fac6-4491-854d-44f60a413c00', 'Primary': True})
        flagi = {}
        for sciezka in self.cechy.values():
            c = self.obiekty[sciezka][CECHA]
            self.assertIsInstance(c['Service'], dbus.ObjectPath)
            self.assertEqual(c['Service'], usluga)
            flagi[str(c['UUID'])] = list(c['Flags'])
        self.assertEqual(flagi, {'3aaa59a2-ba5b-4e78-960b-19d11e4e5140': ['write'],
                                 'b0d864f4-6461-43f9-9625-75ac81252d42': ['read', 'notify']})

    def test_caly_trening(self):
        self.assertEqual(len(self.polacz()), 12)
        self.czekaj(lambda: self.adapter.ogloszenie is None)  # połączony zegar się nie ogłasza
        self.sparuj()
        self.wyslij([(2, 2), (0, 3), (1, 3)] + [(0, 60 + i) for i in range(9)])
        self.czekaj(lambda: self.cyfry() == ' 002')
        self.ramka(p.START)
        self.czekaj(lambda: '● opóźnienie' in self.ekran())
        start = time.monotonic()
        self.czekaj(lambda: self.cyfry() == ' 003')
        self.assertIn('○ opóźnienie', self.ekran())
        self.czekaj(lambda: '● przerwa' in self.ekran())
        self.assertAlmostEqual(time.monotonic() - start, 5, delta=0.3)
        self.assertIn('♪ BIIIP', self.ekran())
        self.czekaj(lambda: self.powiadomienia[-1][4] == 2)
        self.ramka(p.PAUZA)
        self.assertEqual(self.powiadomienia[-1][1], 3)

    def test_pamiec_po_wylaczeniu(self):
        ile = self.bluez.urzadzenia[1].rozlaczenia
        self.sparuj()
        self.wyslij([(0, 96)])
        self.wylacz()
        self.assertEqual(self.program.returncode, 0)
        self.czekaj(lambda: self.bluez.urzadzenia[1].rozlaczenia == ile + 1)
        self.wlacz()
        self.czekaj(lambda: self.cyfry() == ' 136')
        self.polacz()
        self.assertEqual(self.ramka(p.WITAJ, KLUCZ), p.OK)

    def test_drugi_telefon_i_klawiatura(self):
        self.sparuj()
        with self.assertRaises(dbus.DBusException) as blad:
            self.pisz(b'\x20\x00', DRUGI)
        self.assertEqual(blad.exception.get_dbus_name(), 'org.bluez.Error.NotPermitted')
        self.bluez.urzadzenia[0].polaczone(False)  # odłączenie klawiatury nie dotyczy zegara
        self.bluez.urzadzenia[2].polaczone(False)
        self.assertEqual(self.ramka(p.START), p.OK)

    def test_rozlaczenie_i_powrot(self):
        for zerwij in (lambda: self.bluez.urzadzenia[1].polaczone(False),
                       lambda: self.bluez.InterfacesRemoved(TELEFON, ['org.bluez.Device1'])):
            ile = self.adapter.ile_ogloszen
            self.sparuj()
            zerwij()
            self.czekaj(lambda: self.adapter.ogloszenie)  # znowu widoczny
            self.assertEqual(self.adapter.ile_ogloszen, ile + 1)
            self.assertIn('Telefon się rozłączył.', self.ekran())

    def test_piec_zlych_pinow_rozlacza(self):
        ile = self.bluez.urzadzenia[1].rozlaczenia
        self.polacz()
        self.ramka(p.WITAJ, KLUCZ)
        self.czekaj(lambda: re.fullmatch('[0-9]{4}', self.cyfry()))
        zly = 1000 + (int(self.cyfry()) - 999) % 9000
        for _ in range(5):
            self.pisz(bytes((p.PIN, 6)) + struct.pack('<H', zly) + KLUCZ)
        self.czekaj(lambda: self.bluez.urzadzenia[1].rozlaczenia == ile + 1)
        self.czekaj(lambda: self.adapter.ogloszenie)


if __name__ == '__main__':
    unittest.main()

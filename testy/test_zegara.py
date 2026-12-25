# Uruchomienie z głównego folderu repozytorium: python testy/test_zegara.py
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

TU = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [TU, os.path.join(TU, '..', 'zegar')]
sys.dont_write_bytecode = True
import udawany_sprzet as sprzet
import minutnik as m
import piny
import protokol as p
from zegar import Zegar

KLUCZ = b'\x01\x02\x03\x04'


def ramki_z_aplikacji(wpisy):
    wynik = subprocess.run(['node', os.path.join(TU, 'ramki.js'), json.dumps(wpisy)],
                           capture_output=True, text=True, check=True).stdout
    return json.loads(wynik)


class Test(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp() + os.sep
        self.wlacz()

    def tearDown(self):
        shutil.rmtree(self.folder)

    def wlacz(self):
        sprzet.rejestry.clear()
        self.z = Zegar(self.folder)
        self.ble = sprzet.ble
        self.z.krok(10)

    def ramka(self, kod, dane=b''):
        return self.surowa(bytes((kod, len(dane))) + dane)

    def surowa(self, bajty):
        self.ble.telefon_pisze(bajty)
        self.z.krok(0)
        return self.ble.powiadomienia[-1][2]

    def sparuj(self):
        self.ble.telefon_przyszedl()
        self.z.krok(0)
        wynik = self.ramka(p.WITAJ, KLUCZ)
        if wynik == p.POTRZEBNY_PIN:
            wynik = self.ramka(p.PIN, struct.pack('<H', self.z.sterownik.pin) + KLUCZ)
        self.assertEqual(wynik, p.OK)

    def wyslij(self, wpisy):
        return [self.surowa(bytes.fromhex(r)) for r in ramki_z_aplikacji(wpisy)['ramki']]

    def cyfry(self):
        b = sprzet.rejestry[-1]
        return ''.join(' ' if c == 15 else str(c) for c in (b[0] >> 4, b[0] & 15, b[1] >> 4, b[1] & 15))

    def lampki(self):
        return sprzet.nozki[piny.ZIELONA], sprzet.nozki[piny.POMARANCZOWA]

    def czekaj(self, ms, krok=10):
        for _ in range(ms // krok):
            self.z.krok(krok)

    def test_crc_zgodne_ze_wzorcem_i_aplikacja(self):
        self.assertEqual(p.crc16(b'123456789'), 0x29B1)
        self.assertEqual(ramki_z_aplikacji([[0, 1]])['crc'], 0x29B1)

    def test_ramki_z_aplikacji_mieszcza_sie_w_20_bajtach(self):
        for r in ramki_z_aplikacji([[i % 2, 5999] for i in range(100)])['ramki']:
            self.assertLessEqual(len(r) // 2, 20)

    def test_caly_trening_od_aplikacji_do_cyfr(self):
        self.sparuj()
        self.assertEqual(set(self.wyslij([[0, 180], [1, 60], [0, 5]])), {p.OK})
        self.assertEqual(self.cyfry(), ' 300')
        self.ramka(p.START)
        self.czekaj(1000)
        self.assertEqual(self.cyfry(), ' 259')
        self.assertEqual(sprzet.nozki[piny.ZIELONA], 0)
        self.czekaj(179000)
        self.assertEqual(self.cyfry(), ' 100')
        self.assertEqual(sprzet.nozki[piny.ZIELONA], 1)
        self.assertEqual(sprzet.nozki[piny.BUZZER], 1)
        self.czekaj(60000)
        self.assertEqual(self.cyfry(), ' 005')
        self.assertEqual(sprzet.nozki[piny.ZIELONA], 0)
        self.czekaj(5000)
        self.assertEqual(self.z.minutnik.stan, m.KONIEC)
        self.assertEqual(self.cyfry(), ' 000')
        self.czekaj(4000)
        self.assertEqual(sprzet.nozki[piny.BUZZER], 0)

    def test_opoznienie_przed_startem(self):
        self.sparuj()
        self.assertEqual(set(self.wyslij([[2, 10], [0, 180], [1, 60]])), {p.OK})
        self.assertEqual((self.cyfry(), self.lampki()), (' 010', (0, 0)))
        self.assertEqual(self.ble.stan[7], 3)  # sparowany + trening z opóźnieniem
        self.ramka(p.START)
        self.assertEqual(self.lampki(), (0, 1))
        self.czekaj(4000)
        self.ramka(p.PAUZA)
        self.assertEqual((self.cyfry(), self.lampki()), (' 006', (0, 1)))
        self.ramka(p.START)
        self.czekaj(6000)
        self.assertEqual((self.cyfry(), self.lampki()), (' 300', (0, 0)))
        self.assertEqual(sprzet.nozki[piny.BUZZER], 1)
        self.czekaj(180000)
        self.assertEqual((self.cyfry(), self.lampki()), (' 100', (1, 0)))
        self.ramka(p.OD_POCZATKU)
        self.assertEqual((self.cyfry(), self.lampki()), (' 010', (0, 0)))
        self.wlacz()
        self.assertEqual(self.cyfry(), ' 010')

    def test_opoznienie_tylko_na_poczatku(self):
        self.sparuj()
        self.assertEqual(self.wyslij([[0, 180], [2, 10]])[-1], p.BLEDNE_DANE)
        self.assertEqual(self.wyslij([[3, 10]])[-1], p.BLEDNE_DANE)

    def test_sto_wpisow_i_zakresy(self):
        self.sparuj()
        wpisy = [[i % 2, 5999 - i] for i in range(100)]
        self.assertEqual(set(self.wyslij(wpisy)), {p.OK})
        self.assertEqual([list(w) for w in self.z.minutnik.wpisy], wpisy)
        self.assertEqual(self.cyfry(), '9959')

    def test_dzwieki_bip_bip_biiip(self):
        t = m.Minutnik()
        t.wczytaj([(0, 4), (1, 3)])
        t.start()
        self.assertEqual([t.krok(1000) for _ in range(7)],
                         [[], ['krotki'], ['krotki'], ['dlugi'], ['krotki'], ['krotki'], ['koniec']])

    def test_opoznienia_petli_nie_kumuluja_sie(self):
        t = m.Minutnik()
        t.wczytaj([(0, 10)] * 30)
        t.start()
        for _ in range(299999 // 37):
            t.krok(37)
        self.assertEqual(t.stan, m.ODLICZA)
        t.krok(40)
        self.assertEqual(t.stan, m.KONIEC)

    def test_trening_i_telefon_zostaja_po_wylaczeniu(self):
        self.sparuj()
        self.wyslij([[1, 90]])
        self.wlacz()
        self.assertEqual(self.cyfry(), ' 130')
        self.ble.telefon_przyszedl()
        self.z.krok(0)
        self.assertEqual(self.ramka(p.WITAJ, KLUCZ), p.OK)

    def test_uszkodzony_plik_jest_pomijany(self):
        self.sparuj()
        self.wyslij([[0, 30]])
        with open(self.folder + 'trening.bin', 'r+b') as f:
            f.write(b'\x01')
        self.wlacz()
        self.assertEqual(self.z.minutnik.stan, m.BRAK)

    def test_bez_pinu_nic_nie_dziala(self):
        self.ble.telefon_przyszedl()
        self.z.krok(0)
        self.assertEqual(self.ramka(p.START), p.NIESPAROWANY)
        self.assertEqual(self.ramka(p.WITAJ, KLUCZ), p.POTRZEBNY_PIN)
        pin = self.z.sterownik.pin
        self.assertEqual(self.cyfry(), str(pin))
        zly = struct.pack('<H', 1000 + (pin - 999) % 9000) + KLUCZ
        for _ in range(5):
            self.ramka(p.PIN, zly)
        self.assertEqual(self.ble.rozlaczenia, 1)
        self.z.krok(10)
        self.assertIsNone(self.z.sterownik.pin)
        self.assertTrue(self.ble.oglasza)

    def test_niesparowany_telefon_odpada_po_minucie(self):
        self.ble.telefon_przyszedl()
        self.czekaj(59000)
        self.assertEqual(self.ble.rozlaczenia, 0)
        self.czekaj(1100)
        self.assertEqual(self.ble.rozlaczenia, 1)

    def test_trening_trwa_po_rozlaczeniu_telefonu(self):
        self.sparuj()
        self.wyslij([[0, 60]])
        self.ramka(p.START)
        self.ble.telefon_odszedl()
        self.czekaj(10000)
        self.assertEqual(self.cyfry(), ' 050')

    def test_nie_mozna_podmienic_treningu_podczas_odliczania(self):
        self.sparuj()
        self.wyslij([[0, 60]])
        self.ramka(p.START)
        self.assertIn(p.ZAJETY, self.wyslij([[0, 10]]))
        self.assertEqual(self.z.minutnik.wpisy, [(0, 60)])

    def test_obcy_telefon_nie_zaslania_treningu_pinem(self):
        self.sparuj()
        self.wyslij([[0, 60]])
        self.ramka(p.START)
        self.ble.telefon_odszedl()
        self.ble.telefon_przyszedl()
        self.z.krok(0)
        self.assertEqual(self.ramka(p.WITAJ, b'obcy'), p.ZAJETY)
        self.assertIsNone(self.z.sterownik.pin)

    def test_bledne_dane_nie_psuja_treningu(self):
        self.sparuj()
        self.wyslij([[0, 60]])
        ramki = [bytes.fromhex(r) for r in ramki_z_aplikacji([[0, 10], [1, 20]])['ramki']]
        zepsuta = ramki[1][:-1] + bytes((ramki[1][-1] ^ 1,))
        self.assertEqual([self.surowa(r) for r in (ramki[0], zepsuta, ramki[2])][-1], p.BLEDNE_DANE)
        self.assertEqual(self.ramka(p.POCZATEK, b'\x00\x00\x00'), p.BLEDNE_DANE)
        self.assertEqual(self.ramka(p.WPISY, b'\x05\x00\x01\x00'), p.BLEDNE_DANE)
        self.assertEqual(self.ramka(0x7F), p.BLEDNE_DANE)
        self.assertEqual(self.z.minutnik.wpisy, [(0, 60)])

    def test_ramki_w_kawalkach_i_sklejone(self):
        o = p.Odbiornik()
        self.assertEqual(o.dodaj(b'\x20'), [])
        self.assertEqual(o.dodaj(b'\x00\x01\x04ab'), [(0x20, b'')])
        self.assertEqual(o.dodaj(b'cd\x21\x00'), [(1, b'abcd'), (0x21, b'')])
        self.assertEqual(o.dodaj(b'\x01\xff'), [])
        self.assertEqual(o.dodaj(b'\x20\x00'), [(0x20, b'')])

    def test_jasnosc(self):
        self.assertEqual(sprzet.wypelnienie[piny.SCIEMNIACZ], 0)  # niski = pełna jasność
        self.sparuj()
        self.wyslij([[0, 30]])
        self.assertEqual(sprzet.wypelnienie[piny.DWUKROPEK], 65535)

    def test_sterowanie(self):
        self.sparuj()
        self.wyslij([[0, 30], [1, 20]])
        self.ramka(p.START)
        self.czekaj(5000)
        self.ramka(p.PAUZA)
        self.czekaj(5000)
        self.assertEqual(self.cyfry(), ' 025')
        self.ramka(p.NASTEPNY)
        self.assertEqual(self.cyfry(), ' 020')
        self.assertEqual(sprzet.nozki[piny.ZIELONA], 1)
        self.ramka(p.OD_POCZATKU)
        self.assertEqual((self.cyfry(), sprzet.nozki[piny.ZIELONA]), (' 030', 0))
        self.ramka(p.NASTEPNY)
        self.ramka(p.NASTEPNY)
        self.assertEqual(self.z.minutnik.stan, m.KONIEC)
        self.ramka(p.START)
        self.assertEqual((self.z.minutnik.stan, self.cyfry()), (m.ODLICZA, ' 030'))


if __name__ == '__main__':
    unittest.main()

# Moduł bluetooth z MicroPythona odtworzony na Raspberry Pi OS (BlueZ przez D-Bus).
# Jest tu tylko to, czego używa ../zegar/lacze.py.
import uuid
import dbus
import dbus.service

BLUEZ = 'org.bluez'
ADAPTER = 'org.bluez.Adapter1'
URZADZENIE = 'org.bluez.Device1'
MENEDZER_USLUG = 'org.bluez.GattManager1'
MENEDZER_OGLOSZEN = 'org.bluez.LEAdvertisingManager1'
USLUGA = 'org.bluez.GattService1'
CECHA = 'org.bluez.GattCharacteristic1'
OGLOSZENIE = 'org.bluez.LEAdvertisement1'
WLASCIWOSCI = 'org.freedesktop.DBus.Properties'
OBIEKTY = 'org.freedesktop.DBus.ObjectManager'

KORZEN = '/minutnik'
FLAGI = {0x0002: 'read', 0x0008: 'write', 0x0010: 'notify'}

powiedz = print  # komunikaty dla człowieka, udawany_zegar.py kieruje je na ekran


class BladBluetooth(Exception):
    pass


class OdmowaDlaDrugiegoTelefonu(dbus.DBusException):
    _dbus_error_name = 'org.bluez.Error.NotPermitted'


class UUID:
    def __init__(self, tekst):
        self.tekst = tekst

    def __bytes__(self):
        return uuid.UUID(self.tekst).bytes[::-1]


def _bajty(dane):
    return dbus.Array(dane, signature='y')


class _Obiekt(dbus.service.Object):
    """Obiekt z właściwościami, które czyta BlueZ."""

    def __init__(self, szyna, sciezka, interfejs, wlasciwosci):
        super().__init__(szyna, sciezka)
        self.sciezka = dbus.ObjectPath(sciezka)
        self.interfejs = interfejs
        self.wlasciwosci = wlasciwosci

    @dbus.service.method(WLASCIWOSCI, in_signature='s', out_signature='a{sv}')
    def GetAll(self, interfejs):
        return self.wlasciwosci if interfejs == self.interfejs else {}

    @dbus.service.method(WLASCIWOSCI, in_signature='ss', out_signature='v')
    def Get(self, interfejs, nazwa):
        return self.GetAll(interfejs)[nazwa]

    @dbus.service.signal(WLASCIWOSCI, signature='sa{sv}as')
    def PropertiesChanged(self, interfejs, zmienione, uniewaznione):
        pass


class _Program(dbus.service.Object):
    """Spis usług i cech, o który pyta BlueZ przy rejestracji."""

    def __init__(self, szyna):
        super().__init__(szyna, KORZEN)
        self.obiekty = []

    @dbus.service.method(OBIEKTY, out_signature='a{oa{sa{sv}}}')
    def GetManagedObjects(self):
        return {o.sciezka: {o.interfejs: o.wlasciwosci} for o in self.obiekty}


class _Ogloszenie(_Obiekt):
    @dbus.service.method(OGLOSZENIE, in_signature='', out_signature='')
    def Release(self):
        pass


class _Cecha(_Obiekt):
    def __init__(self, ble, sciezka, usluga, cecha_uuid, flagi):
        super().__init__(ble.szyna, sciezka, CECHA, {
            'UUID': cecha_uuid.tekst,
            'Service': usluga,
            'Flags': dbus.Array([n for bit, n in FLAGI.items() if flagi & bit], signature='s'),
        })
        self._ble = ble
        self.wartosc = b''
        self.dopisuj = False
        self.powiadamia = False

    @dbus.service.method(CECHA, in_signature='a{sv}', out_signature='ay')
    def ReadValue(self, opcje):
        self._ble.odezwal_sie(opcje)
        return _bajty(self.wartosc[int(opcje.get('offset', 0)):])

    @dbus.service.method(CECHA, in_signature='aya{sv}', out_signature='')
    def WriteValue(self, wartosc, opcje):
        self._ble.odezwal_sie(opcje)
        self.wartosc = (self.wartosc if self.dopisuj else b'') + bytes(wartosc)
        self._ble.zapisano(self)

    @dbus.service.method(CECHA, in_signature='', out_signature='')
    def StartNotify(self):
        self.powiadamia = True

    @dbus.service.method(CECHA, in_signature='', out_signature='')
    def StopNotify(self):
        self.powiadamia = False


class BLE:
    def __init__(self):
        self._obsluga = None
        self._telefon = None  # ścieżka telefonu w BlueZ
        self._cechy = []
        self._ogloszenie = None
        self._oglasza = False
        try:
            self.szyna = dbus.SystemBus()
            obiekty = self._zdalny('/', OBIEKTY).GetManagedObjects()
        except dbus.DBusException as blad:
            raise BladBluetooth('Usługa Bluetooth nie odpowiada. Uruchom ją poleceniem:\n'
                                '  sudo systemctl start bluetooth\n(%s)' % blad)
        for sciezka, interfejsy in obiekty.items():
            if MENEDZER_USLUG in interfejsy and MENEDZER_OGLOSZEN in interfejsy:
                self._adapter = sciezka
                break
        else:
            raise BladBluetooth('Nie widzę Bluetooth w tym komputerze.')
        self.szyna.add_signal_receiver(self._zmiana_urzadzenia, 'PropertiesChanged',
                                       WLASCIWOSCI, BLUEZ, path_keyword='sciezka')
        self.szyna.add_signal_receiver(self._usunieto_urzadzenie, 'InterfacesRemoved',
                                       OBIEKTY, BLUEZ)

    def _zdalny(self, sciezka, interfejs):
        # Bez introspekcji polecenie wychodzi od razu, także tuż przed końcem programu.
        return dbus.Interface(self.szyna.get_object(BLUEZ, sciezka, introspect=False), interfejs)

    # To samo, co w MicroPythonie

    def active(self, wlacz):
        try:
            self._zdalny(self._adapter, WLASCIWOSCI).Set(
                ADAPTER, 'Powered', dbus.Boolean(wlacz, variant_level=1))
        except dbus.DBusException as blad:
            raise BladBluetooth('Nie mogę włączyć Bluetooth. Spróbuj polecenia:\n'
                                '  rfkill unblock bluetooth\n(%s)' % blad)

    def config(self, gap_name):
        pass  # nazwę telefon dostaje w ogłoszeniu, nazwy Raspberry Pi nie zmieniamy

    def irq(self, obsluga):
        self._obsluga = obsluga

    def gatts_register_services(self, uslugi):
        program = _Program(self.szyna)
        uchwyty = []
        for i, (usluga_uuid, cechy) in enumerate(uslugi):
            usluga = _Obiekt(self.szyna, '%s/usluga%d' % (KORZEN, i), USLUGA,
                             {'UUID': usluga_uuid.tekst, 'Primary': dbus.Boolean(True)})
            program.obiekty.append(usluga)
            pierwszy = len(self._cechy)
            for j, (cecha_uuid, flagi) in enumerate(cechy):
                cecha = _Cecha(self, '%s/cecha%d' % (usluga.sciezka, j), usluga.sciezka,
                               cecha_uuid, flagi)
                program.obiekty.append(cecha)
                self._cechy.append(cecha)
            uchwyty.append(tuple(range(pierwszy, len(self._cechy))))
        # Bez czekania na wynik: BlueZ w trakcie rejestracji sam pyta nas o GetManagedObjects.
        self._zdalny(self._adapter, MENEDZER_USLUG).RegisterApplication(
            dbus.ObjectPath(KORZEN), dbus.Dictionary(signature='sv'),
            reply_handler=lambda: None,
            error_handler=lambda b: powiedz('BŁĄD: BlueZ nie przyjął usługi zegara: %s' % b))
        return tuple(uchwyty)

    def gatts_set_buffer(self, uchwyt, dlugosc, dopisuj):
        self._cechy[uchwyt].dopisuj = dopisuj

    def gatts_read(self, uchwyt):
        cecha = self._cechy[uchwyt]
        dane = cecha.wartosc
        if cecha.dopisuj:
            cecha.wartosc = b''
        return dane

    def gatts_write(self, uchwyt, dane):
        self._cechy[uchwyt].wartosc = bytes(dane)

    def gatts_notify(self, telefon, uchwyt, dane):
        cecha = self._cechy[uchwyt]
        if cecha.powiadamia:
            cecha.PropertiesChanged(CECHA, {'Value': _bajty(dane)}, [])

    def gap_advertise(self, co_ile_us, adv_data, resp_data):
        wlasciwosci = {'Type': 'peripheral'}
        for typ, dane in self._pola(adv_data + resp_data):
            if typ == 0x01:
                wlasciwosci['Discoverable'] = dbus.Boolean(bool(dane[0] & 0x02))
            elif typ == 0x07:
                wlasciwosci['ServiceUUIDs'] = dbus.Array([str(uuid.UUID(bytes=dane[::-1]))], signature='s')
            elif typ == 0x09:
                wlasciwosci['LocalName'] = dane.decode()
        if self._ogloszenie is None:
            self._ogloszenie = _Ogloszenie(self.szyna, KORZEN + '/ogloszenie', OGLOSZENIE, wlasciwosci)
        self._ogloszenie.wlasciwosci = wlasciwosci
        if self._oglasza:
            return
        self._oglasza = True
        self._zdalny(self._adapter, MENEDZER_OGLOSZEN).RegisterAdvertisement(
            self._ogloszenie.sciezka, dbus.Dictionary(signature='sv'),
            reply_handler=lambda: powiedz('Telefony widzą zegar pod nazwą „%s”.' % wlasciwosci['LocalName']),
            error_handler=lambda b: powiedz('BŁĄD: telefony nie zobaczą zegara: %s' % b))

    def gap_disconnect(self, telefon):
        self._zdalny(telefon, URZADZENIE).Disconnect(
            reply_handler=lambda: None,
            error_handler=lambda b: powiedz('BŁĄD: nie mogę rozłączyć telefonu: %s' % b))

    @staticmethod
    def _pola(dane):
        while dane:
            yield dane[1], dane[2:1 + dane[0]]
            dane = dane[1 + dane[0]:]

    # To, co przychodzi z BlueZ

    def odezwal_sie(self, opcje):
        """Z Raspberry Pi mogą być połączone inne urządzenia, np. klawiatura albo słuchawki,
        więc telefonem jest dopiero ten, kto czyta stan zegara albo wysyła polecenie."""
        kto = str(opcje.get('device', ''))
        if self._telefon is None:
            self._telefon = kto
            self._przestan_oglaszac()
            powiedz('Telefon się połączył.')
            self._obsluga(1, (kto, 0, b''))
        elif kto != self._telefon:
            raise OdmowaDlaDrugiegoTelefonu('Zegar rozmawia już z innym telefonem.')

    def zapisano(self, cecha):
        self._obsluga(3, (self._telefon, self._cechy.index(cecha)))

    def _przestan_oglaszac(self):
        self._oglasza = False
        self._zdalny(self._adapter, MENEDZER_OGLOSZEN).UnregisterAdvertisement(
            self._ogloszenie.sciezka, reply_handler=lambda: None, error_handler=lambda b: None)

    def _zmiana_urzadzenia(self, interfejs, zmienione, uniewaznione, sciezka):
        if interfejs == URZADZENIE and sciezka == self._telefon and not zmienione.get('Connected', True):
            self._rozlaczono()

    def _usunieto_urzadzenie(self, sciezka, interfejsy):
        if sciezka == self._telefon and URZADZENIE in interfejsy:
            self._rozlaczono()

    def _rozlaczono(self):
        telefon, self._telefon = self._telefon, None
        powiedz('Telefon się rozłączył.')
        self._obsluga(2, (telefon, 0, b''))

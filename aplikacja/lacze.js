// Rozmowa z zegarem: prawdziwym (Bluetooth) albo próbnym. Reszta aplikacji nie widzi różnicy.
class Lacze {
  constructor(naStan, naRozlaczenie) {
    this.naStan = naStan;
    this.naRozlaczenie = naRozlaczenie;
    this.stan = null;
    this.czekajacy = null;
    this.kolejka = Promise.resolve();
  }

  static dostepne() { return Boolean(navigator.bluetooth); }

  async polaczBluetooth() {
    if (!this.urzadzenie) {
      this.urzadzenie = await navigator.bluetooth.requestDevice({ filters: [{ services: [Protokol.USLUGA] }] });
      this.urzadzenie.addEventListener('gattserverdisconnected', () => this.rozlaczono());
    }
    try { await this.otworz(); }
    catch (blad) {
      this.urzadzenie.gatt.disconnect();
      this.urzadzenie = null;  // przy następnej próbie szukamy zegara od nowa
      throw blad;
    }
  }

  async otworz() {
    const serwer = await this.urzadzenie.gatt.connect();
    const usluga = await serwer.getPrimaryService(Protokol.USLUGA);
    const polecenia = await usluga.getCharacteristic(Protokol.POLECENIA);
    const stan = await usluga.getCharacteristic(Protokol.STAN);
    stan.addEventListener('characteristicvaluechanged', e => this.odebrano(e.target.value));
    await stan.startNotifications();
    this.odebrano(await stan.readValue());
    this.zapisz = r => polecenia.writeValueWithResponse ? polecenia.writeValueWithResponse(r) : polecenia.writeValue(r);
    this.zakoncz = () => { this.urzadzenie.gatt.disconnect(); if (this.zakoncz) this.rozlaczono(); };
  }

  async polaczProbny() {
    this.probny = new ZegarProbny(w => this.odebrano(w), () => this.rozlaczono());
    this.probny.zglos();
    this.zapisz = r => this.probny.wyslij(r);
    this.zakoncz = () => this.probny.rozlacz();
  }

  rozlacz() {
    this.celowo = true;
    if (this.zakoncz) this.zakoncz();
    this.celowo = false;
  }

  // Wysyła jedną ramkę i czeka na odpowiedź zegara. Zwraca wynik (Protokol.WYNIK).
  wyslij(ramka) {
    const zadanie = this.kolejka.then(async () => {
      if (!this.zapisz) throw new Error('Brak połączenia z zegarem.');
      const odpowiedz = new Promise((ok, blad) => {
        const limit = setTimeout(() => { this.czekajacy = null; blad(new Error('Zegar nie odpowiada.')); }, 5000);
        this.czekajacy = {
          licznik: this.stan.licznik,
          ok: s => { clearTimeout(limit); this.czekajacy = null; ok(s.wynik); },
          blad: e => { clearTimeout(limit); this.czekajacy = null; blad(e); },
        };
      });
      odpowiedz.catch(() => {});
      await this.zapisz(ramka);
      return odpowiedz;
    });
    this.kolejka = zadanie.catch(() => {});
    return zadanie;
  }

  odebrano(widok) {
    this.stan = Protokol.czytajStan(widok);
    if (this.czekajacy && this.czekajacy.licznik !== this.stan.licznik) this.czekajacy.ok(this.stan);
    this.naStan(this.stan);
  }

  rozlaczono() {
    if (!this.zakoncz) return;  // już obsłużone
    this.zapisz = null;
    this.zakoncz = null;
    this.probny = null;
    this.stan = null;
    if (this.czekajacy) this.czekajacy.blad(new Error('Połączenie z zegarem zostało przerwane.'));
    this.naRozlaczenie(this.celowo);
  }
}

// Udaje prawdziwy zegar w przeglądarce: te same ramki, ten sam PIN, to samo odliczanie.
class ZegarProbny {
  constructor(naStan, naRozlaczenie) {
    this.naStan = naStan;
    this.naRozlaczenie = naRozlaczenie;
    this.wpisy = JSON.parse(Magazyn.czytaj('probny-trening') || '[]');
    this.klucze = JSON.parse(Magazyn.czytaj('probny-klucze') || '[]');
    this.stan = this.wpisy.length ? 1 : 0;
    this.licznik = 0; this.wynik = 0; this.indeks = 0;
    this.sparowany = false; this.pin = null; this.odebrane = [];
    this.zostalo = this.wpisy.length ? this.wpisy[0].sekundy * 1000 : 0;
    this.ostatnio = performance.now();
    this.zegarek = setInterval(() => this.krok(), 50);
  }

  async wyslij(ramka) {
    await new Promise(r => setTimeout(r, 30));
    this.wynik = this.wykonaj(ramka[0], [...ramka.slice(2)]);
    this.licznik = (this.licznik + 1) & 255;
    this.zglos();
  }

  rozlacz() {
    clearInterval(this.zegarek);
    this.naRozlaczenie();
  }

  wykonaj(kod, d) {
    const P = Protokol, W = P.WYNIK;
    if (kod === P.WITAJ) {
      if (this.klucze.includes(d.join())) { this.sparowany = true; return W.OK; }
      this.pin = 1000 + Math.floor(Math.random() * 9000);
      return W.POTRZEBNY_PIN;
    }
    if (kod === P.PIN) {
      if ((d[0] | d[1] << 8) !== this.pin) return W.ZLY_PIN;
      this.klucze.push(d.slice(2).join());
      Magazyn.zapisz('probny-klucze', JSON.stringify(this.klucze));
      this.pin = null; this.sparowany = true;
      return W.OK;
    }
    if (!this.sparowany) return W.NIESPAROWANY;
    if (kod === P.POCZATEK) {
      if (this.stan === 2) return W.ZAJETY;
      this.liczba = d[0]; this.crc = d[1] | d[2] << 8; this.odebrane = [];
    } else if (kod === P.WPISY) {
      if (d[0] * 3 !== this.odebrane.length) return W.BLEDNE_DANE;
      this.odebrane.push(...d.slice(1));
    } else if (kod === P.ZAPISZ) {
      const o = this.odebrane;
      if (o.length !== this.liczba * 3 || P.crc16(o) !== this.crc) return W.BLEDNE_DANE;
      this.wpisy = [];
      for (let i = 0; i < o.length; i += 3) this.wpisy.push({ typ: o[i], sekundy: o[i + 1] | o[i + 2] << 8 });
      Magazyn.zapisz('probny-trening', JSON.stringify(this.wpisy));
      this.stan = 1; this.ustaw(0);
    } else if (kod === P.START) {
      if (this.stan === 4) this.ustaw(0);
      if (this.wpisy.length) this.stan = 2;
    } else if (kod === P.PAUZA) {
      if (this.stan === 2) this.stan = 3;
    } else if (kod === P.NASTEPNY) {
      if (this.stan >= 1 && this.stan <= 3) this.dalej();
    } else if (kod === P.OD_POCZATKU) {
      this.stan = this.wpisy.length ? 1 : 0; this.ustaw(0);
    } else return W.BLEDNE_DANE;
    return W.OK;
  }

  ustaw(i) { this.indeks = i; this.zostalo = this.wpisy.length ? this.wpisy[i].sekundy * 1000 : 0; }

  dalej() {
    if (this.indeks + 1 < this.wpisy.length) this.ustaw(this.indeks + 1);
    else { this.stan = 4; this.zostalo = 0; }
  }

  krok() {
    const teraz = performance.now(), ms = teraz - this.ostatnio;
    this.ostatnio = teraz;
    if (this.stan !== 2) return;
    const przed = Math.ceil(this.zostalo / 1000);
    this.zostalo -= ms;
    while (this.zostalo <= 0 && this.stan === 2) {
      const nadmiar = this.zostalo;
      this.dalej();
      if (this.stan === 2) this.zostalo += nadmiar;
    }
    if (Math.ceil(this.zostalo / 1000) !== przed) this.zglos();
  }

  zglos() {
    const b = new DataView(new ArrayBuffer(12));
    const s = Math.ceil(this.zostalo / 1000);
    [1, this.stan, this.wynik, this.licznik, this.indeks, this.wpisy.length,
      this.wpisy.length ? this.wpisy[this.indeks].typ : 0,
      (this.sparowany ? 1 : 0) | (this.wpisy.length && this.wpisy[0].typ === Protokol.OPOZNIENIE ? 2 : 0)]
      .forEach((v, i) => b.setUint8(i, v));
    b.setUint16(8, s, true);
    b.setUint16(10, this.wpisy.length ? Protokol.crc16(Protokol.naBajty(this.wpisy)) : 0, true);
    this.naStan(b);
  }
}

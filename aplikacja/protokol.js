// Trening i polecenia jako bajty. Opis: ../PROTOKOL.md
const Protokol = {
  USLUGA: 'e9975f4b-fac6-4491-854d-44f60a413c00',
  POLECENIA: '3aaa59a2-ba5b-4e78-960b-19d11e4e5140',
  STAN: 'b0d864f4-6461-43f9-9625-75ac81252d42',

  WITAJ: 0x01, PIN: 0x02, POCZATEK: 0x10, WPISY: 0x11, ZAPISZ: 0x12,
  START: 0x20, PAUZA: 0x21, NASTEPNY: 0x22, OD_POCZATKU: 0x23,

  WYNIK: { OK: 0, POTRZEBNY_PIN: 1, ZLY_PIN: 2, BLEDNE_DANE: 3, ZAJETY: 4, NIESPAROWANY: 5 },
  ZEGAR: { BRAK: 0, GOTOWY: 1, ODLICZA: 2, PAUZA: 3, KONIEC: 4 },

  PRACA: 0, PRZERWA: 1, OPOZNIENIE: 2, MAKS_WPISOW: 100, MAKS_SEKUND: 5999,

  crc16(bajty) {
    let crc = 0xffff;
    for (const b of bajty) {
      crc ^= b << 8;
      for (let i = 0; i < 8; i++) crc = (crc & 0x8000 ? (crc << 1) ^ 0x1021 : crc << 1) & 0xffff;
    }
    return crc;
  },

  naBajty(wpisy) {
    return Uint8Array.from(wpisy.flatMap(w => [w.typ, w.sekundy & 255, w.sekundy >> 8]));
  },

  ramka(polecenie, dane = []) {
    return Uint8Array.from([polecenie, dane.length, ...dane]);
  },

  // Cały trening jako kolejne ramki, każda najwyżej 20 bajtów.
  ramkiTreningu(wpisy) {
    const bajty = this.naBajty(wpisy);
    const crc = this.crc16(bajty);
    const ramki = [this.ramka(this.POCZATEK, [wpisy.length, crc & 255, crc >> 8])];
    for (let i = 0; i < wpisy.length; i += 5) {
      ramki.push(this.ramka(this.WPISY, [i, ...bajty.slice(i * 3, (i + 5) * 3)]));
    }
    ramki.push(this.ramka(this.ZAPISZ));
    return ramki;
  },

  ramkaPin(pin, klucz) {
    return this.ramka(this.PIN, [pin & 255, pin >> 8, ...klucz]);
  },

  // widok: DataView z 12 bajtami stanu
  czytajStan(widok) {
    return {
      wersja: widok.getUint8(0),
      stan: widok.getUint8(1),
      wynik: widok.getUint8(2),
      licznik: widok.getUint8(3),
      indeks: widok.getUint8(4),
      liczba: widok.getUint8(5),
      typ: widok.getUint8(6),
      sparowany: (widok.getUint8(7) & 1) !== 0,
      zOpoznieniem: (widok.getUint8(7) & 2) !== 0,
      sekundy: widok.getUint16(8, true),
      crc: widok.getUint16(10, true),
    };
  },
};

// Pamięć telefonu. Gdy przeglądarka ją blokuje, dane żyją do zamknięcia strony.
const Magazyn = {
  zapas: {},
  czytaj(nazwa) {
    try { return localStorage.getItem(nazwa); } catch { return this.zapas[nazwa] ?? null; }
  },
  zapisz(nazwa, tekst) {
    try { localStorage.setItem(nazwa, tekst); } catch { this.zapas[nazwa] = tekst; }
  },
};
if (typeof module !== 'undefined') module.exports = Protokol;

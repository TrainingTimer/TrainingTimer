// Ekran aplikacji: lista wpisów, formularz, podgląd zegara i wysyłanie.
const P = Protokol;
const $ = id => document.getElementById(id);
const NAZWY = ['Praca', 'Przerwa', 'Opóźnienie'];
const DOPELNIACZ = ['pracę', 'przerwę'];

const OPOZNIENIE = 10;           // sekundy, w każdym nowym treningu
const MAKS_OPOZNIENIE = 300;
const MAKS_WPISOW = P.MAKS_WPISOW - 1;  // jedno miejsce zajmuje opóźnienie

let { wpisy, opoznienie } = wczytajTrening();
const ostatniCzas = [180, 60];   // proponowany czas pracy i przerwy
let zmieniany = null;            // numer wpisu otwartego w formularzu
let zegar = null;                // ostatni stan z zegara, null = brak połączenia
let zajete = false;              // trwa łączenie albo wysyłanie
const lacze = new Lacze(s => { zegar = s; rysujZegar(); }, celowo => {
  const parowanie = $('okno-pin').open;
  zegar = null;
  $('okno-pin').close();
  if (parowanie && !celowo) komunikat('Zegar przerwał parowanie. Połącz się ponownie, pokaże nowy PIN.', { zly: true });
  else if (!celowo) komunikat('Połączenie przerwane. Zegar odlicza dalej sam.', { zly: true });
  rysujZegar();
});

function wczytajTrening() {
  let t = null;
  try { t = JSON.parse(Magazyn.czytaj('trening')); } catch { /* uszkodzony zapis: nowy trening */ }
  if (Array.isArray(t)) t = { wpisy: t };  // zapis sprzed dodania opóźnienia
  const o = t && t.opoznienie;
  return {
    wpisy: (t && t.wpisy || []).filter(x => (x.typ === P.PRACA || x.typ === P.PRZERWA)
      && x.sekundy >= 1 && x.sekundy <= P.MAKS_SEKUND).slice(0, MAKS_WPISOW),
    opoznienie: Number.isInteger(o) && o >= 0 && o <= MAKS_OPOZNIENIE ? o : OPOZNIENIE,
  };
}

// To, co trafia do zegara: opóźnienie jako pierwszy wpis, potem reszta.
const calyTrening = () => opoznienie ? [{ typ: P.OPOZNIENIE, sekundy: opoznienie }, ...wpisy] : wpisy;

const czas = s => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;

function dlugiCzas(s) {
  const g = Math.floor(s / 3600);
  return g ? `${g}:${String(Math.floor(s % 3600 / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}` : czas(s);
}

function ileWpisow(n) {
  const d = n % 10, s = n % 100;
  if (n === 1) return '1 wpis';
  return `${n} ${d >= 2 && d <= 4 && (s < 12 || s > 14) ? 'wpisy' : 'wpisów'}`;
}

/* ---------- Komunikaty ---------- */

let gaszenie;
function komunikat(tekst, { zly = false, cofnij = null } = {}) {
  const k = $('komunikat'), przycisk = k.querySelector('button');
  k.hidden = !tekst;
  k.classList.toggle('zly', zly);
  k.querySelector('span').textContent = tekst;
  przycisk.hidden = !cofnij;
  przycisk.onclick = () => { cofnij(); komunikat(''); };
  clearTimeout(gaszenie);
  if (tekst && !zly) gaszenie = setTimeout(() => komunikat(''), 6000);
}

/* ---------- Lista wpisów ---------- */

const IKONA_UCHWYT = '<svg width="18" height="18" viewBox="0 0 18 18" fill="currentColor" aria-hidden="true"><rect x="2" y="4" width="14" height="2" rx="1"/><rect x="2" y="8" width="14" height="2" rx="1"/><rect x="2" y="12" width="14" height="2" rx="1"/></svg>';
const IKONA_USUN = '<svg width="16" height="16" viewBox="0 0 16 16" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M3 3l10 10M13 3L3 13"/></svg>';

function zapiszTrening() {
  Magazyn.zapisz('trening', JSON.stringify({ opoznienie, wpisy }));
  rysujListe();
  rysujZegar();
}

function rysujListe() {
  $('lista').replaceChildren(...wpisy.map((w, i) => {
    const li = document.createElement('li');
    const opis = `${i + 1}. ${NAZWY[w.typ]} ${czas(w.sekundy)}`;
    li.className = `wpis ${w.typ === P.PRZERWA ? 'przerwa' : 'praca'}${i === zmieniany ? ' zmieniany' : ''}`;
    li.innerHTML = `
      <button type="button" class="uchwyt" aria-label="Przesuń: ${opis}. Strzałki w górę i w dół zmieniają kolejność.">${IKONA_UCHWYT}</button>
      <button type="button" class="tresc" aria-label="Zmień: ${opis}"><span class="nazwa">${NAZWY[w.typ]}</span><span class="ile">${czas(w.sekundy)}</span></button>
      <button type="button" class="usun" aria-label="Usuń: ${opis}">${IKONA_USUN}</button>`;
    const [uchwyt, tresc, usun] = li.children;
    uchwyt.addEventListener('pointerdown', e => zacznijPrzesuwanie(e, i));
    uchwyt.addEventListener('keydown', e => przesunKlawiszem(e, i));
    tresc.addEventListener('click', () => otworzWpis(i));
    usun.addEventListener('click', () => usunWpis(i));
    return li;
  }));
  $('ile-opoznienia').textContent = opoznienie ? czas(opoznienie) : 'brak';
  $('pusto').hidden = wpisy.length > 0;
  $('nowy').hidden = wpisy.length === 0;
  const razem = wpisy.reduce((s, w) => s + w.sekundy, 0);
  $('suma').textContent = wpisy.length ? `${ileWpisow(wpisy.length)}, razem ${dlugiCzas(razem)}` : '';
}

function usunWpis(i) {
  const przed = wpisy.slice();
  wpisy.splice(i, 1);
  zamknijWpis();
  zapiszTrening();
  komunikat('Wpis usunięty.', { cofnij: () => { wpisy = przed; zapiszTrening(); } });
}

$('nowy').addEventListener('click', () => {
  const przed = [wpisy, opoznienie];
  [wpisy, opoznienie] = [[], OPOZNIENIE];
  zamknijWpis();
  ustawFormularz(P.PRACA, ostatniCzas[P.PRACA]);
  zapiszTrening();
  komunikat('Lista wyczyszczona.', { cofnij: () => { [wpisy, opoznienie] = przed; zapiszTrening(); opiszFormularz(); } });
});

document.querySelectorAll('[data-opoznienie]').forEach(b => b.addEventListener('click', () => {
  opoznienie = Math.max(0, Math.min(MAKS_OPOZNIENIE, opoznienie + Number(b.dataset.opoznienie)));
  $('czytnik').textContent = opoznienie ? `Opóźnienie ${opoznienie} s` : 'Bez opóźnienia';
  zapiszTrening();
}));

function przenies(z, na) {
  if (z === na || na < 0 || na >= wpisy.length) return false;
  wpisy.splice(na, 0, wpisy.splice(z, 1)[0]);
  zamknijWpis();
  zapiszTrening();
  $('czytnik').textContent = `Wpis na miejscu ${na + 1} z ${wpisy.length}.`;
  return true;
}

function przesunKlawiszem(e, i) {
  const krok = { ArrowUp: -1, ArrowDown: 1 }[e.key];
  if (!krok) return;
  e.preventDefault();
  if (przenies(i, i + krok)) $('lista').children[i + krok].querySelector('.uchwyt').focus();
}

// Przeciąganie palcem lub myszą. Kolejność zmienia się dopiero po puszczeniu.
function zacznijPrzesuwanie(e, z) {
  if (e.button !== 0) return;
  e.preventDefault();
  const lista = $('lista'), uchwyt = e.currentTarget, elementy = [...lista.children];
  const niesiony = elementy[z];
  const srodki = elementy.map(x => x.offsetTop + x.offsetHeight / 2);
  const skok = niesiony.offsetHeight + parseFloat(getComputedStyle(niesiony).marginBottom);
  const poczatek = e.clientY + scrollY;
  let palec = e.clientY, na = z, klatka;

  uchwyt.setPointerCapture(e.pointerId);
  lista.classList.add('przesuwanie');
  niesiony.classList.add('niesiony');

  const ustaw = () => {
    const dy = palec + scrollY - poczatek;
    const srodek = srodki[z] + dy;
    na = z;
    while (na < srodki.length - 1 && srodek > srodki[na + 1] - skok / 2) na++;
    while (na > 0 && srodek < srodki[na - 1] + skok / 2) na--;
    elementy.forEach((x, i) => {
      if (i === z) x.style.transform = `translateY(${dy}px)`;
      else if (i > z && i <= na) x.style.transform = `translateY(${-skok}px)`;
      else if (i < z && i >= na) x.style.transform = `translateY(${skok}px)`;
      else x.style.transform = '';
    });
  };
  const przewijaj = () => {
    const dol = innerHeight - document.querySelector('footer').offsetHeight;
    const o = palec < 70 ? -8 : palec > dol - 50 ? 8 : 0;
    if (o) { scrollBy(0, o); ustaw(); }
    klatka = requestAnimationFrame(przewijaj);
  };
  const ruch = ev => { palec = ev.clientY; ustaw(); };
  const koniec = ev => {
    cancelAnimationFrame(klatka);
    uchwyt.removeEventListener('pointermove', ruch);
    uchwyt.removeEventListener('pointerup', koniec);
    uchwyt.removeEventListener('pointercancel', koniec);
    lista.classList.remove('przesuwanie');
    if (ev.type === 'pointercancel' || !przenies(z, na)) rysujListe();
  };
  uchwyt.addEventListener('pointermove', ruch);
  uchwyt.addEventListener('pointerup', koniec);
  uchwyt.addEventListener('pointercancel', koniec);
  klatka = requestAnimationFrame(przewijaj);
}

/* ---------- Formularz ---------- */

const wybranyTyp = () => Number(document.querySelector('input[name=typ]:checked').value);

function wpisanyCzas() {
  const liczba = id => Math.max(0, parseInt($(id).value, 10) || 0);
  return Math.min(P.MAKS_SEKUND, liczba('minuty') * 60 + liczba('sekundy'));
}

function ustawFormularz(typ, sekundy) {
  document.querySelector(`input[name=typ][value="${typ}"]`).checked = true;
  $('minuty').value = Math.floor(sekundy / 60);
  $('sekundy').value = String(sekundy % 60).padStart(2, '0');
  opiszFormularz();
}

function opiszFormularz() {
  const s = wpisanyCzas(), pelna = zmieniany === null && wpisy.length >= MAKS_WPISOW;
  $('tytul-formularza').textContent = zmieniany === null ? 'Nowy wpis' : `Zmiana wpisu ${zmieniany + 1}`;
  $('dodaj').textContent = pelna ? `Lista jest pełna (${MAKS_WPISOW} wpisów)`
    : zmieniany === null ? `Dodaj ${DOPELNIACZ[wybranyTyp()]} ${czas(s)}` : 'Zapisz zmianę';
  $('dodaj').disabled = s < 1 || pelna;
  $('anuluj').hidden = zmieniany === null;
}

function otworzWpis(i) {
  zmieniany = i;
  ustawFormularz(wpisy[i].typ, wpisy[i].sekundy);
  rysujListe();
  $('formularz').scrollIntoView({ block: 'nearest', behavior: 'smooth' });
}

function zamknijWpis() {
  if (zmieniany === null) return;
  zmieniany = null;
  ustawFormularz(P.PRACA, ostatniCzas[P.PRACA]);
  rysujListe();
}

$('formularz').addEventListener('submit', e => {
  e.preventDefault();
  const wpis = { typ: wybranyTyp(), sekundy: wpisanyCzas() };
  if (wpis.sekundy < 1) return;
  ostatniCzas[wpis.typ] = wpis.sekundy;
  if (zmieniany !== null) {
    wpisy[zmieniany] = wpis;
    zamknijWpis();
  } else {
    wpisy.push(wpis);
    // Po pracy zwykle idzie przerwa i na odwrót, więc podpowiadamy drugi typ.
    ustawFormularz(1 - wpis.typ, ostatniCzas[1 - wpis.typ]);
  }
  zapiszTrening();
  opiszFormularz();
});
$('anuluj').addEventListener('click', zamknijWpis);
document.querySelectorAll('input[name=typ]').forEach(r => r.addEventListener('change', () => {
  if (zmieniany === null) ustawFormularz(wybranyTyp(), ostatniCzas[wybranyTyp()]);
}));
document.querySelectorAll('[data-krok]').forEach(b => b.addEventListener('click', () => {
  const s = Math.max(0, Math.min(P.MAKS_SEKUND, wpisanyCzas() + Number(b.dataset.krok)));
  ustawFormularz(wybranyTyp(), s);
}));
for (const id of ['minuty', 'sekundy']) {
  $(id).addEventListener('focus', e => e.target.select());
  $(id).addEventListener('input', opiszFormularz);
  $(id).addEventListener('change', () => ustawFormularz(wybranyTyp(), wpisanyCzas()));
}

/* ---------- Podgląd zegara ---------- */

// Które segmenty (a, b, c, d, e, f, g) świecą dla cyfr 0–9.
const SEGMENTY = ['abcdef', 'bc', 'abged', 'abgcd', 'fgbc', 'afgcd', 'afgcde', 'abc', 'abcdefg', 'abcdfg'];
const KSZTALTY = {
  a: '9,2 37,2 32,8 13,8', g: '10,38 14,34.5 32,34.5 36,38 32,41.5 14,41.5', d: '13,68 32,68 37,74 9,74',
  f: '7,4 12,9 12,33 8,36.5 6,34', b: '39,4 40,34 38,36.5 34,33 34,9',
  e: '8,39.5 12,43 12,67 7,72 6,42', c: '38,39.5 40,42 39,72 34,67 34,43',
};

function rysujCyfry(tekst, dwukropek) {
  const miejsca = [0, 52, 126, 178];
  $('cyfry').innerHTML = `<g transform="skewX(-6) translate(8 0)">${[...tekst].map((znak, i) =>
    `<g transform="translate(${miejsca[i]} 0)">${Object.entries(KSZTALTY).map(([s, p]) =>
      `<polygon points="${p}" class="${(SEGMENTY[znak] || '').includes(s) && znak !== ' ' ? 'swieci' : 'zgaszony'}"/>`).join('')}</g>`).join('')}
    <circle cx="110" cy="26" r="5" class="${dwukropek ? 'swieci' : 'zgaszony'}"/>
    <circle cx="110" cy="50" r="5" class="${dwukropek ? 'swieci' : 'zgaszony'}"/></g>`;
}

const crcTreningu = () => wpisy.length ? P.crc16(P.naBajty(calyTrening())) : 0;

function rysujZegar() {
  const Z = P.ZEGAR, s = zegar, gotowy = Boolean(s && s.sparowany);
  const probny = lacze.probny;
  const trwa = gotowy && (s.stan === Z.ODLICZA || s.stan === Z.PAUZA);
  if (probny && probny.pin) rysujCyfry(String(probny.pin), false);
  else if (gotowy && s.stan !== Z.BRAK) {
    const m = Math.floor(s.sekundy / 60);
    rysujCyfry((m < 10 ? ' ' : '') + m + String(s.sekundy % 60).padStart(2, '0'), true);
  } else rysujCyfry('    ', false);
  $('zielona').classList.toggle('swieci', trwa && s.typ === P.PRZERWA);
  $('pomaranczowa').classList.toggle('swieci', trwa && s.typ === P.OPOZNIENIE);

  const nazwa = probny ? 'Zegar próbny' : 'Zegar';
  const przed = s && s.zOpoznieniem ? 1 : 0;  // opóźnienia nie liczymy jako wpisu
  const czeka = Boolean(s && s.typ === P.OPOZNIENIE);
  const miejsce = s ? `wpis ${s.indeks + 1 - przed} z ${s.liczba - przed}` : '';
  $('opis-stanu').textContent = !s ? 'Zegar nie jest połączony.'
    : !gotowy ? 'Czekam na sparowanie.'
    : [`${nazwa} połączony. Nie ma jeszcze treningu.`,
       czeka ? `${nazwa} gotowy, zacznie od opóźnienia` : `${nazwa} gotowy, ${miejsce}: ${NAZWY[s.typ].toLowerCase()}`,
       czeka ? 'Opóźnienie, zaraz zaczynamy' : `${NAZWY[s.typ]}, ${miejsce}`,
       czeka ? 'Pauza w czasie opóźnienia' : `Pauza, ${miejsce}: ${NAZWY[s.typ].toLowerCase()}`,
       'Koniec treningu.'][s.stan];
  $('polacz').textContent = zajete ? 'Chwila…' : s ? 'Rozłącz' : 'Połącz z zegarem';
  $('polacz').disabled = zajete;
  $('sterowanie').hidden = !gotowy || s.stan === Z.BRAK;
  $('start').textContent = !gotowy ? 'Start' : s.stan === Z.ODLICZA ? 'Pauza' : s.stan === Z.PAUZA ? 'Wznów' : s.stan === Z.KONIEC ? 'Jeszcze raz' : 'Start';
  $('nastepny').disabled = !gotowy || s.stan === Z.KONIEC;

  const tenSam = gotowy && s.liczba > 0 && s.crc === crcTreningu();
  const odlicza = gotowy && s.stan === Z.ODLICZA;
  [...$('lista').children].forEach((li, i) => li.classList.toggle('biezacy', tenSam && trwa && i === s.indeks - przed));
  $('opoznienie').classList.toggle('biezacy', tenSam && trwa && czeka);
  const w = $('wyslij');
  w.disabled = zajete || !wpisy.length || tenSam || odlicza;
  w.textContent = zajete ? 'Chwila…' : tenSam ? 'Trening jest w zegarze'
    : odlicza ? 'Zatrzymaj zegar, żeby wysłać zmiany' : gotowy ? 'Wyślij do zegara' : 'Połącz i wyślij';
}

/* ---------- Łączenie, PIN, wysyłanie ---------- */

function kluczTelefonu() {
  let k = Magazyn.czytaj('klucz');
  if (!k) {
    k = [...crypto.getRandomValues(new Uint8Array(4))].join();
    Magazyn.zapisz('klucz', k);
  }
  return k.split(',').map(Number);
}

const OPISY_BLEDOW = {
  [P.WYNIK.BLEDNE_DANE]: 'Zegar odrzucił dane. Wyślij trening jeszcze raz.',
  [P.WYNIK.ZAJETY]: 'Zegar właśnie odlicza. Zatrzymaj go i spróbuj ponownie.',
  [P.WYNIK.NIESPAROWANY]: 'Telefon nie jest sparowany z tym zegarem. Połącz się ponownie.',
};

async function polecenie(ramka) {
  const wynik = await lacze.wyslij(ramka);
  if (OPISY_BLEDOW[wynik]) throw new Error(OPISY_BLEDOW[wynik]);
  return wynik;
}

// Pokazuje okno i czeka: 'bluetooth', 'probny' albo null po anulowaniu.
function wybierzZegar() {
  const okno = $('okno-polacz'), brak = !Lacze.dostepne();
  $('brak-bluetooth').hidden = !brak;
  if (brak) {
    $('brak-bluetooth').textContent = /iPhone|iPad/.test(navigator.userAgent)
      ? 'Safari i Chrome na iPhonie nie dają stronom dostępu do Bluetooth. Otwórz tę stronę w aplikacji Bluefy z App Store.'
      : 'Ta przeglądarka nie ma dostępu do Bluetooth. Na Androidzie i komputerze użyj Chrome.';
  }
  $('przez-bluetooth').disabled = brak;
  okno.showModal();
  return new Promise(ok => {
    let wybor = null;
    $('przez-bluetooth').onclick = () => { wybor = 'bluetooth'; okno.close(); };
    $('probny').onclick = () => { wybor = 'probny'; okno.close(); };
    okno.addEventListener('close', () => ok(wybor), { once: true });
  });
}

function sparuj() {
  const okno = $('okno-pin'), klucz = kluczTelefonu();
  const pokazPinProbny = () => {
    $('pin-probny').hidden = !lacze.probny;
    if (lacze.probny) $('pin-probny').textContent = `Zegar próbny pokazuje: ${lacze.probny.pin}`;
  };
  $('pin').value = '';
  $('blad-pin').textContent = '';
  pokazPinProbny();
  okno.showModal();
  return new Promise(ok => {
    let udane = false;
    $('formularz-pin').onsubmit = async e => {
      e.preventDefault();
      if (!/^\d{4}$/.test($('pin').value)) { $('blad-pin').textContent = 'PIN ma 4 cyfry.'; return; }
      try {
        const wynik = await lacze.wyslij(P.ramkaPin(Number($('pin').value), klucz));
        if (wynik === P.WYNIK.OK) { udane = true; okno.close(); return; }
        $('blad-pin').textContent = 'To nie ten PIN. Sprawdź cyfry na zegarze.';
        $('pin').select();
      } catch (blad) { $('blad-pin').textContent = blad.message; }
    };
    okno.addEventListener('close', () => ok(udane), { once: true });
  });
}

async function polacz() {
  const wybor = await wybierzZegar();
  if (!wybor) return false;
  await (wybor === 'probny' ? lacze.polaczProbny() : lacze.polaczBluetooth());
  const wynik = await polecenie(P.ramka(P.WITAJ, kluczTelefonu()));
  if (wynik === P.WYNIK.POTRZEBNY_PIN && !await sparuj()) {
    lacze.rozlacz();
    return false;
  }
  return true;
}

// Wspólna obsługa: blokada przycisków na czas pracy i czytelny błąd.
async function wykonaj(zadanie) {
  if (zajete) return;
  zajete = true;
  komunikat('');
  rysujZegar();
  try { await zadanie(); }
  catch (blad) {
    if (blad.name === 'NotFoundError') komunikat('Nie wybrano zegara.', { zly: true });
    else if (blad.name === 'NetworkError') komunikat('Nie udało się połączyć. Sprawdź, czy zegar jest włączony i blisko.', { zly: true });
    else komunikat(blad.message, { zly: true });
    if (zegar && !zegar.sparowany) lacze.rozlacz();
  }
  finally { zajete = false; rysujZegar(); }
}

$('polacz').addEventListener('click', () => zegar ? lacze.rozlacz() : wykonaj(polacz));
$('wyslij').addEventListener('click', () => wykonaj(async () => {
  if (!(zegar && zegar.sparowany) && !await polacz()) return;
  for (const ramka of P.ramkiTreningu(calyTrening())) await polecenie(ramka);
  komunikat('Trening jest w zegarze. Możesz nacisnąć Start.');
}));
$('start').addEventListener('click', () => wykonaj(() =>
  polecenie(P.ramka(zegar.stan === P.ZEGAR.ODLICZA ? P.PAUZA : P.START))));
$('nastepny').addEventListener('click', () => wykonaj(() => polecenie(P.ramka(P.NASTEPNY))));
$('od-poczatku').addEventListener('click', () => wykonaj(() => polecenie(P.ramka(P.OD_POCZATKU))));
document.querySelectorAll('[data-zamknij]').forEach(b => b.addEventListener('click', () => b.closest('dialog').close()));

rysujListe();
ustawFormularz(P.PRACA, ostatniCzas[P.PRACA]);
rysujZegar();

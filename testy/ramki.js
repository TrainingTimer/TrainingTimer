// Wypisuje ramki z prawdziwego kodu aplikacji, żeby test w Pythonie podał je zegarowi.
const P = require('../aplikacja/protokol.js');
const wpisy = JSON.parse(process.argv[2]).map(([typ, sekundy]) => ({ typ, sekundy }));
console.log(JSON.stringify({
  ramki: P.ramkiTreningu(wpisy).map(r => Buffer.from(r).toString('hex')),
  pin: Buffer.from(P.ramkaPin(4821, [1, 2, 3, 4])).toString('hex'),
  crc: P.crc16(Buffer.from('123456789')),
}));

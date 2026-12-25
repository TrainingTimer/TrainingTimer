# Numery GPIO w Pico WH. W nawiasie numer nóżki na płytce Pico.
SCK = 2         # (4)  SPI0, zegar do rejestrów 74HCT595
DANE = 3        # (5)  SPI0, dane do U1
ZATRZASK = 5    # (7)  LATCH: zbocze w górę pokazuje nowe cyfry
SCIEMNIACZ = 6  # (9)  DIM: stan niski = cyfry świecą, wysoki = zgaszone
DWUKROPEK = 7   # (10) COLON: stan wysoki = świeci
ZIELONA = 10    # (14) BREAK, lampka przerwy: stan wysoki = świeci
POMARANCZOWA = 11  # (15) DELAY, lampka opóźnienia przed startem: stan wysoki = świeci
BUZZER = 13     # (17) stan wysoki = gra

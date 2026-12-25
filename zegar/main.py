# Pico uruchamia ten plik sam po włączeniu zasilania.
import time
from zegar import Zegar

zegar = Zegar()
poprzednio = time.ticks_ms()
while True:
    teraz = time.ticks_ms()
    zegar.krok(time.ticks_diff(teraz, poprzednio))
    poprzednio = teraz
    time.sleep_ms(10)

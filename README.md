# O2-TI - Lichtmeter

LDR meet het licht, LED matrix (8x8 / MAX7219) toont het als bar graph, en de Pico W zet zelf een access point op met een webpagina die de laatste 10 metingen laat zien.

MG optelsom: LDR GL5537 met ADC **1** + LED Matrix 8x8 SPI **2** + Webserver op Pico W AP **2** = **5**

## bestanden

| file | wat |
|---|---|
| `main.py` | het hele ding, kopieer naar je Pico W als `main.py` |
| `max7219.py` | driver uit de HU repo (`TI/TI-examples/max7219/max7219.py`), niet aangepast |

## gebruiken

1. Zet `main.py` en `max7219.py` op de Pico W (Thonny: beide files opslaan op het device).
2. Sluit de LDR en matrix aan zoals hieronder.
3. Reset de Pico W. Er komt een AP op: `LICHTMETER` / `pico1234`.
4. Verbind met je laptop of telefoon, open `http://192.168.4.1` en daar staat de tabel met de laatste 10 metingen.

## aansluiten

LDR (spanningsdeler met 10k naar GND):

| LDR | Pico W |
|---|---|
| poot 1 | +3V3 (physical pin 36) |
| poot 2 | GP26 / ADC0 (physical pin 31) |
| 10k | van GP26 naar GND |

MAX7219 matrix:

| matrix | Pico W |
|---|---|
| VCC | VBUS 5V (physical pin 40) |
| GND | GND (physical pin 38) |
| DIN | GPIO11 (physical pin 15) |
| CS | GPIO13 (physical pin 17) |
| CLK | GPIO10 (physical pin 14) |

Let op: de matrix wil 5V, dus op VBUS en niet op 3V3. Hangt je matrix op z'n kop, gebruik dan `max7219.Max7219(8, 8, spi, ss, rotate_180=True)` in `#autoconfig`.

## hoe het werkt

- ADC leest de LDR: meer licht = lagere LDR weerstand = hogere spanning. De ADC-waarde wordt omgerekend naar 0-100%. Dit is een relatief percentage, geen lux of gekalibreerde lichtmeting.
- Elke 2 seconden een meting, in een lijstje met maximaal 10 (oudste valt eruit). Dat lijstje is ook meteen de tabel op de webpagina.
- De socket heeft een timeout van 50ms, anders staat de matrix stil zolang er niemand op de pagina kijkt.
- Elke meting tekent de bar opnieuw, 8 kolommen = 0-8 blokjes.
- Tijd in de tabel is tijd sinds de start van het programma (uu:mm:ss), geen echte kloktijd. Na een reset begint die opnieuw.
- Geen rate limiting, het is toch een lokaal project. Refresh de pagina om nieuwe metingen te zien.
- De webserver stuurt de hele pagina met `sendall()` en de juiste lengte in bytes. Een trage browser kan de metingen nog iets vertragen.

## fixes

Lichtwaarde stond andersom, pagina versturen gebruikt nu `sendall()`, en de tabel gebruikt verstreken tijd in plaats van een klok die nooit gelijkgezet was. Rate limiter eruit. De MAX7219 driver is niet aangepast.

Deze fixes zijn gemaakt met AI-hulp via Arena. Niet op een echte Pico getest.

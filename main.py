"""
O2-TI - lichtmeter

Connections: LDR GL5537 (spanningsdeler met 10k naar GND) -> Raspberry Pi Pico W
 * +3V3 -> LDR poot 1
 * LDR poot 2 -> GP26 (ADC0, physical pin 31), vanaf hier 10k naar GND

Connections: MAX7219 LED Matrix to Raspberry Pi Pico W
 * VCC -> VBUS (5V, physical pin 40)
 * GND -> GND (physical pin 38)
 * DIN -> GPIO11 (physical pin 15)
 * CS  -> GPIO13 (physical pin 17)
 * CLK -> GPIO10 (physical pin 14)
"""

#import
import network, socket
from machine import Pin, SPI, ADC # pyright: ignore[reportMissingImports, reportMissingModuleSource]
import utime # pyright: ignore[reportMissingImports, reportMissingModuleSource]

try:
    import max7219
except ImportError:
    raise ImportError("Library max7219 is not installed.")

#vars
brightness = 5 #between 0 and 15
meet_interval = 2 # seconden tussen metingen
max_metingen = 10
licht_pin = 26

metingen = [] # lijstje met (tijd, licht) tuples
laatste_licht = 0
start_tijd = utime.time()
laatste_meting = start_tijd

#vars check
if brightness < 0 or brightness > 15:
    raise ValueError("Brightness must be between 0 and 15")

#functions
def read_light():
    raw = licht.read_u16() # 12-bit ADC, read_u16 schaalt naar 0 - 65535
    return round(raw / 65535 * 100) # meer licht = lagere LDR weerstand = hogere spanning

def draw_bar(procent):
    display.fill(0)

    for x in range(round(procent / 100 * 8)):
        display.vline(x, 0, 8, 1)

    display.show()

def build_page():
    rows = ""

    for tijd, waarde in reversed(metingen): # nieuwste meting bovenaan
        rows += "<tr><td>{}</td><td>{}%</td></tr>".format(tijd, waarde)

    if rows == "":
        rows = "<tr><td>-</td><td>-</td></tr>"

    pagina = """<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><title>Lichtmeter</title>
<style>
body{font-family:Roboto,sans-serif;background:#111;color:#eee;display:flex;flex-direction:column;align-items:center;padding:2rem}
h1{font-size:clamp(1.5rem,4vw,2.5rem);margin-bottom:0}
p{color:#9ad}
table{border-collapse:collapse;margin-top:1rem}
td,th{padding:.4rem 1.4rem;border-bottom:1px solid #333;text-align:left}
</style></head>
<body>
<h1>Lichtmeter</h1>
<p>laatste meting: """ + str(laatste_licht) + """% (ik onthoud er maar 10)</p>
<table><tr><th>tijd sinds start (uu:mm:ss)</th><th>licht</th></tr>"""
    pagina += rows + """</table>
</body>
</html>"""
    return pagina

def send_page(client, status, body):
    body = body.encode("utf-8")
    header = "HTTP/1.1 {}\r\nContent-Type: text/html; charset=utf-8\r\nContent-Length: {}\r\nConnection: close\r\n\r\n".format(status, len(body))
    client.sendall(header.encode("utf-8") + body)

def do_meting():
    global laatste_licht, laatste_meting

    laatste_meting = utime.time()
    seconden = laatste_meting - start_tijd
    tijd = "{:02d}:{:02d}:{:02d}".format(seconden // 3600, seconden // 60 % 60, seconden % 60)

    laatste_licht = read_light()
    metingen.append((tijd, laatste_licht))

    if len(metingen) > max_metingen:
        metingen.pop(0) # oudste eruit

    draw_bar(laatste_licht)
    print("licht:", laatste_licht, "%")

def handle_client(client):
    try:
        client.settimeout(1)
        client.recv(1024)
        send_page(client, "200 OK", build_page())
    except Exception as e:
        print("web dingen kapot:", e)
    finally:
        client.close()

#autoconfig
spi = SPI(1, baudrate=10_000_000, sck=Pin(10), mosi=Pin(11))
ss = Pin(13, Pin.OUT)
licht = ADC(Pin(licht_pin))

display = max7219.Max7219(8, 8, spi, ss)
display.brightness(brightness)

# Clear the display @ boot.
display.fill(0)
display.show()

ap = network.WLAN(network.AP_IF)
ap.config(essid="LICHTMETER", password="pico1234")
ap.active(True)

while not ap.active():
    utime.sleep(0.1)

print("AP up:", ap.ifconfig()[0]) # meestal 192.168.4.1

s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.bind(("0.0.0.0", 80))
s.listen(1)
s.settimeout(0.05) # korte timeout zodat metingen doorgaan zonder bezoekers

def main():
    do_meting() # eerste meting direct bij het starten

    while True:
        if utime.time() - laatste_meting >= meet_interval:
            do_meting()

        try:
            client, addr = s.accept()
            handle_client(client)
        except OSError:
            continue

if __name__ == "__main__":
    main()
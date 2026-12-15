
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
import network, socket, gc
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
matrix_metingen = [] # laatste 8 metingen voor de matrix
laatste_licht = 0
start_tijd = utime.time()
laatste_meting = start_tijd

#vars check
if brightness < 0 or brightness > 15:
    raise ValueError("Brightness must be between 0 and 15")

#functions
def read_light():
    raw = licht.read_u16()
    print("ADC:", raw)
    return round(raw / 65535 * 100) # relatieve ADC waarde, geen lux

def draw_bar(procent):
    procent = max(0, min(100, procent))
    matrix_metingen.append(procent)

    if len(matrix_metingen) > 8:
        matrix_metingen.pop(0)

    display.fill(0)

    offset = 8 - len(matrix_metingen)

    for x, waarde in enumerate(matrix_metingen):
        hoogte = round(waarde / 100 * 7)

        if hoogte > 0:
            display.vline(offset + x, 8 - hoogte, hoogte, 1)

    display.show()

def build_page():
    rows = ""

    for tijd, waarde in reversed(metingen): # nieuwste meting bovenaan
        rows += "<tr><td>{}</td><td>{}%</td></tr>".format(tijd, waarde)

    if rows == "":
        rows = '<tr><td colspan="2">Nog geen metingen.</td></tr>'

    pagina = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="2">
<title>Lichtmeter</title>
<style>
*{box-sizing:border-box}
body{margin:0;min-height:100vh;font-family:Roboto,Arial,sans-serif;background:#0b1020;color:#f2f4f8;padding:32px 16px}
main{width:100%;max-width:560px;margin:auto}
header{margin-bottom:24px}
.tag{color:#7c9dff;font-size:.8rem;font-weight:700;letter-spacing:.15em}
h1{font-size:2rem;margin:8px 0}
.subtitle{color:#929db5;margin:0}
.card{background:#151e33;border:1px solid #293653;border-radius:18px;padding:24px;margin-bottom:24px}
.label{font-size:.8rem;color:#929db5;letter-spacing:.1em}
.value{font-size:4rem;font-weight:700;letter-spacing:-.06em;margin:12px 0}
.value span{font-size:1.5rem;color:#7c9dff;margin-left:4px}
.meter{height:10px;background:#293653;border-radius:20px;overflow:hidden}
.meter div{height:100%;background:#7c9dff;border-radius:20px}
.note{font-size:.8rem;color:#929db5;margin:14px 0 0}
.history-head{display:flex;justify-content:space-between;align-items:center;margin-bottom:12px}
h2{font-size:1.1rem;margin:0}
.history-head span{font-size:.8rem;color:#929db5}
table{width:100%;border-collapse:collapse;background:#151e33;border-radius:14px;overflow:hidden}
td,th{padding:14px 16px;text-align:left;border-bottom:1px solid #293653}
th{font-size:.75rem;color:#929db5;font-weight:600}
td{font-size:.9rem}
td:last-child{color:#7c9dff;font-weight:700}
tr:last-child td{border-bottom:none}
</style>
</head>
<body>
<main>
<header>
<div class="tag">O2-TI / SENSOR</div>
<h1>Lichtmeter</h1>
<p class="subtitle">Live metingen van de GL5537 lichtsensor</p>
</header>

<section class="card">
<div class="label">HUIDIG LICHTNIVEAU</div>
<div class="value">""" + str(laatste_licht) + """<span>%</span></div>
<div class="meter"><div style="width:""" + str(laatste_licht) + """%;"></div></div>
<p class="note">Automatische meting iedere 2 seconden. Laatste 10 metingen worden bewaard.</p>
</section>

<section>
<div class="history-head">
<h2>Meetgeschiedenis</h2>
<span>Laatste 10</span>
</div>
<table>
<tr><th>Tijd sinds start</th><th>Licht</th></tr>"""
    pagina += rows + """</table>
</section>
</main>
</body>
</html>"""

    return pagina

def send_page(client, status, body):
    body = body.encode("utf-8")
    header = "HTTP/1.1 {}\r\nContent-Type: text/html; charset=utf-8\r\nContent-Length: {}\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n".format(status, len(body))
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
        request = client.recv(1024)

        if request:
            send_page(client, "200 OK", build_page())

    except Exception as e:
        print("web dingen kapot:", e)
    finally:
        client.close()
        gc.collect()

def create_server():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("0.0.0.0", 80))
    server.listen(2)
    server.settimeout(0.05)
    return server

def socket_timeout(e):
    message = str(e).lower()
    code = e.args[0] if e.args else None

    return code in (11, 110, -11, -110) or any(term in message for term in ("timed out", "etimedout", "eagain", "ewouldblock"))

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

try:
    s.close() # close previous server if it still exists
except:
    pass

s = create_server()

def main():
    global s

    do_meting() # eerste meting direct bij het starten

    while True:
        if utime.time() - laatste_meting >= meet_interval:
            do_meting()

        try:
            client, addr = s.accept()
            handle_client(client)

        except OSError as e:
            if socket_timeout(e):
                continue

            print("server socket kapot:", e)

            try:
                s.close()
            except:
                pass

            utime.sleep(1)

            try:
                s = create_server()
                print("Webserver opnieuw gestart.")
            except OSError as restart_error:
                print("server restart mislukt:", restart_error)
                utime.sleep(1)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Server stopped.")
    finally:
        s.close()
        print("Server socket closed.")

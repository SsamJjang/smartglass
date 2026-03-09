from luma.core.interface.serial import spi
from luma.oled.device import ssd1306
from PIL import Image, ImageDraw, ImageFont
import time
import sys
import os
import threading
import queue
import urllib.request
import urllib.parse
import json
import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer

# SPI setup
serial = spi(port=0, device=0, gpio_DC=25, gpio_RST=24)
device = ssd1306(serial, width=128, height=64, rotate=1)
device.clear()

def load_sprites(filepath):
    sprites = {}
    current_sprite = None
    if not os.path.exists(filepath):
        print(f"❌ ERROR: Cannot find '{filepath}'")
        return sprites
    with open(filepath, 'r') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('['): continue
            if line.startswith('!'):
                current_sprite = line[1:]
                sprites[current_sprite] = []
            elif current_sprite:
                sprites[current_sprite].append(line)
    return sprites

def draw_sprite(draw_obj, sprite, start_x, start_y):
    if not sprite: return
    for y, row in enumerate(sprite):
        for x, pixel in enumerate(row):
            if pixel == '1':
                draw_obj.point((start_x + x, start_y + y), fill=1)

# --- GLOBALS ---
current_temp = "--"
current_condition = "cloudy"
h_str = "--"
m_str = "--"
notification_queue = queue.Queue()
active_notifications = [] 
wifi_active = False

# New Call Variables
is_calling = False
caller_name = ""

# --- WI-FI FETCHER (OPEN-METEO) ---
def fetch_wifi_data():
    global current_temp, current_condition, wifi_active
    try:
        url = "https://api.open-meteo.com/v1/forecast?latitude=37.3925806&longitude=126.6449333&current_weather=true"
        req = urllib.request.Request(url, headers={'User-Agent': 'Smartglass/2.0'})
        response = urllib.request.urlopen(req, timeout=5) 
        data = json.loads(response.read())
        
        current_temp = str(int(round(data['current_weather']['temperature'])))
        code = data['current_weather']['weathercode']
        
        if code == 0: current_condition = "sunny"
        elif code in [1, 2, 3, 45, 48]: current_condition = "cloudy"
        elif code in [51, 53, 55, 61, 63, 65, 80, 81, 82]: current_condition = "rainy"
        elif code in [71, 73, 75, 77, 85, 86]: current_condition = "snowy"
        else: current_condition = "cloudy"
            
        wifi_active = True
    except Exception as e:
        print(f"⚠️ Network fetch failed: {e}")
        wifi_active = False

# --- LOCAL HTTP SERVER ---
class NotificationHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query)
        
        if parsed.path == "/add":
            domain = params.get('domain', [''])[0].strip().lower()
            title = params.get('title', [''])[0].strip()
            if title:
                notification_queue.put({"action": "add", "domain": domain, "title": title})
            self.send_response(200)
            
        elif parsed.path == "/remove":
            domain = params.get('domain', [''])[0].strip().lower()
            title = params.get('title', [''])[0].strip()
            if title:
                notification_queue.put({"action": "remove", "domain": domain, "title": title})
            self.send_response(200)
            
        elif parsed.path == "/call":
            caller = params.get('caller', ['Unknown'])[0].strip().lower()
            notification_queue.put({"action": "call", "caller": caller})
            self.send_response(200)
            
        elif parsed.path == "/endcall":
            notification_queue.put({"action": "endcall"})
            self.send_response(200)
            
        else:
            self.send_response(404)
            
        self.end_headers()
        self.wfile.write(b"OK")

    def log_message(self, format, *args):
        pass

def http_listener():
    server = HTTPServer(('0.0.0.0', 5000), NotificationHandler)
    server.serve_forever()

server_thread = threading.Thread(target=http_listener, daemon=True)
server_thread.start()

# --- ASSET LOADING ---
script_dir = os.path.dirname(os.path.abspath(__file__))
wifi_sprites = load_sprites(os.path.join(script_dir, 'assets', 'wifi.txt'))
time_sprites = load_sprites(os.path.join(script_dir, 'assets', 'time.txt'))
weather_sprites = load_sprites(os.path.join(script_dir, 'assets', 'weather.txt'))
temp_sprites = load_sprites(os.path.join(script_dir, 'assets', 'temperature.txt'))
notification_sprites = load_sprites(os.path.join(script_dir, 'assets', 'notification.txt'))
call_sprites = load_sprites(os.path.join(script_dir, 'assets', 'call.txt')) 
font_sprites = load_sprites(os.path.join(script_dir, 'assets', 'font.txt')) 

img = Image.new("1", (device.width, device.height), 0)
draw = ImageDraw.Draw(img)
font = ImageFont.load_default() 

try:
    # Set to current time to prevent a double network fetch on boot
    last_wifi_check = time.time()
    threading.Thread(target=fetch_wifi_data, daemon=True).start()
    
    while True:
        try:
            # 1. Update the time every single loop so it is perfectly live
            now = datetime.datetime.now()
            h_str = str(now.hour).zfill(2)
            m_str = str(now.minute).zfill(2)
            
            # 2. Only fetch the weather over the internet every 15 minutes
            # 2. Smart Weather Fetching
            current_time = time.time()
            # If Wi-Fi is active, wait 15 minutes (900s). If offline, retry every 15 seconds!
            check_interval = 900 if wifi_active else 15
            
            if current_time - last_wifi_check > check_interval:
                threading.Thread(target=fetch_wifi_data, daemon=True).start()
                last_wifi_check = current_time

            draw.rectangle((0, 0, device.width, device.height), fill=0)
            
            # --- PROCESS QUEUE (Non-blocking) ---
            while True:
                try:
                    new_notif = notification_queue.get_nowait()
                except queue.Empty:
                    break
                    
                action = new_notif.get("action")
                
                if action == "add":
                    item = {"domain": new_notif["domain"], "title": new_notif["title"]}
                    for i, n in enumerate(active_notifications):
                        if n["domain"] == item["domain"] and n["title"] == item["title"]:
                            active_notifications.pop(i)
                            break
                    active_notifications.insert(0, item) 
                    if len(active_notifications) > 20: active_notifications.pop()
                        
                elif action == "remove":
                    for i, n in enumerate(active_notifications):
                        if n["domain"] == new_notif["domain"] and n["title"] == new_notif["title"]:
                            active_notifications.pop(i)
                            break
                            
                elif action == "call":
                    is_calling = True
                    caller_name = new_notif.get("caller", "unknown")
                    
                elif action == "endcall":
                    is_calling = False

            # --- TOP STATUS BAR (ALWAYS VISIBLE) ---
            status_icon = 'good' if wifi_active else 'bad'
            draw_sprite(draw, wifi_sprites.get(status_icon), 2, 2) 
            
            if h_str != "--" and m_str != "--":
                draw_sprite(draw, time_sprites.get(h_str[0]), 36, 2)
                draw_sprite(draw, time_sprites.get(h_str[1]), 42, 2)
                
                if int(time.time() * 2) % 2 == 0:
                    draw.point((49, 4), fill=1)
                    draw.point((49, 7), fill=1)
                    
                draw_sprite(draw, time_sprites.get(m_str[0]), 52, 2)
                draw_sprite(draw, time_sprites.get(m_str[1]), 58, 2)

            # --- MAIN SCREEN CONTENT ---
            # --- MAIN SCREEN CONTENT ---
            if is_calling:
                # INCOMING CALL UI (MOVED HIGHER)
                # Pushed up to y=26 (previously 38) to sit closer to the status bar
                draw_sprite(draw, call_sprites.get('call'), 0, 26)
                
                # Draw custom pixel font for Caller ID below the icon
                # Shifted up to y=83 (previously 95) to follow the icon
                start_x = 2
                start_y = 83 
                
                for char in caller_name:
                    if char == ' ':
                        start_x += 4
                        continue
                    if char in font_sprites:
                        char_width = len(font_sprites[char][0])
                        if start_x + char_width > 60: 
                            start_x = 2
                            start_y += 10
                            
                        draw_sprite(draw, font_sprites[char], start_x, start_y)
                        start_x += char_width + 1

            else:
                # NORMAL DASHBOARD
                if current_temp != "--":
                    draw_sprite(draw, weather_sprites.get(current_condition), 2, 20)
                    start_x = 30
                    for digit in current_temp:
                        if digit == "-": 
                            draw.rectangle((start_x, 25, start_x+4, 26), fill=1)
                            start_x += 6
                        else:
                            draw_sprite(draw, temp_sprites.get(digit), start_x, 20) 
                            start_x += 11 
                    draw_sprite(draw, temp_sprites.get('degree'), start_x, 20)
                    draw_sprite(draw, temp_sprites.get('c'), start_x + 5, 22)

                start_y = 110 
                display_notifs = active_notifications[:4]
                
                for notif in reversed(display_notifs): 
                    domain = notif.get("domain", "")
                    title = notif.get("title", "")
                    original_title = notif.get("title", "")
                    
                    sprite_key = "notification"
                    if "gmail" in domain or "gmail" in title.lower(): sprite_key = "gmail"
                    elif "youtube" in domain or "youtube" in title.lower(): sprite_key = "youtube"
                    elif "facebook" in domain or "facebook" in title.lower(): sprite_key = "facebook"
                    elif "instagram" in domain or "instagram" in title.lower(): sprite_key = "instagram"
                    elif "apex" in domain or "apexsns" in domain or "apex" in title.lower() or "apexsns" in title.lower() or "new message from" in title.lower(): sprite_key = "apex"
                    elif "google" in domain or "google" in title.lower(): sprite_key = "google"

                    draw_sprite(draw, notification_sprites.get('frame'), 2, start_y)
                    
                    if sprite_key == "notification":
                        # Draw generic notification icon
                        draw_sprite(draw, notification_sprites.get('notification'), 6, start_y + 3)
                        
                        # Strip non-ASCII to be safe, default to "notif" if empty
                        safe_title = "".join([c for c in original_title if ord(c) < 128])
                        if not safe_title: safe_title = "notif"
                        
                        # Draw custom pixel font
                        text_start_x = 10  # Start drawing right after the icon
                        text_start_y = start_y + 4  # Align vertically with the icon
                        
                        for char in safe_title.lower():
                            if char == ' ':
                                text_start_x += 4
                                continue
                            if char in font_sprites:
                                char_width = len(font_sprites[char][0])
                                # Stop drawing if it hits the right edge of the glass
                                if text_start_x + char_width > 60: 
                                    break 
                                    
                                draw_sprite(draw, font_sprites[char], text_start_x, text_start_y)
                                text_start_x += char_width + 1
                    else:
                        draw_sprite(draw, notification_sprites.get(sprite_key), 6, start_y + 3)
                        
                    start_y -= 17

            device.display(img)
            
        except Exception as e:
            # Prevents an unexpected error from permanently freezing the loop
            print(f"⚠️ Render Loop Error: {e}")
            
        time.sleep(0.1)

except KeyboardInterrupt:
    device.clear()
    sys.exit()

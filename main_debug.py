from luma.core.interface.serial import spi
from luma.oled.device import ssd1306
from PIL import Image, ImageDraw, ImageFont
import sys
import os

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

# --- ASSET LOADING ---
script_dir = os.path.dirname(os.path.abspath(__file__))
wifi_sprites = load_sprites(os.path.join(script_dir, 'assets', 'wifi.txt'))
time_sprites = load_sprites(os.path.join(script_dir, 'assets', 'time.txt'))
weather_sprites = load_sprites(os.path.join(script_dir, 'assets', 'weather.txt'))
temp_sprites = load_sprites(os.path.join(script_dir, 'assets', 'temperature.txt'))

font = ImageFont.load_default() 

# --- DEFAULT STATE ---
state = {
    "wifi": "good",
    "time_h": "12",
    "time_m": "34",
    "weather": "sunny",
    "temp": "18"
}

def render_screen():
    img = Image.new("1", (device.width, device.height), 0)
    draw = ImageDraw.Draw(img)

    # Top Status Bar
    draw_sprite(draw, wifi_sprites.get(state["wifi"]), 2, 2)
    
    # Time
    h_str = state["time_h"].zfill(2)
    m_str = state["time_m"].zfill(2)
    draw_sprite(draw, time_sprites.get(h_str[0]), 36, 2)
    draw_sprite(draw, time_sprites.get(h_str[1]), 42, 2)
    draw.point((49, 4), fill=1) 
    draw.point((49, 7), fill=1)
    draw_sprite(draw, time_sprites.get(m_str[0]), 52, 2)
    draw_sprite(draw, time_sprites.get(m_str[1]), 58, 2)

    # Weather Widget
    draw_sprite(draw, weather_sprites.get(state["weather"]), 2, 20)
    
    # Temperature 
    start_x = 30
    for digit in str(state["temp"]):
        draw_sprite(draw, temp_sprites.get(digit), start_x, 20)
        start_x += 11 
        
    draw_sprite(draw, temp_sprites.get('degree'), start_x, 20)
    draw_sprite(draw, temp_sprites.get('c'), start_x + 5, 22)

    # Bottom Buttons
    draw.rounded_rectangle((2, 90, 62, 106), radius=3, outline=1)
    draw.text((16, 94), "INSTA...", font=font, fill=1)
    draw.rectangle((4, 93, 12, 103), outline=1) 

    draw.rounded_rectangle((2, 110, 62, 126), radius=3, outline=1)
    draw.text((16, 114), "APEX", font=font, fill=1)
    draw.ellipse((4, 113, 10, 119), outline=1) 
    draw.ellipse((6, 117, 12, 123), outline=1) 

    device.display(img)

# Initial render
render_screen()

# --- CLI OS LOOP ---
print("\n" + "="*40)
print("🛠️  SMARTGLASS DEBUG CLI OS 🛠️")
print("="*40)
print("Commands:")
print("  wifi [good/bad]         (e.g., wifi bad)")
print("  time [HH:MM]            (e.g., time 09:05)")
print("  weather [condition]     (e.g., weather rainy)")
print("  temp [number]           (e.g., temp -5)")
print("  exit                    (closes debug mode)")
print("-" * 40)

while True:
    try:
        cmd_input = input("debug> ").strip().lower().split(" ", 1)
        if not cmd_input or cmd_input[0] == "": continue
        
        action = cmd_input[0]
        val = cmd_input[1] if len(cmd_input) > 1 else ""

        if action == "exit":
            print("Exiting debug mode...")
            device.clear()
            sys.exit(0)
        elif action == "wifi":
            state["wifi"] = val
        elif action == "weather":
            state["weather"] = val
        elif action == "temp":
            state["temp"] = val
        elif action == "time":
            if ":" in val:
                h, m = val.split(":")
                state["time_h"] = h
                state["time_m"] = m
        else:
            print("Unknown command. Try: weather, temp, time, wifi, or exit.")
            continue
            
        render_screen()
        print(f"✅ Display updated: {action} is now {val}")

    except KeyboardInterrupt:
        print("\nExiting debug mode...")
        device.clear()
        sys.exit(0)
    except Exception as e:
        print(f"⚠️ Error processing command: {e}")
from luma.core.interface.serial import spi
from luma.oled.device import ssd1306
from PIL import Image, ImageDraw, ImageFont
import time
import sys
import os

# SPI setup
serial = spi(port=0, device=0, gpio_DC=25, gpio_RST=24)
device = ssd1306(serial, width=128, height=64, rotate=1)
device.clear()

# Upgraded Parser with Debugging
def load_sprites(filepath):
    sprites = {}
    current_sprite = None
    
    # Check if the file actually exists where Python is looking
    if not os.path.exists(filepath):
        print(f"❌ ERROR: Cannot find '{filepath}'. Are you in the right directory?")
        return sprites

    with open(filepath, 'r') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('['): 
                continue
            
            if line.startswith('!'):
                current_sprite = line[1:]
                sprites[current_sprite] = []
            elif current_sprite:
                sprites[current_sprite].append(line)
                
    print(f"✅ Loaded {len(sprites)} items from {filepath}")
    return sprites

def draw_sprite(draw_obj, sprite, start_x, start_y):
    if not sprite: 
        return
    for y, row in enumerate(sprite):
        for x, pixel in enumerate(row):
            if pixel == '1':
                draw_obj.point((start_x + x, start_y + y), fill="white")

# Get the absolute path of the directory where this script lives
script_dir = os.path.dirname(os.path.abspath(__file__))

# Load assets using the absolute path
print("--- Loading Assets ---")
wifi_sprites = load_sprites(os.path.join(script_dir, 'assets', 'wifi.txt'))
battery_sprites = load_sprites(os.path.join(script_dir, 'assets', 'battery.txt'))
time_sprites = load_sprites(os.path.join(script_dir, 'assets', 'time.txt'))
weather_sprites = load_sprites(os.path.join(script_dir, 'assets', 'weather.txt'))
temp_sprites = load_sprites(os.path.join(script_dir, 'assets', 'temperature.txt'))
print("----------------------")

img = Image.new("1", (device.width, device.height), 0)
draw = ImageDraw.Draw(img)
font = ImageFont.load_default() 

print("Smartglass UI is live. Press Ctrl+C to exit.")

try:
    while True:
        draw.rectangle((0, 0, device.width, device.height), fill="black")

        # --- TOP STATUS BAR ---
        draw_sprite(draw, wifi_sprites.get('good'), 2, 2)
        draw_sprite(draw, battery_sprites.get('100'), 20, 2)
        
        # Time: 12:34
        draw_sprite(draw, time_sprites.get('1'), 38, 2)
        draw_sprite(draw, time_sprites.get('2'), 42, 2)
        draw.point((48, 4), fill="white")
        draw.point((48, 7), fill="white")
        draw_sprite(draw, time_sprites.get('3'), 50, 2)
        draw_sprite(draw, time_sprites.get('4'), 55, 2)

        # --- WEATHER WIDGET ---
        draw_sprite(draw, weather_sprites.get('cloudy'), 2, 20)
        
        # Temperature: 18°C
        draw_sprite(draw, temp_sprites.get('1'), 30, 16)
        draw_sprite(draw, temp_sprites.get('8'), 39, 16)
        draw_sprite(draw, temp_sprites.get('degree'), 51, 16)
        draw_sprite(draw, temp_sprites.get('c'), 55, 18)

        # --- BOTTOM MENU BUTTONS ---
        draw.rounded_rectangle((2, 90, 62, 106), radius=3, outline="white")
        draw.text((16, 94), "INSTA...", font=font, fill="white")
        draw.rectangle((4, 93, 12, 103), outline="white") 

        draw.rounded_rectangle((2, 110, 62, 126), radius=3, outline="white")
        draw.text((16, 114), "APEX", font=font, fill="white")
        draw.ellipse((4, 113, 10, 119), outline="white") 
        draw.ellipse((6, 117, 12, 123), outline="white") 

        device.display(img)
        time.sleep(0.1)

except KeyboardInterrupt:
    print("\nShutting down display...")
    device.clear()
    sys.exit()
from luma.core.interface.serial import spi
from luma.oled.device import ssd1306
from luma.core.render import canvas
from PIL import ImageFont
import time

# SPI setup
serial = spi(port=0, device=0, gpio_DC=25, gpio_RST=24)

# SSD1309 works using ssd1306 class
device = ssd1306(serial, width=128, height=64)

# Clear screen
device.clear()

# Draw something
with canvas(device) as draw:
    draw.text((20, 20), "checking this shit again", fill="white")
    draw.text((25, 35), "ts working?", fill="white")

time.sleep(5)

device.clear()

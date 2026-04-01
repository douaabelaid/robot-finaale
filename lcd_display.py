"""
LCD_DISPLAY.PY - I2C LCD 16x2 Display Driver (HD44780 via PCF8574)
For Jetson Nano - shows exercise status, reps, phase, and time remaining
Date: 2025
"""

import time
import threading

try:
    import smbus2
    _SMBUS_AVAILABLE = True
except ImportError:
    _SMBUS_AVAILABLE = False
    print("⚠️  smbus2 not installed. Run: pip3 install smbus2")


# ── HD44780 via I2C (PCF8574 backpack) constants ────────────────────────────
LCD_CHR  = 1   # Character mode
LCD_CMD  = 0   # Command mode

LCD_LINE_1 = 0x80
LCD_LINE_2 = 0xC0

LCD_BACKLIGHT_ON  = 0x08
LCD_BACKLIGHT_OFF = 0x00

ENABLE = 0b00000100

E_PULSE = 0.0005
E_DELAY = 0.0005


class LCDDisplay:
    """
    16x2 I2C LCD Driver for Jetson Nano (HD44780 + PCF8574 I2C backpack)

    Wiring:
        LCD SDA → Jetson Pin 3 (I2C1 SDA)
        LCD SCL → Jetson Pin 5 (I2C1 SCL)
        LCD VCC → 5V (Pin 4 or 2)
        LCD GND → GND (Pin 6)

    Default I2C address: 0x27 (try 0x3F if 0x27 doesn't work)
    To scan: sudo i2cdetect -y -r 1
    """

    def __init__(self, config: dict = None):
        self.config  = config or {}
        self.address = self.config.get('i2c_address', 0x27)
        self.bus_num = self.config.get('i2c_bus', 1)
        self.enabled = _SMBUS_AVAILABLE
        self._bus    = None
        self._lock   = threading.Lock()
        self._backlight = LCD_BACKLIGHT_ON

    def start(self):
        """Initialize the LCD"""
        if not self.enabled:
            print("❌ LCD: smbus2 not available")
            return False
        try:
            self._bus = smbus2.SMBus(self.bus_num)
            self._init_lcd()
            print(f"✅ LCD initialized (I2C addr=0x{self.address:02X}, bus={self.bus_num})")
            return True
        except Exception as e:
            print(f"❌ LCD init error: {e}")
            print("   Check wiring and run: sudo i2cdetect -y -r 1")
            self.enabled = False
            return False

    def _init_lcd(self):
        """Initialize HD44780 in 4-bit mode"""
        self._write_cmd(0x33)
        self._write_cmd(0x32)
        self._write_cmd(0x06)
        self._write_cmd(0x0C)
        self._write_cmd(0x28)
        self._write_cmd(0x01)
        time.sleep(E_DELAY)

    def _write_cmd(self, cmd):
        self._write_byte(cmd, LCD_CMD)

    def _write_char(self, char):
        self._write_byte(ord(char), LCD_CHR)

    def _write_byte(self, bits, mode):
        if not self._bus:
            return
        high = mode | (bits & 0xF0) | self._backlight
        low  = mode | ((bits << 4) & 0xF0) | self._backlight
        self._bus.write_byte(self.address, high)
        self._toggle_enable(high)
        self._bus.write_byte(self.address, low)
        self._toggle_enable(low)

    def _toggle_enable(self, bits):
        time.sleep(E_DELAY)
        self._bus.write_byte(self.address, bits | ENABLE)
        time.sleep(E_PULSE)
        self._bus.write_byte(self.address, bits & ~ENABLE)
        time.sleep(E_DELAY)

    def _set_line(self, line: int, text: str):
        if not self.enabled or not self._bus:
            return
        text = text[:16].ljust(16)
        addr = LCD_LINE_1 if line == 1 else LCD_LINE_2
        self._write_cmd(addr)
        for char in text:
            self._write_char(char)

    def show(self, line1: str = "", line2: str = ""):
        """Show two lines of text on LCD"""
        if not self.enabled:
            print(f"[LCD] {line1} | {line2}")
            return
        with self._lock:
            self._set_line(1, line1)
            self._set_line(2, line2)

    def clear(self):
        if not self.enabled or not self._bus:
            return
        with self._lock:
            self._write_cmd(0x01)
            time.sleep(E_DELAY)

    def backlight(self, on: bool):
        self._backlight = LCD_BACKLIGHT_ON if on else LCD_BACKLIGHT_OFF
        if self._bus:
            with self._lock:
                self._bus.write_byte(self.address, self._backlight)

    def stop(self):
        self.clear()
        self.backlight(False)
        if self._bus:
            self._bus.close()
        print("🛑 LCD stopped")

    # ── High-level display methods ─────────────────────────────────────────────

    def show_boot(self):
        self.show("FitnessCoach V2", "  Starting...   ")
        time.sleep(2)

    def show_ready(self):
        self.show("READY", "Press SPACE lock")

    def show_locked(self, user_id: str):
        self.show("LOCKED", f"User: {user_id[:10]}")

    def show_status(self, exercise: str, reps: int, phase: str, time_remaining: int):
        mins = time_remaining // 60
        secs = time_remaining % 60
        line1 = f"{exercise[:6].upper()} R:{reps:<3}"
        line2 = f"{phase[:6].upper()} {mins:02d}:{secs:02d}"
        self.show(line1, line2)

    def show_error(self, error_msg: str):
        self.show("ERROR:", error_msg[:16])

    def show_rep(self, exercise: str, rep_count: int):
        self.show(f"REP {rep_count} !", exercise[:16].upper())
        time.sleep(0.5)
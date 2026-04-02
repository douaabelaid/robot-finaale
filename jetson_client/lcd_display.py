"""
LCD_DISPLAY.PY - I2C LCD 16x2 Display Driver (HD44780 via PCF8574)
For Jetson Nano
Shows: QR code URL / lock status / exercise name / rep count / phase / timer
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

    Config keys:
        i2c_address : int  — PCF8574 I2C address (default 0x27)
        bus         : int  — I2C bus number      (default 1)
    """

    def __init__(self, config: dict = None):
        self.config  = config or {}
        self.address = self.config.get('i2c_address', 0x27)
        # Support 'bus' (config.yaml) and legacy 'i2c_bus' key
        self.bus_num = self.config.get('bus', self.config.get('i2c_bus', 1))
        self.enabled    = _SMBUS_AVAILABLE
        self._bus       = None
        self._lock      = threading.Lock()
        self._backlight = LCD_BACKLIGHT_ON

    # ── Initialisation ─────────────────────────────────────────────────────────

    def start(self) -> bool:
        """Open I2C bus and initialise the HD44780 controller."""
        if not self.enabled:
            print("❌ LCD: smbus2 not available")
            return False
        try:
            self._bus = smbus2.SMBus(self.bus_num)
            self._init_lcd()
            print(f"✅ LCD initialised  (I2C addr=0x{self.address:02X}, bus={self.bus_num})")
            return True
        except Exception as e:
            print(f"❌ LCD init error: {e}")
            print("   Check wiring and run: sudo i2cdetect -y -r 1")
            self.enabled = False
            return False

    def _init_lcd(self):
        """Initialise HD44780 in 4-bit mode."""
        self._write_cmd(0x33)
        self._write_cmd(0x32)
        self._write_cmd(0x06)
        self._write_cmd(0x0C)
        self._write_cmd(0x28)
        self._write_cmd(0x01)
        time.sleep(E_DELAY)

    # ── Low-level I/O ──────────────────────────────────────────────────────────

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
        text = text[:16].ljust(16)   # exactly 16 chars
        addr = LCD_LINE_1 if line == 1 else LCD_LINE_2
        self._write_cmd(addr)
        for char in text:
            self._write_char(char)

    # ── Public primitives ──────────────────────────────────────────────────────

    def show(self, line1: str = "", line2: str = ""):
        """Write two lines of text (truncated / padded to 16 chars each)."""
        if not self.enabled:
            print(f"[LCD] {line1} | {line2}")
            return
        with self._lock:
            self._set_line(1, line1)
            self._set_line(2, line2)

    def clear(self):
        """Send clear-display command."""
        if not self.enabled or not self._bus:
            return
        with self._lock:
            self._write_cmd(0x01)
            time.sleep(E_DELAY)

    def backlight(self, on: bool):
        """Turn backlight on or off."""
        self._backlight = LCD_BACKLIGHT_ON if on else LCD_BACKLIGHT_OFF
        if self._bus:
            with self._lock:
                self._bus.write_byte(self.address, self._backlight)

    def stop(self):
        """Clear display, turn off backlight and close I2C bus."""
        self.clear()
        self.backlight(False)
        if self._bus:
            self._bus.close()
        print("🛑 LCD stopped")

    # ── High-level display methods ─────────────────────────────────────────────

    def show_boot(self):
        """Splash screen shown at startup."""
        self.show("FitnessCoach V2", "  Starting...   ")
        time.sleep(2)

    def show_ready(self):
        """Idle message when no user is locked."""
        self.show("READY", "Scan QR / SPACE")

    def show_locked(self, user_id: str):
        """Confirm person lock with user identifier."""
        self.show("LOCKED", f"User: {user_id[:10]}")

    def show_error(self, error_msg: str):
        """Display an error message."""
        self.show("ERROR:", error_msg[:16])

    # ── QR / URL display ───────────────────────────────────────────────────────

    def show_qr(self, url: str):
        """
        Display the web-dashboard URL across both lines so the user knows
        what address to open on their phone.

        Example for 'http://192.168.1.5:8080':
            Line 1: "192.168.1.5:808 "
            Line 2: "0  <- open me!  "

        Example for a short URL that fits on one line:
            Line 1: "Scan QR code:   "
            Line 2: "192.168.1.5:808 "
        """
        # Strip protocol prefix to save space
        clean = url.replace('https://', '').replace('http://', '')

        if len(clean) <= 16:
            self.show("Scan QR code:", clean)
        else:
            # Split at character 16 and fill both lines
            line1 = clean[:16]
            line2 = clean[16:32]      # up to 16 more chars
            self.show(line1, line2)

    def show_url(self, url: str):
        """Alias for show_qr — shows URL for phone scanning."""
        self.show_qr(url)

    # ── Lock / exercise / rep status ───────────────────────────────────────────

    def show_lock_status(self, locked: bool, exercise: str, reps: int):
        """
        Dynamic status line:

        When LOCKED:
            Line 1: "SQUAT  [LOCKED] "   (exercise + lock indicator)
            Line 2: "Reps: 12        "

        When SEARCHING:
            Line 1: "-- SEARCHING -- "
            Line 2: "SQUAT           "
        """
        ex = exercise.upper()[:6]   # max 6 chars for exercise name

        if locked:
            # Line 1: exercise name left, LOCKED right, padded to 16
            # e.g.  "SQUAT  [LOCKED] "
            label = f"{ex}  [LOCKED]"
            line1 = label[:16].ljust(16)
            line2 = f"Reps: {reps:<10}"   # "Reps: 12        "
        else:
            line1 = "-- SEARCHING -- "
            line2 = ex.ljust(16)

        self.show(line1, line2)

    def show_status(self, exercise: str, reps: int, phase: str, time_remaining: int):
        """
        Compact status while session is running:
            Line 1: "SQUAT   Reps:12 "
            Line 2: "UP    05:30     "
        """
        mins  = time_remaining // 60
        secs  = time_remaining % 60
        ex    = exercise[:5].upper()
        ph    = phase[:5].upper()
        line1 = f"{ex:<6}  Reps:{reps:<3}"
        line2 = f"{ph:<6}{mins:02d}:{secs:02d}     "
        self.show(line1[:16], line2[:16])

    # ── Rep milestone flash ────────────────────────────────────────────────────

    def show_rep_flash(self, exercise: str, rep_count: int):
        """
        Flash a congratulatory rep milestone for 0.8 s:
            Line 1: ">> REP  10  !<< "
            Line 2: "    SQUAT       "
        The caller should resume normal display on the next cycle.
        """
        ex     = exercise[:6].upper()
        line1  = f">> REP {rep_count:>3}  ! <<"
        line2  = f"    {ex:<12}"
        self.show(line1[:16], line2[:16])
        time.sleep(0.8)

    def show_rep(self, exercise: str, rep_count: int):
        """Legacy single-rep display (kept for backward compatibility)."""
        self.show(f"REP {rep_count} !", exercise[:16].upper())
        time.sleep(0.5)
"""
BLUETOOTH_AUDIO.PY - Gestion audio Bluetooth
Connexion via bluetoothctl + routing PulseAudio
Auto-découverte si MAC non configuré
Fallback silencieux si BT indisponible
"""

import subprocess
import re
import time


class BluetoothAudio:
    """
    Gère la connexion Bluetooth et le routing audio PulseAudio
    
    Workflow:
    1. Power ON Bluetooth
    2. Scan ou connect direct (selon config)
    3. Pairing + Connection
    4. Routing PulseAudio vers sink Bluetooth
    
    Fallback: Si BT indisponible, continue sans crash
    """
    
    def __init__(self, config: dict = None):
        """
        Initialise le gestionnaire Bluetooth
        
        Args:
            config: {
                'enabled': True,
                'device_mac': 'auto' ou 'XX:XX:XX:XX:XX:XX',
                'auto_connect': True,
                'device_name': 'Speaker' (optionnel, pour auto-scan)
            }
        """
        self.config = config or {}
        self.enabled = self.config.get('enabled', True)
        self.device_mac = self.config.get('device_mac', 'auto')
        self.auto_connect = self.config.get('auto_connect', True)
        self.device_name = self.config.get('device_name', '')
        
        self.connected = False
        self.sink_name = None
        
        if not self.enabled:
            print("ℹ️  Bluetooth désactivé dans la configuration")
            return
        
        # Vérifier si bluetoothctl est disponible
        if not self._check_bluetooth_available():
            print("⚠️  Bluetooth non disponible (bluetoothctl manquant)")
            return
        
        print("✅ Module Bluetooth initialisé")
    
    def _check_bluetooth_available(self) -> bool:
        """Vérifie si bluetoothctl est disponible"""
        try:
            result = subprocess.run(
                ['which', 'bluetoothctl'],
                capture_output=True,
                timeout=2
            )
            return result.returncode == 0
        except:
            return False
    
    def _run_command(self, cmd: list, timeout: int = 10) -> tuple:
        """
        Execute une commande système
        
        Returns:
            (success: bool, output: str)
        """
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            return result.returncode == 0, result.stdout
        except subprocess.TimeoutExpired:
            print(f"⚠️  Timeout: {' '.join(cmd)}")
            return False, ""
        except Exception as e:
            print(f"⚠️  Erreur commande: {e}")
            return False, ""
    
    def _bluetoothctl(self, command: str, timeout: int = 10) -> tuple:
        """
        Execute une commande bluetoothctl
        
        Args:
            command: Commande (ex: "power on", "scan on")
        
        Returns:
            (success: bool, output: str)
        """
        return self._run_command(['bluetoothctl', command], timeout)
    
    def power_on(self) -> bool:
        """Active le Bluetooth"""
        if not self.enabled:
            return False
        
        print("🔌 Activation Bluetooth...")
        success, output = self._bluetoothctl("power on")
        
        if success or "succeeded" in output.lower():
            print("✅ Bluetooth activé")
            return True
        else:
            print("⚠️  Impossible d'activer Bluetooth")
            return False
    
    def scan_devices(self, duration: int = 10) -> list:
        """
        Scan les appareils Bluetooth disponibles
        
        Args:
            duration: Durée du scan en secondes
        
        Returns:
            Liste de {'mac': 'XX:XX:XX:XX:XX:XX', 'name': 'Device Name'}
        """
        if not self.enabled:
            return []
        
        print(f"🔍 Scan Bluetooth ({duration}s)...")
        
        # Démarrer le scan
        self._bluetoothctl("scan on")
        time.sleep(duration)
        self._bluetoothctl("scan off")
        
        # Récupérer la liste des devices
        success, output = self._bluetoothctl("devices")
        
        if not success:
            return []
        
        # Parser: "Device XX:XX:XX:XX:XX:XX Name"
        devices = []
        for line in output.split('\n'):
            match = re.search(r'Device\s+([\w:]+)\s+(.+)', line)
            if match:
                devices.append({
                    'mac': match.group(1),
                    'name': match.group(2).strip()
                })
        
        print(f"   Trouvé {len(devices)} appareil(s)")
        for dev in devices:
            print(f"   - {dev['name']} ({dev['mac']})")
        
        return devices
    
    def auto_discover(self) -> str:
        """
        Auto-découverte d'un appareil audio
        
        Returns:
            MAC de l'appareil trouvé ou None
        """
        devices = self.scan_devices(duration=10)
        
        if not devices:
            print("⚠️  Aucun appareil trouvé")
            return None
        
        # Chercher un appareil avec le nom configuré
        if self.device_name:
            for dev in devices:
                if self.device_name.lower() in dev['name'].lower():
                    print(f"✅ Appareil trouvé: {dev['name']}")
                    return dev['mac']
        
        # Sinon, prendre le premier
        print(f"ℹ️  Utilisation du premier appareil: {devices[0]['name']}")
        return devices[0]['mac']
    
    def pair(self, mac: str) -> bool:
        """Appaire un appareil"""
        if not self.enabled:
            return False
        
        print(f"🔗 Pairing {mac}...")
        success, output = self._bluetoothctl(f"pair {mac}")
        
        if success or "successful" in output.lower() or "already paired" in output.lower():
            print("✅ Pairing réussi")
            return True
        else:
            print("⚠️  Pairing échoué")
            return False
    
    def trust(self, mac: str) -> bool:
        """Marque un appareil comme fiable"""
        if not self.enabled:
            return False
        
        success, output = self._bluetoothctl(f"trust {mac}")
        return success or "successful" in output.lower()
    
    def connect_device(self, mac: str) -> bool:
        """
        Connecte à un appareil Bluetooth
        
        Args:
            mac: Adresse MAC (ex: XX:XX:XX:XX:XX:XX)
        
        Returns:
            True si connecté
        """
        if not self.enabled:
            return False
        
        print(f"📡 Connexion à {mac}...")
        
        # Pairing + Trust + Connect
        self.pair(mac)
        self.trust(mac)
        
        success, output = self._bluetoothctl(f"connect {mac}")
        
        if success or "successful" in output.lower() or "connected" in output.lower():
            print(f"✅ Connecté à {mac}")
            self.connected = True
            self.device_mac = mac
            return True
        else:
            print(f"⚠️  Connexion échouée: {output}")
            return False
    
    def set_default_sink(self) -> bool:
        """
        Route l'audio PulseAudio vers le sink Bluetooth
        
        Returns:
            True si routing réussi
        """
        if not self.enabled or not self.connected:
            return False
        
        print("🔊 Configuration PulseAudio...")
        
        # Lister les sinks disponibles
        success, output = self._run_command(['pactl', 'list', 'short', 'sinks'])
        
        if not success:
            print("⚠️  PulseAudio non disponible")
            return False
        
        # Chercher le sink Bluetooth (bluez_sink...)
        bt_sink = None
        for line in output.split('\n'):
            if 'bluez_sink' in line.lower():
                bt_sink = line.split()[1]  # Nom du sink
                break
        
        if not bt_sink:
            print("⚠️  Sink Bluetooth non trouvé")
            return False
        
        # Définir comme sink par défaut
        success, _ = self._run_command(['pactl', 'set-default-sink', bt_sink])
        
        if success:
            print(f"✅ Audio routé vers {bt_sink}")
            self.sink_name = bt_sink
            return True
        else:
            print("⚠️  Impossible de router l'audio")
            return False
    
    def connect(self, mac: str = None) -> bool:
        """
        Connexion complète: power on + connect + routing
        
        Args:
            mac: Adresse MAC (optionnel, utilise config ou auto-scan)
        
        Returns:
            True si tout est OK
        """
        if not self.enabled:
            return False
        
        # Power ON
        if not self.power_on():
            return False
        
        # Déterminer le MAC
        target_mac = mac or self.device_mac
        
        if target_mac == 'auto':
            print("🔍 Mode auto-découverte...")
            target_mac = self.auto_discover()
            if not target_mac:
                print("⚠️  Impossible de trouver un appareil")
                return False
        
        # Connexion
        if not self.connect_device(target_mac):
            return False
        
        # Attendre que PulseAudio détecte le sink
        time.sleep(3)
        
        # Routing audio
        if not self.set_default_sink():
            print("⚠️  Connexion OK mais routing audio échoué")
            return False
        
        print("✅ Bluetooth audio prêt")
        return True
    
    def disconnect(self):
        """Déconnexion"""
        if not self.enabled or not self.connected:
            return
        
        print("📴 Déconnexion Bluetooth...")
        
        if self.device_mac and self.device_mac != 'auto':
            self._bluetoothctl(f"disconnect {self.device_mac}")
        
        self.connected = False
        self.sink_name = None
        print("✅ Déconnecté")
    
    def is_connected(self) -> bool:
        """Vérifie si connecté"""
        return self.connected


# Test standalone
if __name__ == "__main__":
    import yaml
    
    print("Test Bluetooth Audio...")
    
    # Charger config si disponible
    try:
        with open("../config/config.yaml") as f:
            config = yaml.safe_load(f)
            bt_config = config.get('bluetooth', {})
    except:
        bt_config = {
            'enabled': True,
            'device_mac': 'auto',
            'auto_connect': True
        }
    
    bt = BluetoothAudio(bt_config)
    
    if bt.enabled:
        print("\n=== Test de connexion ===")
        if bt.connect():
            print("✅ Test réussi - Audio Bluetooth opérationnel")
            input("Appuyez sur Entrée pour déconnecter...")
            bt.disconnect()
        else:
            print("⚠️  Test échoué - Vérifiez Bluetooth/PulseAudio")
    else:
        print("ℹ️  Bluetooth désactivé")
    
    print("✅ Test terminé")

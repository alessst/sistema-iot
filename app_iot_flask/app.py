from flask import Flask, render_template, request, jsonify, send_file
import os
import json
import threading
import paho.mqtt.client as mqtt
from datetime import datetime

# Configurações
app = Flask(__name__)
VERSION_FILE = "version.txt"
DEVICE_FILE = "equipamentos.json"
MQTT_BROKER = "broker.hivemq.com"
MQTT_PORT = 1883
MQTT_TOPIC_STATUS = "esp32/+/status"
MQTT_TOPIC_COMMAND = "esp32/{mac}/command"

# Inicialização de arquivos
if not os.path.exists(VERSION_FILE):
    with open(VERSION_FILE, "w") as f:
        f.write("0.0.0")

if not os.path.exists(DEVICE_FILE):
    with open(DEVICE_FILE, "w") as f:
        json.dump({}, f)

# Classe para gerenciar dispositivos
class DeviceManager:
    def __init__(self):
        self.devices = self.load_devices()

    def load_devices(self):
        try:
            with open(DEVICE_FILE, "r") as f:
                return json.load(f)
        except:
            return {}

    def save_devices(self):
        with open(DEVICE_FILE, "w") as f:
            json.dump(self.devices, f, indent=2)

    def update_device(self, mac, data):
        self.devices[mac] = {
            "registrado": self.devices.get(mac, {}).get("registrado", False),
            "detalhes": self.devices.get(mac, {}).get("detalhes", {}),
            "ultima_comunicacao": datetime.now().isoformat(),
            "dados": data
        }
        self.save_devices()

    def register_device(self, mac, details):
        if mac in self.devices:
            self.devices[mac]["registrado"] = True
            self.devices[mac]["detalhes"] = details
            self.save_devices()
            return True
        return False

device_manager = DeviceManager()

# MQTT Configuração
def on_connect(client, userdata, flags, rc):
    client.subscribe(MQTT_TOPIC_STATUS)

def on_message(client, userdata, msg):
    try:
        mac = msg.topic.split('/')[1]
        data = json.loads(msg.payload.decode())
        device_manager.update_device(mac, data)
    except Exception as e:
        print(f"Erro no MQTT: {e}")

mqtt_client = mqtt.Client()
mqtt_client.on_connect = on_connect
mqtt_client.on_message = on_message

def mqtt_thread():
    mqtt_client.connect(MQTT_BROKER, MQTT_PORT, 60)
    mqtt_client.loop_forever()

threading.Thread(target=mqtt_thread, daemon=True).start()

# Rotas Flask
@app.route('/')
def dashboard():
    return render_template("index.html", devices=device_manager.devices)

@app.route('/cadastro', methods=['GET', 'POST'])
def cadastro():
    if request.method == 'POST':
        mac = request.form['mac']
        details = {
            "nome": request.form['nome'],
            "modelo": request.form['modelo'],
            "local": request.form['local']
        }
        if device_manager.register_device(mac, details):
            return jsonify({"success": True})
        return jsonify({"success": False})
    return render_template("cadastro.html", devices=device_manager.devices)

@app.route('/firmware/latest')
def latest_firmware():
    if not os.path.exists("firmware.bin"):
        return "Not Found", 404
    return send_file("firmware.bin", mimetype="application/octet-stream")

@app.route('/version.txt')
def get_version():
    with open(VERSION_FILE, "r") as f:
        return f.read().strip()

if __name__ == '__main__':
    app.run(host="0.0.0.0", port=5001, debug=True)

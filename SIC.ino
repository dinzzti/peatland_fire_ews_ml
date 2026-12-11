#include <WiFi.h>
#include <PubSubClient.h>
#include <math.h>
#include "DHT.h"

#define LED_MERAH  2
#define LED_KUNING 4
#define LED_HIJAU  5

#define DHTPIN  19
#define DHTTYPE DHT11

// === UBAH SESUAI WIFI ANDA ===
const char* WIFI_SSID     = "Pinggirkali";
const char* WIFI_PASSWORD = "abanuba21";
// ==============================

const char* MQTT_BROKER   = "broker.hivemq.com";
const int   MQTT_PORT     = 1883;
const char* MQTT_TOPIC    = "peatguard/kenapanyak/dht11";
const char* DEVICE_ID     = "ESP32_01";

DHT dht(DHTPIN, DHTTYPE);
WiFiClient espClient;
PubSubClient mqtt(espClient);

// Fungsi Decision Tree hasil ekspor dari models/model_dht11_sintetis.pkl
// Output: 0 = Normal, 1 = Waspada, 2 = Siaga
int prediksiKelas(int suhu, int lembap) {
  if (suhu <= 29) {
    if (suhu <= 28) {
      return 0;
    } else {
      if (lembap <= 55) {
        return 1;
      } else {
        if (lembap <= 64) {
          return 0;
        } else {
          return 0;
        }
      }
    }
  } else {
    if (suhu <= 34) {
      if (suhu <= 32) {
        if (suhu <= 30) {
          return 1;
        } else {
          return 1;
        }
      } else {
        if (lembap <= 43) {
          return 2;
        } else {
          return 1;
        }
      }
    } else {
      return 2;
    }
  }
}

// Active low: LOW = menyala, HIGH = mati
void setLED(bool merah, bool kuning, bool hijau) {
  digitalWrite(LED_MERAH, merah ? LOW : HIGH);
  digitalWrite(LED_KUNING, kuning ? LOW : HIGH);
  digitalWrite(LED_HIJAU, hijau ? LOW : HIGH);
}

void hubungkanWiFi() {
  if (WiFi.status() == WL_CONNECTED) return;
  Serial.print("Menghubungkan WiFi");
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println(" terhubung! IP: " + WiFi.localIP().toString());
}

void hubungkanMQTT() {
  while (!mqtt.connected()) {
    String clientId = String(DEVICE_ID) + "-" + String((uint32_t)ESP.getEfuseMac(), HEX);
    Serial.print("Menghubungkan MQTT...");
    if (mqtt.connect(clientId.c_str())) {
      Serial.println(" terhubung!");
    } else {
      Serial.print(" gagal, rc=");
      Serial.print(mqtt.state());
      Serial.println(" coba lagi 2 detik");
      delay(2000);
    }
  }
}

void setup() {
  Serial.begin(115200);
  dht.begin();

  pinMode(LED_MERAH, OUTPUT);
  pinMode(LED_KUNING, OUTPUT);
  pinMode(LED_HIJAU, OUTPUT);
  setLED(false, false, false);

  hubungkanWiFi();
  mqtt.setServer(MQTT_BROKER, MQTT_PORT);
}

void loop() {
  hubungkanWiFi();
  if (!mqtt.connected()) {
    hubungkanMQTT();
  }
  mqtt.loop();

  delay(2000);

  float suhu = dht.readTemperature();
  float lembap = dht.readHumidity();

  if (isnan(suhu) || isnan(lembap)) {
    Serial.println("GAGAL: sensor tidak terbaca");
    setLED(false, false, false);
    return;
  }

  int kelas = prediksiKelas((int)round(suhu), (int)round(lembap));
  const char* label = (kelas == 2) ? "Siaga" : (kelas == 1 ? "Waspada" : "Normal");

  if (kelas == 2) {
    setLED(true, false, false);   // Merah
  } else if (kelas == 1) {
    setLED(false, true, false);   // Kuning
  } else {
    setLED(false, false, true);   // Hijau
  }

  char payload[160];
  snprintf(
    payload,
    sizeof(payload),
    "{\"device_id\":\"%s\",\"temperature\":%.1f,\"humidity\":%.1f,\"prediction\":\"%s\"}",
    DEVICE_ID, suhu, lembap, label
  );

  bool terkirim = mqtt.publish(MQTT_TOPIC, payload);
  Serial.print("Payload: ");
  Serial.print(payload);
  Serial.println(terkirim ? " | MQTT: OK" : " | MQTT: GAGAL");
}
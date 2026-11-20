#include <Arduino.h>
#include <arduinoMmi.h>

// =========================
// Настройки подключения (ESP32 <-> MMI 3G Audio)
// =========================

// UART для связи с MMI-панелью.
// Вариант 1 (часто удобно на ESP32): Serial2 на пользовательских пинах
static constexpr int MMI_RX_PIN = 16; // ESP32 RX  <- TX/данные панели (через согласование уровней!)
static constexpr int MMI_TX_PIN = 17; // ESP32 TX  -> RX панели (через согласование уровней!)

// Вариант 2: использовать стандартные пины Serial2 (зависят от платы/ядра)
// Тогда можно не вызывать повторный begin с пинами ниже.
// static constexpr int MMI_RX_PIN = -1;
// static constexpr int MMI_TX_PIN = -1;

// ВНИМАНИЕ ПО ЭЛЕКТРИКЕ:
// - MMI работает не на 3.3V логике. Нужен корректный уровень/трансивер и, как правило, инверсия сигнала.
// - Прямое подключение к GPIO ESP32 может повредить MCU или панель.
// - Подробности зависят от вашей схемы адаптера (MAX3232/транзисторный инвертор/optocoupler и т.п.).

// Режим UART.
// README библиотеки: "On most MMIs `SERIAL_8N2_RXINV` is used" (актуально для AVR-ядер).
// На ESP32 Arduino core макрос SERIAL_8N2_RXINV обычно отсутствует, поэтому ниже запасные варианты.
static constexpr uint32_t MMI_SERIAL_MODE = SERIAL_8N2;
// static constexpr uint32_t MMI_SERIAL_MODE = SERIAL_8E2;
// static constexpr uint32_t MMI_SERIAL_MODE = SERIAL_8N1;

// Требуется ли программная инверсия RX/TX на ESP32 (зависит от ядра/схемы).
// Если у вас внешний аппаратный инвертор, оставьте false.
static constexpr bool MMI_INVERT_SERIAL = true;

// =========================
// Конфигурация панели
// =========================

// Типичное количество для MMI: 17 кнопок, 2 энкодера (колеса)
static constexpr uint8_t MMI_BUTTON_COUNT = 17;
static constexpr uint8_t MMI_WHEEL_COUNT = 2;
// Если панель другая/часть кнопок не используется, можно уменьшить/увеличить лимиты:
// static constexpr uint8_t MMI_BUTTON_COUNT = 8;
// static constexpr uint8_t MMI_WHEEL_COUNT = 0;

static constexpr uint8_t MMI_BUFFER_SIZE = 16;

// Яркость подсветки/подсветки кнопок (устанавливается после активации панели, событие 0x35)
static constexpr uint8_t MMI_ILLUMINATION = 0xFF;   // 0x00..0xFF
static constexpr uint8_t MMI_HIGHLIGHT_LEVEL = 0x99; // 0x00..0xFF

// Зажигать подсветку соответствующей кнопки на самой MMI-панели при нажатии
static constexpr bool MIRROR_TO_MMI_LIGHTS = true;

// (Опционально) Дублировать на внешние светодиоды ESP32, подключенные "рядом" с кнопками на стенде.
// Раскомментируйте блоки EXTERNAL_LED_* и логику в loop(), если нужно.
// static constexpr bool MIRROR_TO_EXTERNAL_LEDS = false;

// =========================
// Описание кнопок MMI (ID согласно README arduinoMmi)
// =========================
struct ButtonMapEntry {
  uint8_t id;
  const char *name;
};

// Набор кнопок для типичной панели (включая нажатия на энкодеры).
// Для конкретной MMI 3G Audio может отличаться — лишние можно убрать/закомментировать,
// недостающие добавить по известным ID.
static const ButtonMapEntry kButtons[] = {
  {0x01, "BIG_WHEEL_PRESS"},
  {0x02, "MEDIA"},
  {0x03, "NAME"},
  {0x04, "TEL"},
  {0x05, "NAV"},
  {0x06, "INFO"},
  {0x07, "CAR"},
  {0x08, "SETUP"},
  {0x0A, "TOP_LEFT"},
  {0x0B, "BOTTOM_LEFT"},
  {0x0C, "PREV"},
  {0x0D, "TOP_RIGHT"},
  {0x0E, "BOTTOM_RIGHT"},
  {0x0F, "RETURN"},
  {0x10, "NEXT"},
  {0x18, "RADIO"},
  {0x38, "SMALL_WHEEL_PRESS"},
};

static constexpr size_t kButtonEntryCount = sizeof(kButtons) / sizeof(kButtons[0]);

// Пример соответствия внешних GPIO светодиодов (если захотите дублировать на внешние LED).
// Должно совпадать по количеству/порядку с используемыми элементами или маппиться по ID отдельно.
// static const int EXTERNAL_LED_PINS[kButtonEntryCount] = {
//   2, 4, 5, 12, 13, 14, 15, 18, 19, 21, 22, 23, 25, 26, 27, 32, 33
// };

// =========================
// Объекты библиотеки
// =========================

// Используем Serial2 для MMI, Serial (USB) — для отладочного вывода.
Mmi mmi(&Serial2, MMI_SERIAL_MODE, MMI_BUFFER_SIZE, MMI_BUTTON_COUNT, MMI_WHEEL_COUNT);

MmiButton *gButtons[kButtonEntryCount] = {nullptr};
MmiLight  *gLights[kButtonEntryCount]  = {nullptr}; // подсветка кнопок на самой панели (тот же ID)

// Колеса (энкодеры): 0x40 — малое, 0x50 — большое (типично)
MmiWheel *gSmallWheel = nullptr;
MmiWheel *gBigWheel = nullptr;
// Альтернативный вариант, если у панели другие/один энкодер:
// MmiWheel *gWheel0 = mmi.createWheel(0x30);
// MmiWheel *gWheel1 = mmi.createWheel(0x31);

// Трекинг для вывода событий в лог (чтобы печатать press/release один раз)
bool gLastPressed[kButtonEntryCount] = {false};

static const char *mmiEventName(uint8_t code) {
  switch (code) {
    case 0x35: return "ACTIVATED";
    case 0x38: return "POWER/VOLUME_BUTTON";
    case 0xFF: return "POWER_ON_12V";
    default:   return "UNKNOWN";
  }
}

// Колбэк системных событий MMI (вызывается из mmi.update)
void onMmiEvent(uint8_t code) {
  Serial.print("[MMI] event 0x");
  if (code < 0x10) Serial.print('0');
  Serial.print(code, HEX);
  Serial.print(" (");
  Serial.print(mmiEventName(code));
  Serial.println(")");

  // Питание появилось или нажата кнопка питания/громкости — пробуем активировать клавиши.
  // Клавиши можно включить только в коротком окне (~10-20с) после этих событий.
  if (code == 0xFF || code == 0x38) {
    Serial.println("[MMI] enableKeys()");
    mmi.enableKeys();

    // В некоторых случаях полезно продублировать enableKeys чуть позже.
    // (оставлено как вариант для экспериментов)
    // delay(100);
    // mmi.enableKeys();
  }

  // Панель полностью активирована — настраиваем подсветку/подсветку кнопок.
  if (code == 0x35) {
    Serial.println("[MMI] activated: set illumination/highlight");
    mmi.setIllumination(MMI_ILLUMINATION);
    mmi.setHighlightLevel(MMI_HIGHLIGHT_LEVEL);

    // Можно погасить все управляемые подсветки кнопок при старте:
    // for (size_t i = 0; i < kButtonEntryCount; ++i) {
    //   if (gLights[i]) gLights[i]->off();
    // }
  }
}

void setup() {
  Serial.begin(115200);
  // На некоторых платах полезно дождаться Serial:
  // while (!Serial) { delay(10); }
  delay(200);

  Serial.println();
  Serial.println("=== Audi MMI 3G Audio test (ESP32 + arduinoMmi) ===");

  // --- Инициализация UART для MMI ---
  // Конструктор Mmi уже вызвал Serial2.begin(9600, MMI_SERIAL_MODE), но для ESP32
  // часто нужно задать пины и/или инверсию. Поэтому переинициализируем при необходимости.
#if defined(ESP32)
  Serial2.end();
  if (MMI_RX_PIN >= 0 && MMI_TX_PIN >= 0) {
    // Современные ядра ESP32 Arduino поддерживают параметр invert в begin().
    Serial2.begin(9600, MMI_SERIAL_MODE, MMI_RX_PIN, MMI_TX_PIN, MMI_INVERT_SERIAL);
  } else {
    Serial2.begin(9600, MMI_SERIAL_MODE);
    // Альтернатива, если begin(..., invert) недоступен в вашем ядре:
    // Serial2.setRxInvert(MMI_INVERT_SERIAL);
    // Serial2.setTxInvert(MMI_INVERT_SERIAL);
  }
#else
  // Для не-ESP32 платформ (AVR/Teensy и т.п.) можно использовать режим с инверсией из README:
  // Mmi mmi(&Serial1, SERIAL_8N2_RXINV, ...);
  // (на таких платах настройка пинов обычно фиксирована для HardwareSerial)
#endif

  // --- Создание кнопок/подсветок ---
  size_t created = 0;
  for (size_t i = 0; i < kButtonEntryCount && created < MMI_BUTTON_COUNT; ++i) {
    gButtons[i] = mmi.createButton(kButtons[i].id);
    if (!gButtons[i]) {
      Serial.print("[WARN] createButton failed for id 0x");
      Serial.println(kButtons[i].id, HEX);
      continue;
    }

    // MmiLight управляет подсветкой соответствующей кнопки панели (тот же ID).
    gLights[i] = new MmiLight(kButtons[i].id, &mmi);
    ++created;
  }
  Serial.print("[MMI] buttons created: ");
  Serial.println((unsigned)created);

  // --- Энкодеры (колеса) ---
  gSmallWheel = mmi.createWheel(0x40);
  gBigWheel   = mmi.createWheel(0x50);
  // Альтернативы для других панелей/раскладок:
  // gSmallWheel = mmi.createWheel(0x30);
  // gBigWheel   = mmi.createWheel(0x31);

  // --- Внешние светодиоды (опционально) ---
  // for (size_t i = 0; i < kButtonEntryCount; ++i) {
  //   pinMode(EXTERNAL_LED_PINS[i], OUTPUT);
  //   digitalWrite(EXTERNAL_LED_PINS[i], LOW);
  // }

  Serial.println("[MMI] setup done. Ожидание событий питания/активации панели...");
  Serial.println("      Нажимайте кнопки на MMI — события будут в логе, подсветка будет зеркалиться.");
}

void loop() {
  // Обработка протокола MMI и обновление состояний кнопок/колес.
  mmi.update(onMmiEvent);

  // Обработка нажатий кнопок: зажигаем соответствующий светодиод, пока кнопка удерживается.
  for (size_t i = 0; i < kButtonEntryCount; ++i) {
    MmiButton *btn = gButtons[i];
    if (!btn) continue;

    // isPressed() — однократное событие нажатия, isHeld() — удержание.
    // Вместе дают состояние "кнопка физически нажата сейчас" (удобно для тестовой индикации).
    const bool pressedNow = btn->isPressed() || btn->isHeld();

    if (MIRROR_TO_MMI_LIGHTS && gLights[i]) {
      gLights[i]->set(pressedNow);

      // Вариант через явные методы (в исходниках библиотеки: on/off/toggle/set):
      // if (pressedNow) gLights[i]->on(); else gLights[i]->off();
      // (В README встречаются имена setOn/setOff — если в вашей версии API другое, используйте on/off/set.)
    }

    // if (MIRROR_TO_EXTERNAL_LEDS) {
    //   digitalWrite(EXTERNAL_LED_PINS[i], pressedNow ? HIGH : LOW);
    // }

    // Лог переходов (один раз на нажатие/отпускание с точки зрения физического удержания)
    if (pressedNow && !gLastPressed[i]) {
      Serial.print("[BTN] DOWN  id=0x");
      if (kButtons[i].id < 0x10) Serial.print('0');
      Serial.print(kButtons[i].id, HEX);
      Serial.print("  ");
      Serial.println(kButtons[i].name);
    } else if (!pressedNow && gLastPressed[i]) {
      Serial.print("[BTN] UP    id=0x");
      if (kButtons[i].id < 0x10) Serial.print('0');
      Serial.print(kButtons[i].id, HEX);
      Serial.print("  ");
      Serial.println(kButtons[i].name);
    }
    gLastPressed[i] = pressedNow;
  }

  // Обработка энкодеров (колес)
  if (gSmallWheel && gSmallWheel->wasTurned()) {
    Serial.print("[WHEEL] SMALL delta=");
    Serial.println((int)gSmallWheel->getAmount());
  }
  if (gBigWheel && gBigWheel->wasTurned()) {
    Serial.print("[WHEEL] BIG   delta=");
    Serial.println((int)gBigWheel->getAmount());
  }

  // Доп. варианты реакции на кнопки (раскомментируйте при необходимости):
  // - клик:      if (btn->wasPressedTimes(1)) { ... }
  // - двойной:   if (btn->wasPressedTimes(2)) { ... }
  // - удержание: if (btn->wasHeldFor(1000, 250)) { ... }
}
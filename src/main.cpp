#include <Arduino.h>
#include <arduinoMmi.h>

// =========================
// Настройки подключения (Arduino Mega 2560 <-> MMI 3G Audio, UART3)
// =========================

// UART для связи с MMI-панелью: Serial3 (Arduino Mega 2560)
// Аппаратные пины Mega: RX3 = 15, TX3 = 14
//   Панель TX -> (согласование уровней/инверсия при необходимости) -> RX3 (D15)
//   Панель RX <- (согласование уровней/инверсия при необходимости) <- TX3 (D14)

// ВНИМАНИЕ ПО ЭЛЕКТРИКЕ:
// - MMI работает не на 5V TTL-логике Arduino напрямую. Нужен корректный уровень/трансивер
//   и, как правило, инверсия сигнала (зависит от вашей схемы адаптера).
// - Прямое подключение к пинам Mega может повредить MCU или панель.
//
// ВАЖНО ПРО ИНВЕРСИЮ НА MEGA:
// - Режим SERIAL_8N2_RXINV (как в README библиотеки) существует на ESP32/megaavr-ядрах,
//   но в классическом AVR-ядре Mega 2560 его НЕТ (только 8N1/8N2/8E1/8E2).
// - Аппаратный UART ATmega2560 не умеет инвертировать RX. Если панель шлёт инвертированный
//   сигнал, инверсию нужно делать схемой (транзистор/логический элемент) — иначе вместо
//   валидных кадров в сниффере будет мусор.

// Все строки вывода — через F(): они лежат во flash, а не в SRAM (SRAM на Mega всего 8КБ).

// =========================
// Настройки UART (меняются на ходу командами из монитора порта)
// =========================

static uint32_t gBaud = 9600;             // подтверждено capture: биты по 104 мкс
static uint8_t  gMode = SERIAL_8N2;       // ПОДТВЕРЖДЕНО: панель шлёт 8N2 (11-битные кадры).
                                          // В 8E1 многобайтовые сообщения читались с обрывами!
static bool     gSniff = true;            // печать сырых байтов RX/TX в монитор порта (on/off командой sniff)
static bool     gAutoAck = true;          // ACK на сообщения панели (панель отвечает нам 0x7E)
static uint8_t  gAckByte = 0x06;          // байт ACK (0 = не слать ACK вообще — тоже эксперимент!)
static bool     gEchoPing = false;        // эхо-ответ на пинги тем же кадром (эксперимент)
static bool     gEchoAll = false;         // эхо ВСЕХ кадров панели (эксперимент)
static bool     gEcho5E = false;          // эхо пингов с адресом головы 1A->5E (эксперимент)
static bool     gPingJ794 = false;        // немедленный ответ на пинг панели кадром J794 (диалог как в машине)
static bool     gConfirm = true;          // слать ли подтверждение события вообще
static uint8_t  gRespMode = 2;            // 1 = dummy NEXT (mawart), 2 = подсветить нажатую кнопку
                                          // (10 02 FA <unit> 10 03 cs — реакция головы из mawart)
// Keep-alive панели E380 (по данным реверса этой панели): сырой байт 0x30 в RX панели
// каждые 50-500 мс удерживает её от сна. Оригинальный J794 шлёт пакет опроса раз в 10с.
static bool     gPing30 = true;           // keep-alive вкл/выкл
static uint8_t  gKaByte = 0x30;           // байт keep-alive (0x30 на 9600; 0x5A на 19200 — по Нилу)
static uint32_t gKaInterval = 200;        // интервал (200 мс на 9600; 50 мс на 19200 — по Нилу)
static uint32_t gPing30NextMs = 0;

// Keep-alive головы J794 → панель (реверс Neilsproject, Audizine thread 994699):
// голова шлёт этот кадр каждые 10 секунд — он держит панель включённой!
static const uint8_t kJ794KeepAlive[10] = {0x67, 0x3A, 0xFD, 0xFF, 0xFF, 0xFF, 0xFF, 0xDF, 0xF2, 0x53};
static bool gJ794 = true;
static uint32_t gJ794NextMs = 0;

// =========================
// Конфигурация панели
// =========================

static constexpr uint8_t MMI_BUTTON_COUNT = 17;   // типично: 17 кнопок, 2 колеса
static constexpr uint8_t MMI_WHEEL_COUNT = 2;
static constexpr uint8_t MMI_BUFFER_SIZE = 16;

static constexpr uint8_t MMI_ILLUMINATION = 0xFF;     // яркость подсветки (0x00..0xFF)
static constexpr uint8_t MMI_HIGHLIGHT_LEVEL = 0x99;  // яркость кнопок (0x00..0xFF)

static constexpr bool MIRROR_TO_MMI_LIGHTS = true;    // зажигать подсветку кнопки на MMI при нажатии

// =========================
// Описание кнопок MMI (ID согласно README arduinoMmi)
// =========================
struct ButtonMapEntry {
  uint8_t id;
  const char *name;
};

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

// =========================
// Объекты библиотеки
// =========================

Mmi mmi(&Serial3, gMode, MMI_BUFFER_SIZE, MMI_BUTTON_COUNT, MMI_WHEEL_COUNT);

MmiButton *gButtons[kButtonEntryCount] = {nullptr};
MmiLight  *gLights[kButtonEntryCount]  = {nullptr};

MmiWheel *gSmallWheel = nullptr;  // 0x40 — малое колесо
MmiWheel *gBigWheel = nullptr;    // 0x50 — большое колесо

bool gLastPressed[kButtonEntryCount] = {false};

// =========================
// Счётчики трафика (для stat/scan)
// =========================
static uint32_t gRxBytes = 0;       // всего байт, принятых от панели (включая ACK/мусор)
static uint32_t gValidFrames = 0;   // валидных входящих кадров (каждый подтверждается нашим ACK 0x06)
static uint32_t gTxFrames = 0;      // исходящих кадров (команды + ACK)
static uint32_t gEvents = 0;        // системных событий панели (0x35/0x38/0xFF)
static uint32_t gPanelAcks = 0;     // сколько раз панель прислала одиночный 0x06 (ACK наших кадров)

// =========================
// Сниффер: сырые байты в монитор порта
// =========================

static void printHex8(uint8_t b) {
  if (b < 0x10) Serial.print('0');
  Serial.print(b, HEX);
}

static uint8_t sniffBuf[40];
static size_t sniffLen = 0;
static uint32_t sniffFirstMs = 0;
static uint32_t sniffLastMs = 0;
static uint32_t gLastBurstEndMs = 0;   // момент конца предыдущего burst (для детекта пробуждения)
static bool gHandEnabled = true;       // авто-рукопожатие (enableKeys+подсветка при пробуждении)
static bool gHighCmd = false;          // слать ли 64 99 01 (highlight) — НА ЭТУ КОМАНДУ ПАНЕЛЬ
                                       // НЕ ОТВЕЧАЕТ И ВИСНЕТ (найдено по логам)! Дефолт ВЫКЛ.
static bool gSuppressAck = false;      // подавить авто-ACK на один flush (для fast-ACK)
static bool gSaw67 = false;            // видели 0x67 в текущей последовательности (кадр панели?)
static bool gInPing = false;           // последовательность содержит 67 1A (пинг состояния)

// Детектор секундного пинга: повтор того же содержимого с интервалом ~1с печатаем сжато,
// чтобы события кнопок не терялись в потоке пингов.
static bool isValidBtnId(uint8_t id);  // forward declaration (определена ниже)
static int decodeUnitCode(uint8_t c, bool &pressed);  // forward declaration
static void rxTestStart();  // forward declaration (определена ниже)

static uint8_t  prevBurstBuf[40];
static size_t   prevBurstLen = 0;
static uint32_t prevBurstStartMs = 0;
static uint8_t  gLastPingState = 0;   // байт состояния из пинга 67 1A XX ...

// Отложенная последовательность активации (планируется из [HAND], исполняется в loop)
static uint32_t gActNextMs = 0;
static uint8_t  gActStep = 0;
static uint32_t gLastPanelAliveMs = 0;  // последний не-ACK burst от панели (признак жизни)

// Цикл keep-alive: enableKeys -> подсветка -> яркость, каждые ~2.5с, ПОКА панель жива.
// Гипотеза: голова в машине постоянно обновляет статус/подсветку — без этого панель
// решает "мастер умер" и засыпает через ~6с. Свет горит = панель активна.
static void activationTick() {
  if (gActStep == 0 || (int32_t)(millis() - gActNextMs) < 0) return;
  switch (gActStep) {
    case 1:
      mmi.setIllumination(MMI_ILLUMINATION);
      gActStep = 2;
      gActNextMs = millis() + 300;
      break;
    case 2:
      if (gHighCmd) {
        // 64 99 01 — панель НЕ ACK-ает и после неё виснет (см. логи 01:24/02:25/01:55)!
        // По умолчанию ВЫКЛЮЧЕНА; включить: highcmd on (для экспериментов)
        mmi.setHighlightLevel(MMI_HIGHLIGHT_LEVEL);
      }
      gActStep = 3;
      gActNextMs = millis() + 2000;
      break;
    case 3:
      // Цикл продолжается ВСЕГДА: панель принимает команды даже когда молчит,
      // а нажатие кнопки открывает окно ~10-20с, в которое обязан прийти enableKeys
      // (как после включения питания). Постоянный цикл гарантирует попадание в окно.
      mmi.enableKeys();
      gActStep = 1;
      gActNextMs = millis() + 2200;
      break;
  }
}

static void sniffFlush() {
  if (sniffLen == 0) return;
  Serial.print(F("[RX @"));
  Serial.print(sniffFirstMs);
  Serial.print(F("] "));
  bool panelAck = (sniffLen == 1 && sniffBuf[0] == 0x06);
  bool panelAck7E = (sniffLen == 1 && sniffBuf[0] == 0x7E);
  // считаем ВСЕ 7E-байты в буфере (ACK-и могут слепляться по несколько штук)
  for (size_t i = 0; i < sniffLen; ++i) {
    if (sniffBuf[i] == 0x7E) gPanelAcks++;
  }
  bool allZero = true;
  for (size_t i = 0; i < sniffLen; ++i) {
    if (sniffBuf[i]) { allZero = false; break; }
  }
  // пинг состояния: кадр 67 1A XX ... — XX = состояние панели (02 = включение, 06 = клавиши вкл...)
  // (gInPing — устойчивый детект: пара 67 1A могла прийти и в предыдущем фрагменте)
  bool pingMsg = (!panelAck && !panelAck7E && !allZero && sniffLen >= 3 &&
                  (gInPing || (sniffBuf[0] == 0x67 && sniffBuf[1] == 0x1A)));
  // повтор пинга: то же содержимое, интервал ~1с
  bool repeatPing = false;
  if (!panelAck && !panelAck7E && sniffLen > 0 && sniffLen == prevBurstLen &&
      memcmp(sniffBuf, prevBurstBuf, sniffLen) == 0) {
    uint32_t gap = sniffFirstMs - prevBurstStartMs;
    if (gap >= 700 && gap <= 1400) repeatPing = true;
  }

  if (panelAck) {
    Serial.print(F("06 (ACK панели)"));
  } else if (panelAck7E) {
    Serial.print(F("7E (ACK панели)"));
  } else if (pingMsg) {
    // состояние = байт сразу после пары 67 1A (в буфере может быть ведущий 00-wake)
    uint8_t stByte = 0xFF;
    for (size_t i = 0; i + 2 < sniffLen; ++i) {
      if (sniffBuf[i] == 0x67 && sniffBuf[i + 1] == 0x1A) { stByte = sniffBuf[i + 2]; break; }
    }
    Serial.print(F("ping(st="));
    printHex8(stByte);
    Serial.print(F("): "));
    for (size_t i = 0; i < sniffLen; ++i) {
      printHex8(sniffBuf[i]);
      Serial.print(' ');
    }
    // переход состояния — важный момент рукопожатия
    if (gLastPingState != 0xFF && stByte != 0xFF && stByte != gLastPingState) {
      Serial.print(F("  <<< СОСТОЯНИЕ: "));
      printHex8(gLastPingState);
      Serial.print(F(" -> "));
      printHex8(stByte);
      Serial.print(F(" <<<"));
    }
    if (stByte != 0xFF) gLastPingState = stByte;
  } else if (repeatPing) {
    Serial.print(F("ping: "));
    for (size_t i = 0; i < sniffLen; ++i) {
      printHex8(sniffBuf[i]);
      Serial.print(' ');
    }
  } else {
    for (size_t i = 0; i < sniffLen; ++i) {
      printHex8(sniffBuf[i]);
      Serial.print(' ');
    }
  }
  Serial.println();

  // gSaw67 — «липкий»: кадр панели может быть разорван паузами на несколько
  // фрагментов, и терминатор 00 приходит уже в другом фрагменте.
  // gInPing сбрасываем — он только для классификации текущего фрагмента.
  gInPing = false;

  // =========================
  // ДЕКОДЕР КНОПОК: в сообщениях панели закодированы нажатия кнопок:
  //   код = 0xFE - 4*id  (вариант A = отпускание)
  //   код = 0xFF - 2*id  (вариант B = нажатие)
  // Формулы взаимно исключаются по чётности — код декодируется однозначно.
  // Проверено на захватах: FB=MEDIA, DE=SETUP, 9E=RADIO, F3/E6=INFO, FA/FD=BIG_WHEEL...
  // =========================
  if (false && !panelAck && !panelAck7E && !allZero && !repeatPing && !pingMsg) {
    // служебный кадр-ответ на enableKeys (67 2A DF F2 4B 00) не декодируем:
    // его байты DF/F2 дают ложные [BTN-RAW]
    bool sysFrame = (sniffLen >= 2 && sniffBuf[0] == 0x67 && sniffBuf[1] == 0x2A);
    if (!sysFrame) {
    for (size_t i = 0; i < sniffLen; ++i) {
      bool pressed = false;
      uint8_t c = sniffBuf[i];
      int id = decodeUnitCode(c, pressed);
      if (id > 0) {
        // вводим событие в существующие кнопки — основной цикл напечатает [BTN]
        for (size_t k = 0; k < kButtonEntryCount; ++k) {
          if (gButtons[k] && kButtons[k].id == (uint8_t)id) {
            gButtons[k]->updateTrigger((uint8_t)id, pressed);
          }
        }
        Serial.print(F("[BTN-RAW] "));
        Serial.print(pressed ? F("DOWN") : F("UP"));
        Serial.print(F(" id=0x"));
        printHex8((uint8_t)id);
        Serial.print(F(" (byte "));
        printHex8(c);
        Serial.println(F(")"));
      }
    }
    }
  }

  // запоминаем burst для детекта пинга (только содержательные)
  if (!panelAck && !panelAck7E && !allZero) {
    memcpy(prevBurstBuf, sniffBuf, sniffLen);
    prevBurstLen = sniffLen;
    prevBurstStartMs = sniffFirstMs;
  }
  sniffLen = 0;

  if (!panelAck && !panelAck7E && !allZero) {
    gLastPanelAliveMs = millis();  // панель говорит = жива
    // АВТО-РУКОПОЖАТИЕ: burst после >=3с тишины = включение/пробуждение панели.
    if (gHandEnabled && (gLastBurstEndMs == 0 || (sniffFirstMs - gLastBurstEndMs) >= 3000)) {
      Serial.println(F("[HAND] Панель ожила — enableKeys() + keep-alive (свет будет гореть)"));
      Serial.println(F("[HAND] >>> ЖМИ КНОПКИ — панель активна, пока горит подсветка! <<<"));
      mmi.enableKeys();
      gActStep = 1;
      gActNextMs = millis() + 300;
      rxTestStart();  // замер RX сразу в окне ACK (первые ~5с панель отвечает)
    }
  }
  // Обновляем для ЛЮБОГО burst (иначе паузы из одних ACK давали ложные перезапуски [HAND])
  gLastBurstEndMs = millis();

  // Авто-ACK на сообщения панели (байт настраивается командой ackb; 0 = молчание).
  // Наблюдение: без всяких ACK (во время перепрошивки) свет НЕ гас, а с 0x06 — гас!
  if (gAutoAck && gAckByte != 0x00 && !gSuppressAck && !panelAck && !panelAck7E) {
    Serial3.write(gAckByte);
    Serial3.flush();
    gTxFrames++;
    Serial.print(F("[TX] "));
    printHex8(gAckByte);
    Serial.println(F(" (auto-ACK)"));
  }

  // Эхо-эксперимент: отвечаем панели её же кадром (пинг или всё)
  if ((gEchoAll || (gEchoPing && pingMsg)) && !panelAck && !panelAck7E && !allZero && !repeatPing) {
    Serial3.write(sniffBuf, sniffLen);
    Serial3.flush();
    gTxFrames++;
    Serial.println(F("[TX] эхо кадра панели"));
  }

  // Эхо пинга с адресом головы (1A -> 5E): если голова отвечает пингу таким кадром,
  // панель может продолжить диалог (не заснуть) и открыть кнопки
  if (gEcho5E && pingMsg && !repeatPing && sniffLen <= 16) {
    uint8_t out[16];
    size_t n = 0;
    for (size_t i = 0; i < sniffLen; ++i) {
      bool isAddr = (i > 0 && sniffBuf[i] == 0x1A && sniffBuf[i - 1] == 0x67);
      out[n++] = isAddr ? 0x5E : sniffBuf[i];
    }
    Serial3.write(out, n);
    Serial3.flush();
    gTxFrames++;
    Serial.print(F("[TX] эхо с 5E: "));
    for (size_t i = 0; i < n; ++i) { printHex8(out[i]); Serial.print(' '); }
    Serial.println();
  }

  // ДИАЛОГ КАК В МАШИНЕ: немедленный ответ на каждый пинг панели кадром J794
  // (poll-response, перехваченный Neilsproject в реальной машине)
  if (gPingJ794 && pingMsg && !repeatPing) {
    Serial3.write(kJ794KeepAlive, sizeof(kJ794KeepAlive));
    Serial3.flush();
    gTxFrames++;
    Serial.println(F("[TX] 67 3A FD FF FF FF FF DF F2 53 (ответ на пинг)"));
  }
}

// tx: отправка произвольных СЫРЫХ байтов панели (без обрамления)
static void cmdTxRaw(char *args) {
  uint8_t buf[16];
  uint8_t n = 0;
  char *arg;
  while ((arg = strtok(args, " ")) != nullptr && n < 16) {
    args = nullptr;
    buf[n++] = (uint8_t)strtoul(arg, nullptr, 16);
  }
  if (n == 0) {
    Serial.println(F("[TX] usage: tx 67 5E 00   (сырые байты в панель)"));
    return;
  }
  Serial.print(F("[TX] raw: "));
  for (uint8_t i = 0; i < n; ++i) { printHex8(buf[i]); Serial.print(' '); }
  Serial.println();
  Serial3.write(buf, n);
  Serial3.flush();
  gTxFrames++;
}

// Колбэк из mmi.update(): на каждый входящий байт.
// Байты копим в строку и печатаем при паузе > 120 мс (панель шлёт байты с паузами
// внутри сообщения — при 30 мс сообщения дробились).
static void sniffRxByte(uint8_t b) {
  uint32_t now = millis();
  if (sniffLen > 0 && (now - sniffLastMs) > 120) sniffFlush();
  if (sniffLen == 0) sniffFirstMs = now;
  if (sniffLen >= sizeof(sniffBuf)) sniffFlush();
  sniffBuf[sniffLen++] = b;
  sniffLastMs = now;
  gRxBytes++;

  // трекеры кадра: пара 67 1A = пинг состояния; 0x67 = начинается кадр панели
  if (sniffLen >= 2 && b == 0x1A && sniffBuf[sniffLen - 2] == 0x67) gInPing = true;
  if (b == 0x67) gSaw67 = true;

  // БЫСТРЫЙ ACK + ПОДТВЕРЖДЕНИЕ СОБЫТИЯ: терминатор 00 после 0x67 — триггер
  // устойчив к разрывам сообщений на паузах (раньше буфер начинался не с 67
  // и подтверждение не отправлялось вовсе). Панель шлёт событие кнопки/колеса
  // и ждёт от мастера кадр-подтверждение (10 02 30 10 10 10 03 75, приём из
  // mawart/audi-mmi); без него панель через несколько секунд гасит подсветку.
  if (gSaw67 && b == 0x00 && sniffLen >= 3) {
    bool isPingMsg = gInPing;
    gSuppressAck = true;
    sniffFlush();
    gSuppressAck = false;
    if (gAutoAck && gAckByte != 0x00) {
      Serial3.write(gAckByte);
      gTxFrames++;
      Serial.print(F("[TX] "));
      printHex8(gAckByte);
      Serial.println(F(" (fast-ACK)"));
    }
    if (gConfirm && !isPingMsg && gRespMode > 0) {
      if (gRespMode == 1) {
        uint8_t dummy[8] = {0x10, 0x02, 0x30, 0x10, 0x10, 0x10, 0x03, 0x75};
        Serial3.write(dummy, sizeof(dummy));
        gTxFrames++;
        Serial.println(F("[TX] 10 02 30 10 10 10 03 75 (подтверждение события)"));
      } else if (gRespMode == 2) {
        // реакция головы (как в mawart): 10 02 FA <unit> 10 03 cs —
        // «подсветить кнопку, чей unit-код пришёл в событии»
        for (size_t i = 0; i < sniffLen; ++i) {
          bool pr = false;
          if (decodeUnitCode(sniffBuf[i], pr) > 0) {
            uint8_t unit = sniffBuf[i];
            uint8_t cs = (uint8_t)(0x25u + 0xFAu + unit);
            uint8_t frame[7] = {0x10, 0x02, 0xFA, unit, 0x10, 0x03, cs};
            Serial3.write(frame, sizeof(frame));
            gTxFrames++;
            Serial.print(F("[TX] 10 02 FA "));
            printHex8(unit);
            Serial.println(F(" 10 03 .. (подсветка нажатой кнопки)"));
            break;
          }
        }
      }
      Serial3.flush();
    }
  }
}

// Колбэк из mmi.write()/mmi.ack(): исходящие кадры.
static uint32_t gLastTxMs = 0;    // момент последней нашей передачи (для детекта реакции панели)

static void sniffTxFrame(const uint8_t *data, uint8_t len) {
  gTxFrames++;
  gLastTxMs = millis();
  if (len == 1 && data[0] == 0x06) {
    gValidFrames++;  // ACK отправляется только на валидный кадр от панели
  }
  if (!gSniff) return;
  Serial.print(F("[TX @"));
  Serial.print(millis());
  Serial.print(F("] "));
  if (len == 1 && data[0] == 0x06) {
    Serial.print(F("06 (наш ACK)"));
  } else {
    for (uint8_t i = 0; i < len; ++i) {
      printHex8(data[i]);
      Serial.print(' ');
    }
  }
  Serial.println();
}

static void sniffFlushIfIdle() {
  if (sniffLen > 0 && (millis() - sniffLastMs) > 120) sniffFlush();
}

// =========================
// Управление UART3 на ходу
// =========================

static const char *modeName(uint8_t mode) {
  switch (mode) {
    case SERIAL_8N1: return "8N1";
    case SERIAL_8N2: return "8N2";
    case SERIAL_8E1: return "8E1";
    case SERIAL_8E2: return "8E2";
    default: return "?";
  }
}

static bool parseModeName(const char *s, uint8_t &out) {
  if      (strcmp(s, "8N1") == 0) out = SERIAL_8N1;
  else if (strcmp(s, "8N2") == 0) out = SERIAL_8N2;
  else if (strcmp(s, "8E1") == 0) out = SERIAL_8E1;
  else if (strcmp(s, "8E2") == 0) out = SERIAL_8E2;
  else return false;
  return true;
}

static void printUartSettings() {
  Serial.print(F("baud="));
  Serial.print(gBaud);
  Serial.print(F(" mode="));
  Serial.println(modeName(gMode));
}

static void applyUartSettings() {
  sniffFlush();
  mmi.reconfigure(gBaud, gMode);
  Serial.print(F("[UART] применено: "));
  printUartSettings();
}

static void printStat() {
  Serial.print(F("[STAT] "));
  printUartSettings();
  Serial.print(F("[STAT] RX байт="));
  Serial.print(gRxBytes);
  Serial.print(F(" валидных кадров="));
  Serial.print(gValidFrames);
  Serial.print(F(" TX кадров="));
  Serial.print(gTxFrames);
  Serial.print(F(" событий="));
  Serial.println(gEvents);
}

// =========================
// scan: автоперебор настроек UART, пока не придёт валидный кадр
// =========================

struct ScanCombo {
  uint32_t baud;
  uint8_t mode;
};

static const ScanCombo kScanList[] = {
  {9600,   SERIAL_8N2},
  {9600,   SERIAL_8N1},
  {9600,   SERIAL_8E2},
  {9600,   SERIAL_8E1},
  {19200,  SERIAL_8N2},
  {19200,  SERIAL_8N1},
  {38400,  SERIAL_8N2},
  {38400,  SERIAL_8N1},
  {57600,  SERIAL_8N2},
  {115200, SERIAL_8N2},
};
static constexpr size_t kScanCount = sizeof(kScanList) / sizeof(kScanList[0]);
static constexpr uint32_t kScanStepMs = 4000;

static bool gScanning = false;
static size_t gScanIdx = 0;
static uint32_t gScanStepStart = 0;
static uint32_t gScanRx0 = 0;
static uint32_t gScanFrames0 = 0;
static uint32_t gScanSavedBaud = 9600;
static uint8_t  gScanSavedMode = SERIAL_8E1;

// Возврат настроек UART, которые были до scan (scan оставлял последний вариант — баг)
static void scanRestore() {
  gBaud = gScanSavedBaud;
  gMode = gScanSavedMode;
  applyUartSettings();
}

static void scanApplyStep(size_t idx) {
  gScanIdx = idx;
  gBaud = kScanList[idx].baud;
  gMode = kScanList[idx].mode;
  applyUartSettings();
  gScanRx0 = gRxBytes;
  gScanFrames0 = gValidFrames;
  gScanStepStart = millis();
  Serial.print(F("[SCAN] шаг "));
  Serial.print(idx + 1);
  Serial.print('/');
  Serial.print(kScanCount);
  Serial.println(F(" — жду трафик 4с (любая команда остановит перебор)"));
}

static void scanStart() {
  Serial.println(F("[SCAN] автоперебор baud/mode; стоп при первом валидном кадре"));
  gScanSavedBaud = gBaud;
  gScanSavedMode = gMode;
  gScanning = true;
  scanApplyStep(0);
}

static void scanTick() {
  if (!gScanning) return;

  if (millis() - gScanStepStart < kScanStepMs) return;

  uint32_t dRx = gRxBytes - gScanRx0;
  uint32_t dFrames = gValidFrames - gScanFrames0;

  Serial.print(F("[SCAN] итог шага: RX байт="));
  Serial.print(dRx);
  Serial.print(F(" валидных кадров="));
  Serial.println(dFrames);

  if (dFrames > 0) {
    gScanning = false;
    Serial.print(F("[SCAN] >>> НАЙДЕНО: "));
    printUartSettings();
    return;
  }

  size_t next = gScanIdx + 1;
  if (next >= kScanCount) {
    gScanning = false;
    Serial.println(F("[SCAN] перебор закончен — валидных кадров нет."));
    Serial.println(F("[SCAN] Сырые байты были => неверный формат (проверь инверсию/уровни)."));
    Serial.println(F("[SCAN] Байтов не было => питание панели, провод RX3 (D15) или общий GND."));
    scanRestore();
    Serial.print(F("[SCAN] настройки UART возвращены: "));
    printUartSettings();
  } else {
    scanApplyStep(next);
  }
}

// =========================
// Системные события MMI
// =========================

static const char *mmiEventName(uint8_t code) {
  switch (code) {
    case 0x35: return "ACTIVATED";
    case 0x38: return "POWER/VOLUME_BUTTON";
    case 0xFF: return "POWER_ON_12V";
    default:   return "UNKNOWN";
  }
}

void onMmiEvent(uint8_t code) {
  gEvents++;
  Serial.print(F("[MMI] event 0x"));
  if (code < 0x10) Serial.print('0');
  Serial.print(code, HEX);
  Serial.print(F(" ("));
  Serial.print(mmiEventName(code));
  Serial.println(')');

  // Клавиши можно включить только в коротком окне (~10-20с) после этих событий.
  if (code == 0xFF || code == 0x38) {
    Serial.println(F("[MMI] enableKeys()"));
    mmi.enableKeys();
  }

  // Панель полностью активирована — настраиваем подсветку.
  if (code == 0x35) {
    Serial.println(F("[MMI] activated: set illumination/highlight"));
    mmi.setIllumination(MMI_ILLUMINATION);
    mmi.setHighlightLevel(MMI_HIGHLIGHT_LEVEL);
  }
}

// =========================
// line: проба пинов RX3/TX3 как цифровых входов — локализует обрыв/инверсию
// =========================

void onMmiEvent(uint8_t code);  // forward declaration (определена выше)

static uint32_t samplePinTransitions(uint8_t pin, uint32_t ms, uint8_t mode, uint8_t &idleLevel) {
  pinMode(pin, mode);
  delay(3);
  idleLevel = digitalRead(pin);
  uint32_t transitions = 0;
  uint8_t last = idleLevel;
  uint32_t start = millis();
  while (millis() - start < ms) {
    uint8_t v = digitalRead(pin);
    if (v != last) {
      transitions++;
      last = v;
    }
  }
  return transitions;
}

static void cmdLine() {
  Serial.println(F("[LINE] Проба пинов как цифровых входов. Останавливаю UART3..."));
  Serial3.end();

  // --- RX3 (D15): сюда должен приходить TX панели ---
  uint8_t idle, idlePull;
  uint32_t t15 = samplePinTransitions(15, 1200, INPUT, idle);
  uint32_t t15p = samplePinTransitions(15, 600, INPUT_PULLUP, idlePull);

  Serial.print(F("[LINE] RX3 D15: INPUT idle="));
  Serial.print(idle ? F("HIGH") : F("LOW"));
  Serial.print(F(", переходов="));
  Serial.print(t15);
  Serial.print(F(" | с подтяжкой: переходов="));
  Serial.print(t15p);
  Serial.print(F(", idle="));
  Serial.println(idlePull ? F("HIGH") : F("LOW"));

  if (t15 > 0 && t15p > 0) {
    Serial.println(F("[LINE] >>> На D15 есть реальная активность! Если сниффер ловит мусор —"));
    Serial.println(F("[LINE]     не та скорость/режим или биты инвертированы (нужен аппаратный инвертор)."));
  } else if (t15 > 0 && t15p == 0) {
    Serial.println(F("[LINE] >>> Активность только без подтяжки — похоже, линия висит в воздухе (наводки)."));
    Serial.println(F("[LINE]     Проверь контакт: панель-TX -> D15 и общий GND."));
  } else if (idle == LOW || idlePull == LOW) {
    Serial.println(F("[LINE] >>> D15 постоянно в LOW. Так выглядит инвертированный UART в покое —"));
    Serial.println(F("[LINE]     нужен аппаратный инвертор. Либо линия придавлена в LOW."));
  } else {
    Serial.println(F("[LINE] >>> D15 молчит в HIGH и её никто не тянет: данных нет вообще."));
    Serial.println(F("[LINE]     Проверь: питание панели (12V), провод панели-TX -> D15, общий GND."));
  }

  // --- TX3 (D14): если провода перепутаны, панель говорит именно сюда ---
  uint8_t idle14;
  uint32_t t14 = samplePinTransitions(14, 600, INPUT, idle14);
  Serial.print(F("[LINE] TX3 D14: idle="));
  Serial.print(idle14 ? F("HIGH") : F("LOW"));
  Serial.print(F(", переходов="));
  Serial.println(t14);
  if (t14 > 0) {
    Serial.println(F("[LINE] >>> Активность на D14! Похоже, TX панели подключен к TX3 — поменяй провода местами."));
  }

  Serial.println(F("[LINE] Возвращаю UART3..."));
  applyUartSettings();
}

// =========================
// capture / btncap: побитовая запись всплесков на RX3 + авто-декодирование UART
// =========================

static uint16_t capDeltas[160];   // длительности сегментов в мкс
static uint8_t capLevels[160];    // РЕАЛЬНЫЙ уровень каждого сегмента (LOW/HIGH)
static uint8_t capBits[160];      // битовая последовательность (1280 бит, packed)

static inline void capSetBit(uint16_t idx, uint8_t v) {
  if (v) capBits[idx >> 3] |= (uint8_t)(1u << (idx & 7));
  else   capBits[idx >> 3] &= (uint8_t)~(1u << (idx & 7));
}
static inline uint8_t capGetBit(uint16_t idx) {
  return (uint8_t)((capBits[idx >> 3] >> (idx & 7)) & 1u);
}

// Захват одного всплеска: ждём HIGH (до 2с, панель спит в LOW), затем LOW (до 5с),
// пишем дельты до 40 мс тишины. Возвращает число переходов (0 = тишина/постоянный LOW).
static uint8_t captureBurstDeltas() {
  uint32_t t0 = millis();
  while (digitalRead(15) == LOW) {
    if (millis() - t0 > 2000) return 0;
  }
  t0 = millis();
  while (digitalRead(15) == HIGH) {
    if (millis() - t0 > 5000) return 0;
  }
  uint8_t n = 0;
  uint32_t lastUs = micros();
  uint32_t lastChange = millis();
  // ВАЖНО: старт может случиться в СЕРЕДИНЕ сегмента (панель шлёт байты с паузами),
  // поэтому уровни сегментов записываем РЕАЛЬНЫЕ, а не чередованием.
  uint8_t last = digitalRead(15);
  while (n < 160 && millis() - lastChange < 120) {
    uint8_t v = digitalRead(15);
    if (v != last) {
      uint32_t now = micros();
      uint32_t d = now - lastUs;
      lastUs = now;
      capDeltas[n] = (d > 60000) ? 60000 : (uint16_t)d;
      capLevels[n] = last;  // уровень сегмента, чью длительность измерили
      last = v;
      n++;
      lastChange = millis();
    }
  }
  return n;
}

// Декодирование захваченного всплеска: байты (capDecoded) + печать.
static uint8_t capDecoded[16];
static uint8_t capDecodedLen = 0;
static uint16_t capDecodedCs = 0;   // скролл-хэш байтов (для детекта пингов)

// Медиана однобитовых дельт (>=8 мкс и <= мин*1.5) — устойчивее минимума
static uint16_t captureBitUs(uint8_t n) {
  uint16_t minDelta = 0;
  for (uint8_t i = 0; i < n; i++) {
    if (capDeltas[i] >= 8 && (minDelta == 0 || capDeltas[i] < minDelta)) minDelta = capDeltas[i];
  }
  if (minDelta == 0) return 0;
  uint16_t oneBit[32];
  uint8_t oneBitN = 0;
  for (uint8_t i = 0; i < n && oneBitN < 32; i++) {
    if (capDeltas[i] >= 8 && capDeltas[i] <= minDelta + minDelta / 2) oneBit[oneBitN++] = capDeltas[i];
  }
  if (oneBitN == 0) return 0;
  for (uint8_t i = 1; i < oneBitN; i++) {
    uint16_t v = oneBit[i];
    int8_t j = i - 1;
    while (j >= 0 && oneBit[j] > v) { oneBit[j + 1] = oneBit[j]; j--; }
    oneBit[j + 1] = v;
  }
  return oneBit[oneBitN / 2];
}

// Дельты -> биты -> UART-кадры (старт LOW, 8 бит LSB, стоп HIGH).
// Уровни берём РЕАЛЬНЫЕ из capLevels — раньше чередование уровней давало
// инверсию всего потока, если захват начинался не с края сообщения.
static void decodeBurstBytes(uint8_t n, uint16_t bitUs) {
  capDecodedLen = 0;
  capDecodedCs = 0xFFFF;
  uint16_t bitCount = 0;
  bool over = false;
  for (uint8_t i = 0; i < n && !over; i++) {
    uint8_t level = capLevels[i] ? 1 : 0;
    uint16_t cnt = (uint16_t)(((uint32_t)capDeltas[i] + bitUs / 2) / bitUs);
    if (cnt == 0) cnt = 1;
    for (uint16_t k = 0; k < cnt; k++) {
      if (bitCount >= 1280) { over = true; break; }
      capSetBit(bitCount++, level);
    }
  }
  uint16_t pos = 0;
  while (pos < bitCount && capDecodedLen < 16) {
    while (pos < bitCount && capGetBit(pos)) pos++;
    if ((uint16_t)(pos + 10) > bitCount) break;
    uint8_t val = 0;
    for (uint8_t b = 0; b < 8; b++) {
      // UART: бит данных «1» = линия HIGH. (раньше здесь стояло !capGetBit —
      // декодер инвертировал весь поток, и кнопочные кадры выглядели мусором!)
      if (capGetBit((uint16_t)(pos + 1 + b))) val |= (uint8_t)(1u << b);
    }
    capDecoded[capDecodedLen++] = val;
    capDecodedCs = (uint16_t)(capDecodedCs * 3 + val);
    pos = (uint16_t)(pos + 10);
  }
}

static void printBurstDecode(uint8_t n) {
  Serial.print(F("[CAP] переходов: "));
  Serial.println(n);
  if (n == 0) return;
  uint16_t bitUs = captureBitUs(n);
  if (bitUs == 0) {
    Serial.println(F("[CAP] Вменяемой ширины бита не нашёл. Дельты:"));
    for (uint8_t i = 0; i < n; i++) { Serial.print(capDeltas[i]); Serial.print(' '); }
    Serial.println();
    return;
  }
  Serial.print(F("[CAP] ширина бита ~"));
  Serial.print(bitUs);
  Serial.print(F(" мкс => скорость ~"));
  Serial.println(1000000UL / bitUs);
  if (capDeltas[0] >= 5000) {
    Serial.println(F("[CAP] Первый LOW длинный (>5мс) — wake-пауза перед кадром."));
  }
  decodeBurstBytes(n, bitUs);
  Serial.print(F("[CAP] байты: "));
  for (uint8_t i = 0; i < capDecodedLen; ++i) {
    printHex8(capDecoded[i]);
    Serial.print(' ');
  }
  Serial.println();
  Serial.print(F("[CAP] дельты мкс: "));
  for (uint8_t i = 0; i < n; i++) { Serial.print(capDeltas[i]); Serial.print(' '); }
  Serial.println();
}

static void cmdCapture() {
  Serial.println(F("[CAP] Жду всплеск на D15 (до ~20с): держи подсветку/нажимай кнопку..."));
  Serial3.end();
  pinMode(15, INPUT);
  uint32_t start = millis();
  uint8_t n = 0;
  while (millis() - start < 20000) {
    n = captureBurstDeltas();
    if (n > 0) break;
  }
  if (n == 0) {
    Serial.println(F("[CAP] Активности не было. Перезапусти питание панели и повтори."));
    applyUartSettings();
    return;
  }
  printBurstDecode(n);
  applyUartSettings();
}

// btncap: ловит до 6 СОБЫТИЙ (секундные пинги пропускаются автоматически!)
static void cmdBtnCap() {
  Serial.println(F("[BTNCAP] Жми кнопки ПО ОДНОЙ (NAV, MEDIA, SETUP, RETURN, колёса...)."));
  Serial.println(F("[BTNCAP] Секундные пинги пропускаю сам. Ловлю до 6 событий за 60с."));
  Serial.println(F("[BTNCAP] Запомни порядок нажатий!"));
  Serial3.end();
  pinMode(15, INPUT);
  uint32_t start = millis();
  uint8_t idx = 0;
  uint16_t prevCs = 0xFFFF;
  uint32_t prevCsMs = 0;
  while (idx < 6 && millis() - start < 60000) {
    uint8_t n = captureBurstDeltas();
    uint32_t nowMs = millis();
    if (n == 0) continue;
    uint16_t bitUs = captureBitUs(n);
    if (bitUs == 0) continue;
    decodeBurstBytes(n, bitUs);
    // пинг = тот же хэш, что у предыдущего всплеска, и интервал ~1с
    bool isPing = (capDecodedCs == prevCs && prevCsMs != 0 &&
                   nowMs - prevCsMs >= 700 && nowMs - prevCsMs <= 1500);
    prevCs = capDecodedCs;
    prevCsMs = nowMs;
    if (isPing) {
      Serial.println(F("[BTNCAP] (секундный пинг — пропущен)"));
      continue;
    }
    idx++;
    Serial.print(F("[BTNCAP] ======== событие #"));
    Serial.print(idx);
    Serial.println(F(" ========"));
    printBurstDecode(n);
  }
  Serial.print(F("[BTNCAP] захвачено событий: "));
  Serial.println(idx);
  Serial.println(F("[BTNCAP] Пришли вывод + список кнопок в порядке нажатия."));
  applyUartSettings();
}

// =========================
// timing: профилировщик импульсов на RX3 — оценивает реальную скорость панели
// =========================

static void cmdTiming() {
  Serial.println(F("[TIME] Меряю ширину импульсов на D15 (RX3) 2 секунды..."));
  Serial3.end();
  pinMode(15, INPUT);

  uint32_t minLow = 0xFFFFFFFF, minHigh = 0xFFFFFFFF;
  uint32_t maxLow = 0, maxHigh = 0;
  uint8_t last = digitalRead(15);
  uint32_t lastChange = micros();
  uint32_t start = millis();
  uint32_t changes = 0;
  while (millis() - start < 2000) {
    uint8_t v = digitalRead(15);
    if (v != last) {
      uint32_t now = micros();
      uint32_t w = now - lastChange;
      lastChange = now;
      changes++;
      if (last == LOW) {
        if (w < minLow) minLow = w;
        if (w > maxLow) maxLow = w;
      } else {
        if (w < minHigh) minHigh = w;
        if (w > maxHigh) maxHigh = w;
      }
      last = v;
    }
  }

  Serial.print(F("[TIME] переходов="));
  Serial.println(changes);
  Serial.print(F("[TIME] LOW  импульс: min="));
  Serial.print(minLow == 0xFFFFFFFF ? 0 : minLow);
  Serial.print(F(" мкс, max="));
  Serial.println(maxLow);
  Serial.print(F("[TIME] HIGH импульс: min="));
  Serial.print(minHigh == 0xFFFFFFFF ? 0 : minHigh);
  Serial.print(F(" мкс, max="));
  Serial.println(maxHigh);

  uint32_t minPulse = (minLow < minHigh) ? minLow : minHigh;
  if (minPulse == 0xFFFFFFFF) {
    Serial.println(F("[TIME] Линия молчала — данных нет."));
  } else {
    uint32_t estBaud = 1000000UL / minPulse;
    Serial.print(F("[TIME] Самый короткий импульс "));
    Serial.print(minPulse);
    Serial.print(F(" мкс ≈ 1 бит => скорость ~"));
    Serial.println(estBaud);
    Serial.println(F("[TIME] Эталоны (мкс/бит): 4800=208  9600=104  19200=52  38400=26  57600=17  115200=9"));
    Serial.print(F("[TIME] Попробуй: baud "));
    Serial.println(estBaud);
  }
  Serial.println(F("[TIME] Возвращаю UART3..."));
  applyUartSettings();
}

// =========================
// probe: авто-эксперимент активации панели
// Перебирает режимы чётности (8E2/8E1/8N2), после первого burst шлёт enableKeys(),
// ACK-ает каждый burst. Успех = ACK панели или валидные кадры.
// =========================

static bool gProbing = false;
static void pollUsbCommands();  // forward declaration (определена ниже)

static void cmdProbe() {
  // 8E2 вычеркнут: 12-битный приём давал мусор на живой панели => кадры 11-битные (8E1 или 8N2).
  // 8E1 — первый кандидат (анализ чётности в capture), но в прошлый раз панель спала в этом окне.
  const uint8_t modes[2] = {SERIAL_8E1, SERIAL_8N2};
  const char *names[2] = {"8E1", "8N2"};

  Serial.println(F("[PROBE] СБРОСЬ ПИТАНИЕ ПАНЕЛИ и сразу запускай probe! Перебираю 8E1 -> 8N2."));
  Serial.println(F("[PROBE] После первого burst шлю enableKeys (повтор каждые 3с), ACK на каждый burst."));
  Serial.println(F("[PROBE] Меченые строки 'РЕАКЦИЯ' = панель ответила вскоре после нашего кадра."));
  Serial.println(F("[PROBE] Любая команда из монитора = стоп."));
  Serial.println();

  gProbing = true;
  for (uint8_t mi = 0; mi < 2 && gProbing; mi++) {
    gMode = modes[mi];
    applyUartSettings();
    gAutoAck = true;

    uint32_t frames0 = gValidFrames;
    uint32_t acks0 = gPanelAcks;
    uint32_t rxSeen = gRxBytes;
    uint32_t keysCount = 0;
    uint32_t keysLastMs = 0;
    uint32_t start = millis();

    while (gProbing && millis() - start < 25000) {
      pollUsbCommands();            // перехват команд (остановка)
      if (!gProbing) break;
      mmi.update(onMmiEvent);       // парсер + сниффер
      sniffFlushIfIdle();

      bool newRx = (gRxBytes > rxSeen);
      if (newRx) {
        rxSeen = gRxBytes;
        // реакция панели: burst вскоре после нашей передачи
        if (gLastTxMs != 0) {
          uint32_t dt = millis() - gLastTxMs;
          if (dt <= 400) {
            Serial.print(F("[PROBE] >>> РЕАКЦИЯ ПАНЕЛИ на наш кадр (+"));
            Serial.print(dt);
            Serial.println(F(" мс)!"));
          }
        }
      }

      // enableKeys: первый раз при первом burst, затем повтор каждые 3с (до 4 раз)
      if (newRx && keysCount == 0) {
        Serial.println(F("[PROBE] шлю enableKeys() (70 12)..."));
        mmi.enableKeys();
        keysCount = 1;
        keysLastMs = millis();
      } else if (keysCount > 0 && keysCount < 4 && (millis() - keysLastMs > 3000)) {
        Serial.println(F("[PROBE] повторяю enableKeys()"));
        mmi.enableKeys();
        keysCount++;
        keysLastMs = millis();
      }

      if (gPanelAcks > acks0) {
        Serial.println(F("[PROBE] >>> ПАНЕЛЬ ПРИСЛАЛА ACK 0x06 — она принимает наши кадры!"));
        acks0 = gPanelAcks;
      }
      if (gValidFrames > frames0) {
        gProbing = false;
        Serial.print(F("[PROBE] >>> УСПЕХ: пошли валидные кадры в режиме "));
        Serial.println(names[mi]);
        Serial.println(F("[PROBE] Нажимай кнопки на панели — должны появиться [BTN]."));
        return;
      }
    }

    sniffFlush();
    Serial.print(F("[PROBE] режим "));
    Serial.print(names[mi]);
    Serial.print(F(": принято байт="));
    Serial.print(gRxBytes);
    Serial.println(F(", реакций нет. Пробую следующий..."));
  }

  gProbing = false;
  gAutoAck = false;
  Serial.println(F("[PROBE] Готово. СЕЙЧАС ЖЕ: capture — и жми кнопки/крути колёса на панели!"));
  Serial.println(F("[PROBE] Кадры нажатий — ключ к протоколу. Пришли вывод целиком."));
}

// =========================
// loopback: тест самого UART3 перемычкой D14<->D15
// =========================

static void cmdLoopback() {
  Serial.println(F("[LOOP] Тест UART3: поставь перемычку D14 (TX3) <-> D15 (RX3), шлю 8 байт..."));
  uint32_t rx0 = gRxBytes;
  const uint8_t test[] = {0x55, 0xAA, 0x10, 0x02, 0xDE, 0xAD, 0x10, 0x03};
  Serial3.write(test, sizeof(test));
  Serial3.flush();

  uint32_t start = millis();
  while (millis() - start < 400) {
    mmi.update(onMmiEvent);
  }
  uint32_t got = gRxBytes - rx0;
  mmi.resetParser();

  Serial.print(F("[LOOP] Получено байт: "));
  Serial.println(got);
  if (got >= 8) {
    Serial.println(F("[LOOP] >>> UART3 и сниффер исправны. Проблема ВНЕ Arduino: питание панели, провода,"));
    Serial.println(F("[LOOP]     общий GND или инверсия сигнала. Смотри команду line."));
  } else {
    Serial.println(F("[LOOP] >>> Эхо не вернулось: перемычки нет/не тот пин или неисправен UART3."));
  }
}

// =========================
// Отправка произвольного payload-кадра (10 02 payload 10 03 cs) — для экспериментов
// =========================

static void sendStxFrame(const uint8_t *payload, uint8_t len) {
  if (len == 0 || len > 8) return;
  uint8_t frame[13];
  frame[0] = 0x10;
  frame[1] = 0x02;
  uint8_t cs = 0x25;
  for (uint8_t i = 0; i < len; ++i) {
    frame[2 + i] = payload[i];
    cs += payload[i];
  }
  frame[2 + len] = 0x10;
  frame[3 + len] = 0x03;
  frame[4 + len] = cs;

  Serial.print(F("[TX @"));
  Serial.print(millis());
  Serial.print(F("] 10 02 "));
  for (uint8_t i = 0; i < len; ++i) { printHex8(payload[i]); Serial.print(' '); }
  Serial.print(F("10 03 "));
  printHex8(cs);
  Serial.println();

  Serial3.write(frame, len + 5);
  Serial3.flush();
  gTxFrames++;
  gLastTxMs = millis();
}

// Перебор вероятных команд панели (shutdown — последним, чтобы не усыпить панель посреди теста).
// Смотри на панель: подсветка, поведение, новые сообщения.
struct SweepEntry { uint8_t len; uint8_t b[3]; };
static const SweepEntry kSweep[] = {
  {2, {0x70, 0x12, 0x00}},   // enableKeys (базовая — ACK приходит)
  {2, {0x70, 0x13, 0x00}},
  {2, {0x70, 0x14, 0x00}},
  {2, {0x70, 0x10, 0x00}},
  {2, {0x71, 0x12, 0x00}},
  {2, {0x72, 0x12, 0x00}},
  {2, {0x60, 0xFF, 0x00}},
  {2, {0x61, 0xFF, 0x00}},
  {2, {0x62, 0xFF, 0x00}},
  {2, {0x63, 0xFF, 0x00}},
  {2, {0x65, 0xFF, 0x00}},
  {2, {0x66, 0xFF, 0x00}},
  {3, {0x64, 0xFF, 0x01}},
  {2, {0x64, 0xFF, 0x00}},
  {2, {0x67, 0x01, 0x00}},
  {3, {0x68, 0x01, 0x02}},   // подсветка кнопки MEDIA on
  {3, {0x68, 0x01, 0x05}},   // подсветка кнопки NAV on
  {3, {0x68, 0x01, 0x10}},   // подсветка кнопки NEXT on
  {2, {0x70, 0x11, 0x00}},   // shutdown (последняя — панель уйдёт в сон)
};
static constexpr uint8_t kSweepCount = sizeof(kSweep) / sizeof(kSweep[0]);

static bool gSweeping = false;
static uint8_t gSweepIdx = 0;
static uint32_t gSweepNextMs = 0;

static void sweepStart() {
  Serial.println(F("[SWEEP] Перебор команд панели, шаг 0.5с. СМОТРИ на панель: подсветка/поведение!"));
  Serial.println(F("[SWEEP] Последняя команда — shutdown (панель уйдёт в сон, это нормально)."));
  gSweeping = true;
  gSweepIdx = 0;
  gSweepNextMs = millis() + 300;
}

static void sweepTick() {
  if (!gSweeping) return;
  if (millis() < gSweepNextMs) return;
  if (gSweepIdx >= kSweepCount) {
    gSweeping = false;
    Serial.println(F("[SWEEP] Готово. Что-то менялось на панели (свет/поведение)?"));
    return;
  }
  const SweepEntry &e = kSweep[gSweepIdx];
  Serial.print(F("[SWEEP] "));
  Serial.print(gSweepIdx + 1);
  Serial.print('/');
  Serial.print(kSweepCount);
  Serial.print(F(": "));
  for (uint8_t i = 0; i < e.len; ++i) { printHex8(e.b[i]); Serial.print(' '); }
  Serial.println();
  sendStxFrame(e.b, e.len);
  gSweepIdx++;
  gSweepNextMs = millis() + 500;
}

// =========================
// res: монитор аналоговой линии RES (кнопки панели — резисторная лестница)
// Подключение: RES-пин панели (13=Res HU или 14=Res BT) -> A0 Arduino,
// подтяжка к 5В (внутренняя INPUT_PULLUP), GND панели <-> GND Arduino.
// Нажимай кнопки — значения analogRead меняются: у каждой кнопки свой уровень.
// =========================

static bool gResMon = false;

static void resMonTick() {
  if (!gResMon) return;
  static int lastA0 = -999, lastA1 = -999;
  static uint32_t lastMs = 0;
  int a0 = analogRead(A0);
  int a1 = analogRead(A1);
  if ((abs(a0 - lastA0) > 6 || abs(a1 - lastA1) > 6) && millis() - lastMs > 80) {
    Serial.print(F("[RES] A0(пин14 ResBT)="));
    Serial.print(a0);
    Serial.print(F("  A1(пин13 ResHU)="));
    Serial.println(a1);
    lastA0 = a0;
    lastA1 = a1;
    lastMs = millis();
  }
}

// =========================
// sweep70: перебор ВСЕХ под-команд 70 00..70 1F (enableKeys = 70 12 из этого семейства).
// Ищем команду, которая включает поток событий кнопок / двигает состояние пинга.
// =========================

static bool gSweep70 = false;
static uint8_t gSweep70Idx = 0;
static uint32_t gSweep70NextMs = 0;

static void sweep70Start() {
  Serial.println(F("[S70] Перебор 70 00..70 1F по 300мс. Смотри ping(st=..) и нажимай кнопки!"));
  gSweep70 = true;
  gSweep70Idx = 0;
  gSweep70NextMs = millis() + 300;
}

static void sweep70Tick() {
  if (!gSweep70) return;
  if (millis() < gSweep70NextMs) return;
  if (gSweep70Idx > 0x1F) {
    gSweep70 = false;
    Serial.println(F("[S70] Готово. Менялся ли ping(st=..)? Появились ли события кнопок?"));
    return;
  }
  if (gSweep70Idx == 0x11) {  // 70 11 = shutdown — пропускаем, чтобы не усыпить панель
    gSweep70Idx++;
    return;
  }
  uint8_t payload[2] = {0x70, gSweep70Idx};
  Serial.print(F("[S70] 70 "));
  printHex8(gSweep70Idx);
  Serial.println();
  sendStxFrame(payload, 2);
  gSweep70Idx++;
  gSweep70NextMs = millis() + 300;
}

// Валидные id кнопок (по таблице rampage128/README)
static bool isValidBtnId(uint8_t id) {
  switch (id) {
    case 0x01: case 0x02: case 0x03: case 0x04:
    case 0x05: case 0x06: case 0x07: case 0x08:
    case 0x0A: case 0x0B: case 0x0C: case 0x0D:
    case 0x0E: case 0x0F: case 0x10: case 0x18: case 0x38:
      return true;
  }
  return false;
}

// Декод unit-кода кнопки: 0xFE-4*id (вариант A) или 0xFF-2*id (вариант B).
// Возвращает id (>0) или -1. Формулы взаимно исключаются по чётности.
static int decodeUnitCode(uint8_t c, bool &pressed) {
  uint8_t d1 = 0xFE - c;
  if ((d1 & 0x03) == 0) {
    uint8_t t = d1 >> 2;
    if (isValidBtnId(t)) { pressed = false; return t; }
  }
  uint8_t d2 = 0xFF - c;
  if ((d2 & 0x01) == 0) {
    uint8_t t = d2 >> 1;
    if (isValidBtnId(t)) { pressed = true; return t; }
  }
  return -1;
}

// =========================
// sweep68: setLight(on) для каждой из 17 кнопок — ищем управление подсветкой кнопок
// =========================

static const uint8_t kBtnIds[] = {0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08,
                                  0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F, 0x10, 0x18, 0x38};
static constexpr uint8_t kBtnIdCount = sizeof(kBtnIds) / sizeof(kBtnIds[0]);

static bool gSweep68 = false;
static uint8_t gSweep68Idx = 0;
static uint32_t gSweep68NextMs = 0;

static void sweep68Start() {
  Serial.println(F("[S68] setLight(ON) для каждой из 17 кнопок по 400мс."));
  Serial.println(F("[S68] СМОТРИ: если какая-то кнопка мигнёт — запомни её номер по списку!"));
  gSweep68 = true;
  gSweep68Idx = 0;
  gSweep68NextMs = millis() + 300;
}

static void sweep68Tick() {
  if (!gSweep68) return;
  if (millis() < gSweep68NextMs) return;
  if (gSweep68Idx >= kBtnIdCount) {
    gSweep68 = false;
    Serial.println(F("[S68] Готово. Мигнула ли конкретная кнопка? Номер = позиция в списке."));
    return;
  }
  uint8_t id = kBtnIds[gSweep68Idx];
  uint8_t payload[3] = {0x68, 0x01, id};
  Serial.print(F("[S68] setLight ON id="));
  printHex8(id);
  Serial.println();
  sendStxFrame(payload, 3);
  gSweep68Idx++;
  gSweep68NextMs = millis() + 800;
}

// =========================
// sweep67: перебор 67 XX 00 для всех XX — ищем «тип кадра» головного блока
// =========================

static bool gSweep67 = false;
static uint16_t gSweep67Idx = 0;
static uint32_t gSweep67NextMs = 0;

static void sweep67Start() {
  Serial.println(F("[S67] Перебор 67 XX 00 для всех XX по 150мс. Смотри реакции панели!"));
  gSweep67 = true;
  gSweep67Idx = 0;
  gSweep67NextMs = millis() + 300;
}

static void sweep67Tick() {
  if (!gSweep67) return;
  if (millis() < gSweep67NextMs) return;
  if (gSweep67Idx > 0xFF) {
    gSweep67 = false;
    Serial.println(F("[S67] Готово. Была ли реакция (новые сообщения/свет/состояние)? На каком XX?"));
    return;
  }
  uint8_t frame[3] = {0x67, (uint8_t)gSweep67Idx, 0x00};
  Serial.print(F("[S67] 67 "));
  printHex8((uint8_t)gSweep67Idx);
  Serial.println(F(" 00"));
  Serial3.write(frame, 3);
  Serial3.flush();
  gTxFrames++;
  gSweep67Idx++;
  gSweep67NextMs = millis() + 150;
}

// =========================
// sweepbyte: перебор СЫРЫХ байтов 00..FF в RX панели — поиск команды-опроса кнопок.
// 0x30 уже известен как keep-alive; его «соседи» могут оказаться опросом!
// =========================

static bool gSweepByte = false;
static uint16_t gSweepByteIdx = 0;
static uint32_t gSweepByteNextMs = 0;

static void sweepByteStart() {
  Serial.println(F("[SB] Перебор сырых байтов 00..FF в RX панели по 300мс (~78с)."));
  Serial.println(F("[SB] ЖМИ КНОПКИ во время перебора! Новые [RX] после байта = нашли опрос!"));
  gSweepByte = true;
  gSweepByteIdx = 0;
  gSweepByteNextMs = millis() + 300;
}

static void sweepByteTick() {
  if (!gSweepByte) return;
  if (millis() < gSweepByteNextMs) return;
  if (gSweepByteIdx > 0xFF) {
    gSweepByte = false;
    Serial.println(F("[SB] Готово. Были ли [RX] после какого-то байта во время нажатий?"));
    return;
  }
  Serial.print(F("[SB] байт "));
  printHex8((uint8_t)gSweepByteIdx);
  Serial.println(F(" -> панель"));
  Serial3.write((uint8_t)gSweepByteIdx);
  gSweepByteIdx++;
  gSweepByteNextMs = millis() + 300;
}

// =========================
// rxtest: замер надёжности RX — шлём N команд illum, считаем 7E ACK от панели.
// 10/10 = RX читает надёжно; меньше = уровень TX панели маргинальный (нужен компаратор).
// Запускать СРАЗУ после [HAND] (в окне жизни панели).
// =========================

static bool gRxTest = false;
static uint8_t gRxTestSent = 0;
static uint32_t gRxTestAck0 = 0;
static uint32_t gRxTestNextMs = 0;
static constexpr uint8_t kRxTestN = 10;

static void rxTestStart() {
  gRxTest = true;
  gRxTestSent = 0;
  gRxTestAck0 = gPanelAcks;
  gRxTestNextMs = millis() + 300;
  Serial.print(F("[RXTEST] шлю "));
  Serial.print(kRxTestN);
  Serial.println(F(" команд illum (по 300мс), считаю 7E ACK..."));
}

static void rxTestTick() {
  if (!gRxTest) return;
  if (gRxTestSent >= kRxTestN) {
    gRxTest = false;
    uint32_t acks = gPanelAcks - gRxTestAck0;
    Serial.print(F("[RXTEST] RESULT: ACK "));
    Serial.print(acks);
    Serial.print('/');
    Serial.println(kRxTestN);
    if (acks >= kRxTestN) {
      Serial.println(F("[RXTEST] RX читает надёжно — проблема не в приёме!"));
    } else {
      Serial.println(F("[RXTEST] ACK теряются! Уровень TX панели маргинальный (2.8В vs порог 3.0В)."));
      Serial.println(F("[RXTEST] Фиксы: 1) подтяжка 2.2к к 5V на линии TX панели; 2) компаратор LM393 (опора ~3.8В);"));
      Serial.println(F("[RXTEST] 3) транзисторный инвертор с делителем. После фикса повтори rxtest."));
    }
    return;
  }
  if (millis() >= gRxTestNextMs) {
    mmi.setIllumination(0xFF);
    gRxTestSent++;
    gRxTestNextMs = millis() + 300;
  }
}

// =========================
// Команды из монитора порта (USB Serial), завершение строки — Enter
// =========================

static void printHelp() {
  Serial.println(F("[HELP] команды (Enter в мониторе порта, 115200):"));
  Serial.println(F("[HELP]   help          — этот список"));
  Serial.println(F("[HELP]   stat          — настройки UART и счётчики трафика"));
  Serial.println(F("[HELP]   baud <n>      — скорость UART, напр. baud 9600"));
  Serial.println(F("[HELP]   mode <m>      — формат кадра: 8N1 / 8N2 / 8E1 / 8E2"));
  Serial.println(F("[HELP]   scan          — автоперебор baud/mode до первого валидного кадра"));
  Serial.println(F("[HELP]   probe         — авто-эксперимент: 8E2/8E1/8N2 + enableKeys + авто-ACK"));
  Serial.println(F("[HELP]   sniff on|off  — печать сырых байтов RX/TX"));
  Serial.println(F("[HELP]   ack on|off    — авто-ACK (0x06) после каждого сообщения панели"));
  Serial.println(F("[HELP]   line          — проба пинов D15/D14 как GPIO (обрыв/инверсия/перепутанные провода)"));
  Serial.println(F("[HELP]   timing        — измерение ширины импульсов на D15 => оценка реального baud"));
  Serial.println(F("[HELP]   capture       — побитовая запись всплеска на D15 + автодекод кадров"));
  Serial.println(F("[HELP]   btncap        — ловит до 6 всплесков: жми РАЗНЫЕ кнопки по очереди!"));
  Serial.println(F("[HELP]   loopback      — тест UART3: перемычка D14<->D15, эхо 8 байт"));
  Serial.println(F("[HELP]   keys          — отправить enableKeys() вручную"));
  Serial.println(F("[HELP]   cmd <hex..>   — произвольный кадр, напр. cmd 70 11 (shutdown)"));
  Serial.println(F("[HELP]   sweep         — перебор вероятных команд панели (следи за подсветкой!)"));
  Serial.println(F("[HELP]   sweep70       — перебор 70 00..70 1F (искать включение событий кнопок)"));
  Serial.println(F("[HELP]   sweep68       — setLight ON по всем 17 кнопкам (искать подсветку кнопок)"));
  Serial.println(F("[HELP]   sweep67       — перебор 67 XX 00 для всех XX (искать тип кадра головы)"));
  Serial.println(F("[HELP]   sweepbyte     — перебор сырых байтов 00..FF в RX панели (искать опрос кнопок)"));
  Serial.println(F("[HELP]   echo5e on|off — эхо пингов с адресом 5E (голова отвечает пингу кадром)"));
  Serial.println(F("[HELP]   pingj794 on|off — немедленный ответ кадром J794 на каждый пинг панели"));
  Serial.println(F("[HELP]   rxtest        — замер надёжности RX (10 команд → счёт 7E ACK)"));
  Serial.println(F("[HELP]   echo on|off   — эхо-ответ на пинги панели тем же кадром"));
  Serial.println(F("[HELP]   ackb <hex>    — байт ACK для кадров панели (06/7E, 0 = молчание)"));
  Serial.println(F("[HELP]   confirm on|off— кадр-подтверждение события кнопки"));
  Serial.println(F("[HELP]   resp 0|1|2    — тип подтверждения (2 = подсветить нажатую кнопку)"));
  Serial.println(F("[HELP]   ping30 on|off — keep-alive вкл/выкл (против сна панели)"));
  Serial.println(F("[HELP]   ka <hex> <ms> — байт и интервал keep-alive (30 200 / 5A 50 на 19200)"));
  Serial.println(F("[HELP]   j794 on|off   — родной keep-alive головы (67 3A FD..) каждые 10с"));
  Serial.println(F("[HELP]   highcmd on|off — highlight 64 99 01 в цикле (ВЫКЛ: панель на ней виснет!)"));
  Serial.println(F("[HELP]   tx <hex..>    — сырые байты в панель, напр. tx 67 5E 00"));
  Serial.println(F("[HELP]   echo all|on|off — эхо кадров панели обратно (all = все)"));
  Serial.println(F("[HELP]   res           — монитор кнопок на RES-линии (A0, подтяжка к 5V)"));
  Serial.println(F("[HELP]   hand on|off   — авто-рукопожатие при пробуждении панели"));
  Serial.println(F("[HELP]   illum <hex>   — яркость подсветки, напр. illum FF"));
  Serial.println(F("[HELP]   high <hex>    — яркость кнопок, напр. high 99"));
  Serial.println(F("[HELP]   reset         — сбросить счётчики и парсер пакетов"));
  Serial.println(F("[HELP] примечание: на Mega инверсии RX нет в железе — нужен аппаратный инвертор,"));
  Serial.println(F("[HELP]   если сниффер видит мусор вместо кадров 10 02 ... 10 03."));
}

static void handleCommand(char *line) {
  if (gProbing) {
    gProbing = false;
    gAutoAck = false;
    Serial.println(F("[PROBE] остановлен командой"));
    return;
  }
  if (gSweeping) {
    gSweeping = false;
    Serial.println(F("[SWEEP] остановлен командой"));
  }
  if (gSweep70) {
    gSweep70 = false;
    Serial.println(F("[S70] остановлен командой"));
  }
  if (gSweep68) {
    gSweep68 = false;
    Serial.println(F("[S68] остановлен командой"));
  }
  if (gSweep67) {
    gSweep67 = false;
    Serial.println(F("[S67] остановлен командой"));
  }
  if (gSweepByte) {
    gSweepByte = false;
    Serial.println(F("[SB] остановлен командой"));
  }
  if (gScanning) {
    gScanning = false;
    Serial.println(F("[SCAN] остановлен командой"));
    scanRestore();
  }

  char *cmd = strtok(line, " ");
  if (cmd == nullptr) return;

  if (strcmp(cmd, "help") == 0 || strcmp(cmd, "?") == 0) {
    printHelp();
    return;
  }
  if (strcmp(cmd, "stat") == 0) {
    sniffFlush();
    printStat();
    return;
  }
  if (strcmp(cmd, "baud") == 0) {
    char *arg = strtok(nullptr, " ");
    if (!arg) { Serial.println(F("[UART] usage: baud <n>")); return; }
    uint32_t b = strtoul(arg, nullptr, 10);
    if (b < 300 || b > 1000000) {
      Serial.println(F("[UART] некорректная скорость (300..1000000)"));
      return;
    }
    gBaud = b;
    applyUartSettings();
    return;
  }
  if (strcmp(cmd, "mode") == 0) {
    char *arg = strtok(nullptr, " ");
    uint8_t m;
    if (!arg || !parseModeName(arg, m)) {
      Serial.println(F("[UART] usage: mode 8N1|8N2|8E1|8E2"));
      return;
    }
    gMode = m;
    applyUartSettings();
    return;
  }
  if (strcmp(cmd, "scan") == 0) {
    scanStart();
    return;
  }
  if (strcmp(cmd, "probe") == 0) {
    cmdProbe();
    return;
  }
  if (strcmp(cmd, "sniff") == 0) {
    char *arg = strtok(nullptr, " ");
    if (arg && strcmp(arg, "off") == 0) {
      gSniff = false;
      Serial.println(F("[SNIFF] сырые байты выключены (события кнопок/колес продолжат печататься)"));
    } else {
      gSniff = true;
      Serial.println(F("[SNIFF] сырые байты включены"));
    }
    return;
  }
  if (strcmp(cmd, "ack") == 0) {
    char *arg = strtok(nullptr, " ");
    if (arg && strcmp(arg, "on") == 0) {
      gAutoAck = true;
      Serial.println(F("[ACK] авто-ACK включен: на каждое сообщение панели шлём 0x06"));
    } else {
      gAutoAck = false;
      Serial.println(F("[ACK] авто-ACK выключен"));
    }
    return;
  }
  if (strcmp(cmd, "line") == 0) {
    cmdLine();
    return;
  }
  if (strcmp(cmd, "timing") == 0) {
    cmdTiming();
    return;
  }
  if (strcmp(cmd, "capture") == 0) {
    cmdCapture();
    return;
  }
  if (strcmp(cmd, "btncap") == 0) {
    cmdBtnCap();
    return;
  }
  if (strcmp(cmd, "loopback") == 0) {
    cmdLoopback();
    return;
  }
  if (strcmp(cmd, "keys") == 0) {
    Serial.println(F("[CMD] enableKeys() вручную"));
    mmi.enableKeys();
    return;
  }
  if (strcmp(cmd, "illum") == 0 || strcmp(cmd, "high") == 0) {
    char *arg = strtok(nullptr, " ");
    if (!arg) {
      Serial.print(F("[CMD] usage: "));
      Serial.print(cmd);
      Serial.println(F(" <hex, 00..FF>"));
      return;
    }
    uint8_t v = (uint8_t)strtoul(arg, nullptr, 16);
    if (strcmp(cmd, "illum") == 0) {
      Serial.println(F("[CMD] setIllumination()"));
      mmi.setIllumination(v);
    } else {
      Serial.println(F("[CMD] setHighlightLevel()"));
      mmi.setHighlightLevel(v);
    }
    return;
  }
  if (strcmp(cmd, "cmd") == 0) {
    uint8_t payload[8];
    uint8_t n = 0;
    char *arg;
    while ((arg = strtok(nullptr, " ")) != nullptr && n < 8) {
      payload[n++] = (uint8_t)strtoul(arg, nullptr, 16);
    }
    if (n == 0) {
      Serial.println(F("[CMD] usage: cmd 70 12   (payload hex-байтами, cs посчитается сам)"));
      return;
    }
    sendStxFrame(payload, n);
    return;
  }
  if (strcmp(cmd, "sweep") == 0) {
    sweepStart();
    return;
  }
  if (strcmp(cmd, "sweep70") == 0) {
    sweep70Start();
    return;
  }
  if (strcmp(cmd, "sweep68") == 0) {
    sweep68Start();
    return;
  }
  if (strcmp(cmd, "sweep67") == 0) {
    sweep67Start();
    return;
  }
  if (strcmp(cmd, "rxtest") == 0) {
    rxTestStart();
    return;
  }
  if (strcmp(cmd, "sweepbyte") == 0) {
    sweepByteStart();
    return;
  }
  if (strcmp(cmd, "highcmd") == 0) {
    char *arg = strtok(nullptr, " ");
    if (arg && strcmp(arg, "on") == 0) {
      gHighCmd = true;
      Serial.println(F("[HC] highlight 64 99 01 в цикле ВКЛ (осторожно: панель на ней виснет!)"));
    } else {
      gHighCmd = false;
      Serial.println(F("[HC] highlight 64 99 01 в цикле ВЫКЛ (безопасный режим)"));
    }
    return;
  }
  if (strcmp(cmd, "j794") == 0) {
    char *arg = strtok(nullptr, " ");
    if (arg && strcmp(arg, "off") == 0) {
      gJ794 = false;
      Serial.println(F("[J794] keep-alive головы выключен"));
    } else {
      gJ794 = true;
      gJ794NextMs = millis();
      Serial.println(F("[J794] keep-alive 67 3A FD FF FF FF FF DF F2 53 каждые 10с включен"));
    }
    return;
  }
  if (strcmp(cmd, "ka") == 0) {
    char *a1 = strtok(nullptr, " ");
    char *a2 = strtok(nullptr, " ");
    if (a1) gKaByte = (uint8_t)strtoul(a1, nullptr, 16);
    if (a2) gKaInterval = strtoul(a2, nullptr, 10);
    Serial.print(F("[KA] keep-alive: байт "));
    printHex8(gKaByte);
    Serial.print(F(" каждые "));
    Serial.print(gKaInterval);
    Serial.println(F(" мс"));
    return;
  }
  if (strcmp(cmd, "ping30") == 0) {
    char *arg = strtok(nullptr, " ");
    if (arg && strcmp(arg, "off") == 0) {
      gPing30 = false;
      Serial.println(F("[PING30] keep-alive выключен"));
    } else {
      gPing30 = true;
      Serial.print(F("[PING30] keep-alive включен: байт "));
      printHex8(gKaByte);
      Serial.print(F(" каждые "));
      Serial.print(gKaInterval);
      Serial.println(F(" мс"));
    }
    return;
  }
  if (strcmp(cmd, "resp") == 0) {
    char *arg = strtok(nullptr, " ");
    if (!arg) {
      Serial.println(F("[RESP] usage: resp 0|1|2  (0=нет, 1=dummy NEXT, 2=подсветить нажатую кнопку)"));
      return;
    }
    gRespMode = (uint8_t)strtoul(arg, nullptr, 10);
    Serial.print(F("[RESP] режим подтверждения: "));
    Serial.println(gRespMode);
    return;
  }
  if (strcmp(cmd, "confirm") == 0) {
    char *arg = strtok(nullptr, " ");
    if (arg && strcmp(arg, "off") == 0) {
      gConfirm = false;
      Serial.println(F("[CONFIRM] кадр-подтверждение события выключен"));
    } else {
      gConfirm = true;
      Serial.println(F("[CONFIRM] кадр-подтверждение события включен"));
    }
    return;
  }
  if (strcmp(cmd, "ackb") == 0) {
    char *arg = strtok(nullptr, " ");
    if (!arg) {
      Serial.println(F("[UART] usage: ackb 06|7E|0  (0 = не слать ACK вовсе)"));
      return;
    }
    gAckByte = (uint8_t)strtoul(arg, nullptr, 16);
    Serial.print(F("[UART] байт ACK для кадров панели: "));
    if (gAckByte == 0) Serial.print(F("НЕТ (молчание)"));
    else printHex8(gAckByte);
    Serial.println();
    return;
  }
  if (strcmp(cmd, "tx") == 0) {
    cmdTxRaw(nullptr);
    return;
  }
  if (strcmp(cmd, "echo") == 0) {
    char *arg = strtok(nullptr, " ");
    if (arg && strcmp(arg, "all") == 0) {
      gEchoPing = true;
      gEchoAll = true;
      Serial.println(F("[ECHO] эхо ВСЕХ кадров панели включен"));
    } else if (arg && strcmp(arg, "on") == 0) {
      gEchoPing = true;
      gEchoAll = false;
      Serial.println(F("[ECHO] эхо-ответ на пинги включен"));
    } else {
      gEchoPing = false;
      gEchoAll = false;
      Serial.println(F("[ECHO] эхо-ответ выключен"));
    }
    return;
  }
  if (strcmp(cmd, "hand") == 0) {
    char *arg = strtok(nullptr, " ");
    if (arg && strcmp(arg, "off") == 0) {
      gHandEnabled = false;
      gActStep = 0;
      Serial.println(F("[HAND] авто-рукопожатие ВЫКЛ (enableKeys/подсветка слаться не будут, ACK продолжат)"));
    } else {
      gHandEnabled = true;
      Serial.println(F("[HAND] авто-рукопожатие ВКЛ"));
    }
    return;
  }
  if (strcmp(cmd, "res") == 0) {
    gResMon = !gResMon;
    if (gResMon) {
      pinMode(A0, INPUT_PULLUP);
      pinMode(A1, INPUT_PULLUP);
      Serial.println(F("[RES] монитор A0(ResBT пин14) + A1(ResHU пин13) включен (подтяжка к 5V)."));
      Serial.println(F("[RES] Жми кнопки панели и крути колесо — смотри изменения значений!"));
    } else {
      Serial.println(F("[RES] монитор выключен"));
    }
    return;
  }
  if (strcmp(cmd, "echo5e") == 0) {
    char *arg = strtok(nullptr, " ");
    if (arg && strcmp(arg, "on") == 0) {
      gEcho5E = true;
      Serial.println(F("[E5E] эхо пингов с адресом 5E (как у головы) включен"));
    } else {
      gEcho5E = false;
      Serial.println(F("[E5E] выключен"));
    }
    return;
  }
  if (strcmp(cmd, "pingj794") == 0) {
    char *arg = strtok(nullptr, " ");
    if (arg && strcmp(arg, "on") == 0) {
      gPingJ794 = true;
      Serial.println(F("[PJ794] немедленный ответ кадром J794 на каждый пинг панели включен"));
    } else {
      gPingJ794 = false;
      Serial.println(F("[PJ794] выключен"));
    }
    return;
  }
  if (strcmp(cmd, "reset") == 0) {
    gRxBytes = gValidFrames = gTxFrames = gEvents = 0;
    mmi.resetParser();
    Serial.println(F("[CMD] счётчики и парсер сброшены"));
    return;
  }

  Serial.print(F("[CMD] неизвестная команда: "));
  Serial.print(cmd);
  Serial.println(F("  (help — список команд)"));
}

static char cmdBuf[48];
static size_t cmdLen = 0;

static void pollUsbCommands() {
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      cmdBuf[cmdLen] = '\0';
      handleCommand(cmdBuf);
      cmdLen = 0;
    } else if (cmdLen < sizeof(cmdBuf) - 1) {
      cmdBuf[cmdLen++] = c;
    }
  }
}

// =========================
// setup / loop
// =========================

void setup() {
  Serial.begin(115200);
  delay(200);

  Serial.println();
  Serial.println(F("=== Audi MMI 3G Audio test (Arduino Mega 2560, Serial3/UART3 + arduinoMmi) ==="));
  Serial.println(F("[MMI] Авто-режим: при включении панели сам шлю enableKeys+подсветку (окно активации),"));
  Serial.println(F("[MMI] ACK 0x06 на её сообщения (она отвечает нам 0x7E). Команды: help"));

  // Конструктор Mmi уже сделал begin(9600, mode); применяем наши настройки явно.
  applyUartSettings();

  // Хуки сниффера: всё, что ходит по UART3, дублируется в монитор порта.
  mmi.setTapRx(sniffRxByte);
  mmi.setTapTx(sniffTxFrame);

  size_t created = 0;
  for (size_t i = 0; i < kButtonEntryCount && created < MMI_BUTTON_COUNT; ++i) {
    gButtons[i] = mmi.createButton(kButtons[i].id);
    if (!gButtons[i]) {
      Serial.print(F("[WARN] createButton failed for id 0x"));
      Serial.println(kButtons[i].id, HEX);
      continue;
    }
    gLights[i] = new MmiLight(kButtons[i].id, &mmi);
    ++created;
  }
  Serial.print(F("[MMI] buttons created: "));
  Serial.println((unsigned)created);

  gSmallWheel = mmi.createWheel(0x40);
  gBigWheel   = mmi.createWheel(0x50);

  Serial.print(F("[MMI] setup done. UART3: "));
  printUartSettings();
  Serial.println(F("[MMI] Жду события питания (0xFF/0x38), затем 0x35 ACTIVATED."));
  Serial.println(F("[MMI] Кнопки/колеса — [BTN]/[WHEEL], сырой трафик — [RX]/[TX]."));
  Serial.println(F("[MMI] Тишина => команда scan. Диагностика: line/timing/capture/loopback."));
}

void loop() {
  pollUsbCommands();
  scanTick();
  sweepTick();
  sweep70Tick();
  sweep68Tick();
  sweep67Tick();
  sweepByteTick();
  rxTestTick();
  resMonTick();
  activationTick();

  // Keep-alive: сырой байт в RX панели (байт/интервал настраиваются командой ka)
  if (gPing30 && millis() >= gPing30NextMs) {
    Serial3.write(gKaByte);
    gPing30NextMs = millis() + gKaInterval;
  }

  // Keep-alive J794: родной кадр головы каждые 10 секунд — держит панель включённой
  // и (по реверсу Neilsproject) открывает передачу нажатий кнопок в формате 10 02 XX YY 10 03
  if (gJ794 && millis() >= gJ794NextMs) {
    Serial3.write(kJ794KeepAlive, sizeof(kJ794KeepAlive));
    Serial3.flush();
    gTxFrames++;
    Serial.println(F("[J794] 67 3A FD FF FF FF FF DF F2 53 (keep-alive головы)"));
    gJ794NextMs = millis() + 10000;
  }

  mmi.update(onMmiEvent);

  sniffFlushIfIdle();

  for (size_t i = 0; i < kButtonEntryCount; ++i) {
    MmiButton *btn = gButtons[i];
    if (!btn) continue;

    const bool pressedNow = btn->isPressed() || btn->isHeld();

    // MmiLight::set() каждый раз шлёт кадр на панель — шлём только при смене состояния.
    if (MIRROR_TO_MMI_LIGHTS && gLights[i] && gLights[i]->isOn() != pressedNow) {
      gLights[i]->set(pressedNow);
    }

    if (pressedNow && !gLastPressed[i]) {
      Serial.print(F("[BTN] DOWN  id=0x"));
      if (kButtons[i].id < 0x10) Serial.print('0');
      Serial.print(kButtons[i].id, HEX);
      Serial.print(F("  "));
      Serial.println(kButtons[i].name);
    } else if (!pressedNow && gLastPressed[i]) {
      Serial.print(F("[BTN] UP    id=0x"));
      if (kButtons[i].id < 0x10) Serial.print('0');
      Serial.print(kButtons[i].id, HEX);
      Serial.print(F("  "));
      Serial.println(kButtons[i].name);
    }
    gLastPressed[i] = pressedNow;
  }

  if (gSmallWheel && gSmallWheel->wasTurned()) {
    Serial.print(F("[WHEEL] SMALL delta="));
    Serial.println((int)gSmallWheel->getAmount());
  }
  if (gBigWheel && gBigWheel->wasTurned()) {
    Serial.print(F("[WHEEL] BIG   delta="));
    Serial.println((int)gBigWheel->getAmount());
  }

  static uint32_t lastStatMs = 0;
  if (millis() - lastStatMs >= 10000) {
    lastStatMs = millis();
    sniffFlush();
    printStat();
  }

  // Подсказка: байты идут, но кадры не декодируются — нужен capture
  static bool gCaptureHintShown = false;
  if (!gCaptureHintShown && gRxBytes > 10 && gValidFrames == 0) {
    gCaptureHintShown = true;
    sniffFlush();
    Serial.println(F("[HINT] Байты от панели идут, но кадры 10 02..10 03 пока не видны."));
    Serial.println(F("[HINT] Жми кнопки на панели (после [HAND] enableKeys) и/или запусти capture."));
  }
}

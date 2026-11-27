# Архитектура

## Слои

1. **Transport** — ELM327 (Bluetooth Classic SPP / BLE / USB / WiFi TCP 35000)
2. **Protocol** — SAE J1979 (Mode 01/02/03/04), ISO-TP
3. **Domain** — PID decoding, DTC parsing, freeze frame
4. **AI** — Grok API с контекстом машины + истории
5. **UI** — Dashboard + Chat + History

## Рекомендуемый стек (мобильный)

- Flutter + `obd2` (BLE) или `obd2_kit` (универсальный транспорт)
- Локальная SQLite / Drift для истории
- HTTP-клиент к `https://api.x.ai/v1/chat/completions`

## ИИ-промпт (рекомендуемый)

Система: «Ты автомобильный диагност. Отвечай кратко, по делу, на русском. Всегда указывай уровень уверенности и что ещё нужно проверить.»

Пользователь: VIN (маскированный), DTC + freeze frame, live PIDs за последние 30 с, симптомы от владельца.

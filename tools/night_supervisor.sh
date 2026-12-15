#!/usr/bin/env bash
# Сторож ночной сессии: круг приёмки каждые 40 минут до 07:20 +02:00.
set -u
cd "C:/Users/osakadrift/Documents/моё/surrogates/instrument-docs" || exit 1
mkdir -p out/night1207
LOG="out/night1207/supervisor.log"

deadline_epoch() {
  python3 -c "import datetime;print(int(datetime.datetime(2026,12,7,7,20,tzinfo=datetime.timezone(datetime.timedelta(hours=2))).timestamp()))"
}
now_epoch() {
  python3 -c "import datetime;print(int(datetime.datetime.now().astimezone().timestamp()))"
}

echo "[$(date '+%F %T')] сторож запущен" >> "$LOG"

while :; do
  if [ "$(now_epoch)" -ge "$(deadline_epoch)" ]; then
    echo "[$(date '+%F %T')] дедлайн 07:20, выход" >> "$LOG"
    break
  fi

  echo "[$(date '+%F %T')] круг сторожа старт" >> "$LOG"

  hermes chat -q "Выполни один круг сторожа по SUPERVISOR-TASK.md в папке C:/Users/osakadrift/Documents/моё/surrogates/instrument-docs. Прочитай файл, пройди все шесть шагов, запиши блок в out/night1207/SUPERVISOR-LOG.md и поставь tick. Продукт не правь." \
    -m deepseek-v4.1-flash --provider opencode-go --oneshot >> "$LOG" 2>&1

  echo "[$(date '+%F %T')] круг сторожа завершён, код $?" >> "$LOG"
  sleep 2400
done

echo "[$(date '+%F %T')] сторож остановлен" >> "$LOG"

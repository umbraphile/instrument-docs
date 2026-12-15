#!/usr/bin/env bash
# Ночной цикл 06→07.12: перезапускает сессию Hermes до 07:45 +02:00.
# Каждый круг читает контракт и продолжает с текущего состояния PLAN.
set -u
cd "C:/Users/osakadrift/Documents/моё/surrogates/instrument-docs" || exit 1
mkdir -p out/night1207
LOG="out/night1207/loop.log"
AGENT_LOG="out/night1207/agent.log"

deadline_epoch() {
  python3 -c "import datetime;print(int(datetime.datetime(2026,12,7,7,45,tzinfo=datetime.timezone(datetime.timedelta(hours=2))).timestamp()))"
}

now_epoch() {
  python3 -c "import datetime;print(int(datetime.datetime.now().astimezone().timestamp()))"
}

echo "[$(date '+%F %T')] цикл запущен" >> "$LOG"

while :; do
  if [ "$(now_epoch)" -ge "$(deadline_epoch)" ]; then
    echo "[$(date '+%F %T')] дедлайн 07:45, выход" >> "$LOG"
    break
  fi

  echo "[$(date '+%F %T')] круг старт" >> "$LOG"

  hermes chat -q "Продолжение ночной сессии по атласу инструментов (папка C:/Users/osakadrift/Documents/моё/surrogates/instrument-docs). Открой NIGHT-CONTRACT-1207.md, PLAN-NIGHT-1207.md и последние отчёты в out/night1207, посмотри night_clock.py status. Продолжай очередь задач с того места, где остановился: разведка, правки непересекающимися волнами, аудит, приёмка. После каждой волны — tick с артефактом. Пиши только свои прогоны с командами и числами. До дедлайна 08:00 не останавливайся на слове «готово»: если очередь закрыта, бери вопросы из OPEN-QUESTIONS-1207.md. Не коммить." \
    -m deepseek-v4.1-flash --provider opencode-go --oneshot >> "$AGENT_LOG" 2>&1

  rc=$?
  echo "[$(date '+%F %T')] круг завершён, код $rc, лог $AGENT_LOG" >> "$LOG"

  # Круг может упасть на сети или лимите — пауза и следующий круг.
  sleep 30
done

echo "[$(date '+%F %T')] цикл остановлен" >> "$LOG"

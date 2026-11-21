#!/bin/sh
# =====================================================================
# panel-trace-dump  (MMI3G-Toolkit custom module)
# Копирует на SD-карту ВСЁ, что связано с DSI-протоколом операторной
# панели (SPHKeyPanel) из головы J794:
#   1. Трейсы syslog/irc: Panel/KeyBoard (22-42КБ) — ЗАПИСАННЫЙ ДИАЛОГ
#      головы с панелью (включая стартовую последовательность!),
#      накапливается в персистентной flash за всю жизнь головы.
#   2. DSI-бинарники из ifs-root (SPHKeyPanel/DSI сервисы).
#   3. Полный syslog и список bin/sbin для анализа.
#
# Установка: закодировать через tools/builder/encoder.py из MMI3G-Toolkit
# (XOR copie_scr.sh) -> /sdcard/metainfo2.txt + script -> вставить SD
# в голову J794 -> скрипт исполнится от root автоматически.
# SD монтируется как /fs/sd0 (проверить: ls /fs).
# =====================================================================

D=/fs/sd0/panel_dump
mkdir -p $D 2>/dev/null

echo "panel-trace-dump: start" > $D/status.txt

# 1) Трейсы диалога с панелью (syslog-формат, ГЛАВНЫЙ ТРОФЕЙ)
cp /mnt/efs-persist/syslog/irc/Panel    $D/Panel_persist.txt    2>/dev/null
cp /mnt/efs-persist/syslog/irc/Panel_1  $D/Panel_persist_1.txt  2>/dev/null
cp /mnt/efs-persist/syslog/irc/KeyBoard $D/KeyBoard_persist.txt 2>/dev/null
cp /mnt/efs-persist/syslog/irc/KeyBoard_1 $D/KeyBoard_persist_1.txt 2>/dev/null
cp /HBpersistence/syslog/irc/Panel      $D/Panel_hb.txt         2>/dev/null
cp /HBpersistence/syslog/irc/Panel_1    $D/Panel_hb_1.txt       2>/dev/null
cp /HBpersistence/syslog/irc/KeyBoard   $D/KeyBoard_hb.txt      2>/dev/null
cp /HBpersistence/syslog/irc/KeyBoard_1 $D/KeyBoard_hb_1.txt    2>/dev/null

# 2) Все DSI-трейс-скоупы целиком
cp -r /mnt/efs-system/TraceScopes $D/TraceScopes 2>/dev/null

# 3) DSI/SPH-бинарники из ifs-root (сервис SPHKeyPanel и DSI-мастер)
ls /mnt/ifs-root/bin  > $D/ifs-bin-list.txt  2>/dev/null
ls /mnt/ifs-root/sbin >> $D/ifs-bin-list.txt 2>/dev/null
for f in `ls /mnt/ifs-root/bin /mnt/ifs-root/sbin 2>/dev/null`
do
  case $f in
    *dsi*|*Dsi*|*DSI*|*sph*|*Sph*|*SPH*|*panel*|*Panel*|*key*|*Key*)
      cp /mnt/ifs-root/bin/$f $D/ 2>/dev/null
      cp /mnt/ifs-root/sbin/$f $D/ 2>/dev/null
      ;;
  esac
done

# 4) Полный syslog текущего boot'а + конфиги
cp /mnt/efs-persist/syslog/slog* $D/ 2>/dev/null
ls -la /dev/dsi > $D/dev_dsi.txt 2>/dev/null
pidin -f aenA > $D/pidin.txt 2>/dev/null

sync
echo "panel-trace-dump: done, see panel_dump/" >> $D/status.txt
echo "panel-trace-dump: done"

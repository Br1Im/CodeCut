# Линия 17

Вымышленная история. Здесь оригинальные генераторы визуалов и саунд-дизайна. Готовые видео и начитка в Git не входят.

1. Установите зависимости из requirements.txt и добавьте FFmpeg и ffprobe в PATH.
2. Запустите python three/desk.py A 720 и python three/desk.py C 720 из этого каталога (детали в three/README.txt). Для средней части смотрите motion/README.txt.
3. Соберите музыку и шумы через python audio/line17_sound.py. Положите шесть голосовых фрагментов в voice/0.wav … voice/5.wav по cue.json. Можно начитать самому. voice-cont.mjs при явном запуске отправляет сценарий Fish Audio и требует ключ; split_continuous.py рассчитан на паузы именно в исходной начитке.
4. В Git Bash/WSL или Linux: bash finish.sh. В Windows можно запустить python compose.py и python mix.py после подготовки источников, затем свести результат командой FFmpeg из finish.sh. node project.mjs даёт переносимый проект Shotcut в editor/.

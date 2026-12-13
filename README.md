# CodeCut 0.11

Локальная медиастанция для сборки роликов через MCP. Здесь исходники, а не установщик Adobe, Blender, Shotcut или FFmpeg.

## Запуск

1. Установите Node.js 22 или новее. Используйте ffmpeg и ffprobe из PATH или поместите их в engine/.
2. Выполните **node station.mjs stdio**. В MCP-клиенте задайте команду node и аргументы: полный путь к station.mjs, затем stdio. Перезапустите клиент после обновления кода.
3. Исходники кладите в Inbox/. CodeCut создаёт Inbox/, Project/ и Export/ сам. Для отдельного рабочего каталога задайте MIDAS_WORKSPACE существующей папкой.
4. Дополнительно: Blender из PATH либо engine/, портативный [Shotcut](https://shotcut.org/download/) для Windows в tools/Shotcut/. Adobe After Effects — только при наличии установленной лицензированной программы; базовый монтаж её не требует.
5. Fish Audio — опционально. Сохраните собственный FISH_API_KEY вне Git в окружении. fish_voice_status проверяет наличие ключа без сетевого запроса. Для озвучивания нужен явный выбор отправки текста; платная модель автоматически не включается.

## Навигация

- **station.mjs и studio/**: MCP, монтаж, генерация процедурных сцен, адаптеры Shotcut, After Effects и Fish Audio.
- **Documentary/**: промпты, монтажный лист и субтитры для 45-секундного примера.
- **docs/**: [документальный режим](docs/DOCUMENTARY.md), [монтаж в Shotcut](docs/SHOTCUT.md), [интеграция с After Effects](docs/AFTER-EFFECTS.md).
- **examples/**: исходники сцен, саунд-дизайна и монтажа «Линии 17» и «Кабеля под Атлантикой». Тяжёлые рендеры, голоса Fish и медиа из рабочих папок не коммитятся.
- **tests/**: проверки на синтетических кадрах, включая MCP, таймлайн, экспорт и имитацию Fish без HTTP-запросов.

Монтаж из готовых ассетов: list_media → doc_assemble (сначала просмотр плана) → render_video или shotcut_export → shotcut_render. Для создания сцен начните со studio_engines. Код сам по себе не является универсальной моделью text-to-video.

## Проверка

    npm run test:voice
    npm run test:documentary
    npm run test:shotcut

Для проверок монтажа нужны FFmpeg и ffprobe. На Linux тест Shotcut использует системный MLT. Предпочтителен stdio; HTTP слушает только loopback и требует заданного локально MIDAS_MCP_TOKEN. Не добавляйте ключи, настройки MCP, пользовательские файлы и рабочие таймлайны в Git. Шрифты сопровождаются лицензиями; условия публикации медиа и голосов проверяются отдельно.

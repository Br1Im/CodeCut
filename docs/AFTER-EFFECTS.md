# MIDAS Cut 0.8 • After Effects через MCP

Редактируемая композиция для Adobe After Effects и локальное MP4 для проверки из одного описания. Blender остаётся для настоящего 3D, FFmpeg — для монтажа и быстрой проверки на любом ПК. Новых сетевых служб, API-ключей или стороннего MCP-сервера не требуется. На диске остаются те же Inbox, Project, Studio и Export.

## Быстрый старт

1. Полностью перезапусти подключённый MCP-клиент, чтобы он заново запустил `station.mjs` и обновил список инструментов. Для прямого подключения по stdio: `node`, аргументы — абсолютный путь к `station.mjs` и `stdio`. На Windows пример: `node "%USERPROFILE%\Desktop\MIDAS Cut\station.mjs" stdio`.
2. Вызови `ae_status` без аргументов. `available` означает, что найден AfterFX.exe, `aerender` — найден рендерер. Лицензия не проверяется. Даже при двух false доступны создание пакета и реальное видео FFmpeg.
3. Скажи модели:
   > Сделай пятисекундную заставку 16:9 «Чудный день» с подзаголовком «Ужасная ночь». Вызови ae_prepare: source title, treatment noir, durationMs 5000, previewQuality full. Дождись ready через ae_status с packageId. Проверь начало, середину и уход текста через ae_review. Верни MP4 и папку с исходниками. Не запускай Adobe.
4. Или положи PNG/JPEG в Inbox:
   > Найди мой портрет в ae_assets. Через ae_prepare создай восьмисекундный ролик 1:1, source still, framing fit, motion push, treatment indigo, previewQuality full. Добавь «MIDAS» в нижней трети с 5000 до 7700 мс, оставь оригинальный саундтрек. Проверь три кадра.
5. Папка результата — `Export/After Effects/<packageId>/`. Переноси её целиком: внутри `MIDAS.jsx`, `manifest.json`, `preview.mp4`, пластины и WAV. Скрипт использует относительные пути. `ready` означает готовый пакет и проверенную MP4-копию, а не сохранённый Adobe-проект.

## Команды

- **ae_assets {}** — список изображений из Inbox и их imageId. До 55 МБ и 36 Мп на фото. Для видео/аудио используй list_media и обычные инструменты монтажа.
- **ae_prepare** — асинхронно создаёт независимый набор с новым packageId. Обязателен один источник:
  - `{"source":"title","title":"MIDAS","subtitle":"Ночной сеанс","treatment":"noir","durationMs":4200,"previewQuality":"full"}`
  - `{"source":"still","imageId":"<из ae_assets>","aspect":"1:1","framing":"fit","motion":"locked","durationMs":5000,"cards":[{"title":"ВЕРСИЯ 01","startMs":3000,"endMs":4700}]}`
  - `{"source":"timeline","expectedRevision":3,"aspect":"16:9","transition":"ink"}` — текущий монтаж из get_timeline, до 3 минут. Clips остаются отдельными; кадрирование, исходные цветокоррекция и огибающие клипов запечены в пластины. Музыка, прямой звук, эффекты, субтитры — раздельные слои.
  - `{"source":"studio","slug":"money-rain-noir","jobId":"<из studio_render>","expectedRevision":1,"title":"MIDAS","titleStartMs":4700,"titleEndMs":7400}` — завершённая постановка в текущей редакции. Studio сохраняет формат 9:16, разрешение и частоту кадров рендера. Отдельно передаются готовые шоты и две звуковые дорожки. 3D-геометрия остаётся в исходниках Blender, не подменяется плоской «3D-моделью» AE. Качество boards — раскадровка со статичными 3D-кадрами.
- **ae_status {packageId}** — жди status=ready, failed или cancelled; для Adobe смотри отдельный nativeStatus. Идентификаторы управления живут в текущем сеансе сервера (до 60 последних пакетов). Смена сеанса не удаляет файлы.
- **ae_review {packageId, timesMs:[300,1100,2600]}** — до шести JPEG непосредственно из MP4. Для результата Adobe добавь `version:"native"`. Если видео изменилось на диске, проверка откажет.
- **ae_launch {packageId, mode:"open"}** — только при запросе пользователя. После проверки файлов запускает установленный AfterFX.exe через -r. Дождись nativeStatus=project-saved; затем доступен настоящий MIDAS.aep. Режим **render** дополнительно запускает aerender.exe на этой композиции с шаблоном Lossless и собирает из AVI проверенный native.mp4; дождись nativeStatus=complete. Нужны рабочая лицензия, шаблон Lossless с поддержкой аудио, а также свободное место под несжатое промежуточное видео. Если шаблон переименован, локализован либо не выводит звук, используй сохранённый проект и ручную очередь. Мониторинг не подтверждает подлинность/лицензию Adobe.
- **ae_cancel {packageId}** — прерывает обработку или ожидание. Не закрывает окно After Effects, не удаляет готовые файлы. Нативное приложение может закончить сохранение позднее.

## Визуальные параметры

- treatment: noir (тёплый шрифт с засечками), indigo (холодный акцент), signal (киноварный акцент).
- aspect: 16:9, 9:16, 1:1. У title, still и timeline размер 1920×1080, 1080×1920 или 1080×1080, 30 fps. previewQuality: half — быстрый просмотр, full — MP4 в полном размере исходной композиции. Это FFmpeg-версия, не Adobe. При синхронизации используется ближайший кадр.
- title + subtitle, placement: center или lower-third, titleStartMs/titleEndMs. До 12 дополнительных `cards` со своими title, subtitle, placement, startMs, endMs; минимум 550 мс, без наложений между карточками. В видео не переносится разметка ASS. Шрифт и движение в Adobe и в FFmpeg могут отличаться.
- Сигнал между шотами: transition cut (стык) или ink (краткое затемнение, хронометраж сохранён).
- Для still: framing fill (центрированная обрезка) или fit (полный кадр с полями). Для still и title: durationMs 1200–30000, motion push/pull/locked, score original/silent. Чтобы полностью исключить обрезку фото, выбери fit + locked.
- Совместимость: код шаблона ExtendScript не предоставляет произвольный запуск JS/JSX, передачу файловых путей или выбор исполняемых команд через MCP. Запуск из клиента ограничен исходным неизменённым пакетом текущего сеанса и стандартной папкой Adobe под Program Files на Windows.

## Как включить настоящий After Effects

На Windows установи официальную версию через Creative Cloud и войди в свою учётную запись с доступом к After Effects. Один раз открой приложение, закончи стартовую настройку и оставь пустой проект. Убедись, что ae_status сообщает available=true. Скрипт не закрывает непустые проекты и не перезаписывает существующий MIDAS.aep. Если открыт другой проект, сохрани и закрой его сам, создай пустой и заново подготовь пакет.

Можно воспользоваться пакетом и без автоматического обнаружения: **File → Scripts → Run Script File → MIDAS.jsx**. В After Effects появится композиция MIDAS_Master. Если Adobe не позволяет автоматическую запись, сохрани вручную через File → Save As; адаптер не меняет общие разрешения программы. Для повторного запуска после ручных правок готовь новый пакет, а не подменяй JSX.

## Проверка

`node selftest-ae.mjs --quick` — один короткий автономный тест без запуска Adobe. `node selftest-ae.mjs` — четыре входа, негативные проверки, отмена, субтитры, монтаж и Studio. Тест использует настоящий MCP stdio, FFmpeg и временную рабочую папку; API Adobe моделируется только для структурной проверки шаблона. Настоящая запись .aep и рендер требуют теста в лицензированном Adobe After Effects.

Справка Adobe: [скрипты и AfterFX -r](https://helpx.adobe.com/after-effects/desktop/automate-in-after-effects/automate-animation/scripts.html) · [aerender](https://helpx.adobe.com/after-effects/desktop/render-and-export/automate-rendering/automated-rendering-network-rendering.html) · [очередь и шаблоны](https://helpx.adobe.com/after-effects/desktop/render-and-export/basics-of-rendering-and-exporting/basics-rendering-exporting.html).


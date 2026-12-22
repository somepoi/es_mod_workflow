# Reusable-workflow с набором линтеров и деплоем в мастерскую для модов на "Бесконечное лето"

Примеры с `@main` рассчитаны на актуальную версию этого репозитория после публикации изменений. Для воспроизводимого запуска укажите SHA коммита с нужной версией workflow. Вспомогательные файлы для проверки и публикации берутся из той же ревизии через [контекст job в GitHub Actions](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#job-context). [Термины проекта](GLOSSARY.md).

## Один мод для ПК и Android с autoinit

Если мод уже наследует `autoinit_store.AutoInit`, менять вызов workflow не нужно. Если мод обходится без библиотеки, сборка ничего для неё не скачивает.

| Где запускается мод | Как подключается autoinit |
| --- | --- |
| Basic Lint и компиляция | Workflow ставит библиотеку рядом с модом в чистую копию игры. |
| Steam Workshop | В пакет попадает только мод. Один раз добавьте autoinit в обязательные предметы на странице мода и укажите ссылку в описании. Игроку нужна подписка на оба предмета. Workflow не меняет список зависимостей Steam. |
| ПК без Steam | Скачайте [релиз autoinit](https://github.com/somepoi/autoinit/releases/latest) и положите из него `autoinit.rpy` и `LICENSE` в `game/autoinit/` рядом с `game/mymod/`. Демонстрационные сценарии и ресурсы копировать не нужно. |
| Android | ZIP включает скрипт и лицензию. Для каждого мода конвертер переименовывает `autoinit_store` в отдельное пространство имён, чтобы разные версии библиотеки могли работать в одной игре. |

Пример подключения в любом `.rpy` мода для `project_name: mymod`

```renpy
init python:
    class AutoInit_mymod(autoinit_store.AutoInit):
        modID = "mymod"
        modPostfix = "mymod"

init:
    $ AutoInit_mymod()
```

Имя папки мода, `modID` и `project_name` должны совпадать. Используйте уникальные имя класса и `modPostfix`, чтобы несколько модов могли работать одновременно. В версии 1.0 библиотека создаёт класс на этапе `init -1500`. Если нужны ранние блоки, объявите подкласс на `-1499` и создайте экземпляр на `-1498`. При одинаковом приоритете порядок зависит от пути к файлу.

По умолчанию сборка берёт последний релиз autoinit. Файл `.autoinit-version` в корне мода позволяет закрепить тег, например `1.0`, или явно запросить `latest`. Это применяется к проверке и мобильному ZIP. На ПК версию отдельно установленной библиотеки определяет игрок.

Если мод содержит свою реализацию `autoinit_store.AutoInit`, сборка использует её. Мобильный конвертер переписывает прямые ссылки на store в `.rpy`. Если мод ищет store по строке, перейдите на прямую ссылку. Старые ZIP нужно пересобрать, чтобы применить изоляцию к ним. Кэш `autoinit_cache.json`, папка `output/` и файл `.autoinit-version` исключаются из пакетов.

Для установленной Steam-версии «Бесконечного лета» проверен [Ren’Py SDK 7.4.11](https://www.renpy.org/release/7.4.11). Если в старом вызове workflow задано `sdk_version: "8.1.3"`, уберите эту строку или укажите версию движка вашей игры. Без исходников игра на 7.4.11 не смогла прочитать сценарии, собранные на 8.1.3.

## Откуда берётся игра

Basic Lint и сборка пакета Steam скачивают [ZIP с «Бесконечным летом»](https://drive.google.com/file/d/1MM3B6VRDXJDwQphj_sWuG8AthqIu8s-y/view) через `gdown`. В архиве ожидается папка `Everlasting Summer/game/`. SDK скачивается отдельно с renpy.org. GitHub Actions кэширует оба файла. `google_drive_id` выбирает архив, а `es_ver` сбрасывает его кэш при обновлении файла по тому же ID.

`download_tools.yml` заполняет кэш без распаковки. Мобильный workflow использует образ ESTool из GHCR и файлы мода.

## Проверка орфографии, возможных ошибок в коде и поиск маркеров (workflow *lint_es_mod.yml*)
Данный workflow - это переиспользуемая конфигурация GitHub-Actions, которая запускает серию проверок для модов на "Бесконечное лето". Проверки можно включать независимо.
1. Подготовка окружения для Basic Lint
    * SDK и игра распаковываются во временную папку. Если `run_basic_lint: false`, остальные проверки обходятся без этих архивов.

2. Запуск проверок (линтеров)
    * Marker Lint: проверяет мод на наличие маркеров (например **# TODO** и **# FIXME**), заданных через конфигурационный файл

    ![image](https://github.com/user-attachments/assets/fa435392-fedf-49d9-86f8-122cfd57ef09)

    * Text Lint: проверяет текст мода на орфографические, стилистические и пунктуационные ошибки

    ![image](https://github.com/user-attachments/assets/9270b1d7-48f7-4af9-a444-68970aee937b)

    * Code Lint: проверяет код из папки `folder`
    * Basic Lint: встроенный линтер Ren’Py. Полный отчёт сохраняется в артефакт `renpy-lint-*`. Короткий отчёт также виден в сводке задачи.

    ![image](https://github.com/user-attachments/assets/cec5be52-1a64-47dc-9a12-c539d0397550)

3. Вывод отчетов
    * Отчет по каждому из шагов выводится в вкладку Actions внутри репозитория

    ![image](https://github.com/user-attachments/assets/d33160c2-3014-47d8-83ba-0f1672567b68)

## Добавление workflow *lint_es_mod.yml* к себе в репозиторий
1. Создание файла вызова workflow

В корне репозитория по пути `.github/workflows/` необходимо создать файл, например `lint.yml` со следующим содержимым:
```yml
name: Lint ES Mod

on:
  push:
    branches: main

jobs:
  lint:
    uses: somepoi/es_mod_workflow/.github/workflows/lint_es_mod.yml@main
    with:
      project_name: "Название вашего мода"     # ОБЯЗАТЕЛЬНО: Название мода
      sdk_version: "7.4.11"                    # Можно оставить значение по умолчанию
      google_drive_id: "ВАШ_GOOGLE_DRIVE_ID"   # ID архива с игрой
      es_ver: "1"                              # Версия архива для кэширования
      grammar_check_files: "scenario/main.rpy" # Файлы или папка для text-lint
      exclusions: "exclusions.yml"             # Файл со словами исключениями
      output_type: "markdown"                  # Формат вывода отчета
      folder: "code"                           # Папка для marker-lint
      markers: "markers.yml"                   # Файл с маркерами для проверки
      run_marker_lint: true                    # Запустить проверку маркеров
      run_text_lint: true                      # Запустить текстовый линт
      run_code_lint: true                      # Запустить проверку кода
      run_basic_lint: true                     # Запустить базовую проверку через Ren’Py линтер
```

2. Настройка параметров
* `project_name`: название мода, будет использоваться для формирования пути, куда копируются файлы репозитория для проверки. Например, если мод лежит по пути `Everlasting Summer/game/MyMod`, то в качестве значения параметра `project_name` нужно указать `MyMod`
* `sdk_version` задаёт версию Ren’Py SDK. По умолчанию используется 7.4.11.
* `google_drive_id`: ID архива с игрой на Google Drive. Можно использовать "1MM3B6VRDXJDwQphj_sWuG8AthqIu8s-y" либо указать свой
* `es_ver`: версия игры, используется для кэширования
* `grammar_check_files`: список файлов для проверки в шаге `Text Lint`. Возможные варианты:
    * Проверка одного файла
      ```yaml
        grammar_check_files: code/scenario.rpy
      ```
    * Проверка нескольких файлов
      ```yaml
      grammar_check_files: >-
          code/bsar_sotp_scenario.rpy
          code/bsar_insomnia_scenario.rpy
      ```
    * Проверка целой папки
      ```yaml
      grammar_check_files: code/scenario
      ```
* `exclusions`: путь к файлам с исключениями для проверки `Text Lint`. Файл должен быть формата `.yml`. Слова, указанные в данном файле не будут восприниматься линтеров как ошибки. Пример файла:
```yaml
words:
  - "Нит"
  - "опознаю"
  - "Ниту"
  - "Ниточнику"
  - "Пионерчика"
  - "красноволосыми"
  - "врывов"
  - "пара-тройка"
```

* `output_type`: формат вывода отчетов. Для GitHub Actions нужно оставить `markdown`, чтобы отчет автоматически скопировался в переменную окружения и вывелся в раздел `Actions`. Так же возможен вариант `console`
* `folder`: путь к папке для поиска маркеров шагом `Marker Lint`. 
* `markers`: путь к файлу с маркерами. Маркеры задаются в файле формата `.yml`. Пример файла:
```yaml
markers:
  - "# TODO"
  - "# FIXME"
```
* `run_code_lint`: запускать ли проверку кода (по умолчанию true)
* `run_marker_lint`: нужно ли запускать поиск маркеров (по умолчанию true)
* `run_text_lint`: нужно ли запускать линтер текста (по умолчанию true)
* `run_basic_lint`: нужно ли запускать линтер кода (по умолчанию true)  

## Деплой мода в Steam Workshop (workflow *deploy_to_steam.yml*)
Каждая публикация для «Бесконечного лета» использует [правила ES_Content_Uploader 2.2.0](#es_content_uploader). Всё выполняется в GitHub Actions на стандартных машинах `ubuntu-latest`. Устанавливать Steam на свой компьютер для деплоя не требуется.

## Добавление workflow *deploy_to_steam.yml* к себе в репозиторий
1. Выберите способ публикации

| Как запускать | Что передать в workflow | Что делает автор |
|---|---|---|
| Только сборка на GitHub | `publish: false`, без блока `secrets` | Скачивает артефакт и публикует его у себя |
| Публикация из Actions | `STEAM_USERNAME` и `STEAM_PASSWORD` | Подтверждает входы в приложении Steam |
| Автоматический вход | Те же два секрета и `STEAM_SHARED_SECRET` | Запускает workflow без подтверждений на телефоне |

**Для основного аккаунта безопаснее оставить данные Steam на своём компьютере.** Укажите `publish: false` в разделе `with` вызова workflow и уберите блок `secrets`. Задача публикации будет пропущена. В разделе **Actions → запуск → Artifacts** скачайте и распакуйте `escu-…`. Внутри лежат папка `build/<project_name>/`, превью и `item.json`. Для ручной публикации через штатный ES_Content_Uploader выберите папку `build/` с папкой мода внутри, а превью укажите отдельно. Проверьте ID существующего предмета и теги в редакторе. Загрузчик сам формирует историю при отправке.

Для публикации из Actions откройте **Settings → Secrets and variables → Actions → Repository secrets** и добавьте `STEAM_USERNAME` (логин владельца предмета) и `STEAM_PASSWORD` (пароль). При запуске откройте задачу `publish-escu` и [мобильное приложение Steam](https://help.steampowered.com/en/faqs/view/7EFD-3CAE-64D3-1C31). SteamKit2 и SteamCMD входят отдельно, поэтому возможны два последовательных запроса. Подтверждайте только ожидаемые входы, сверив устройство и место входа. На вход SteamKit2 отведено две минуты. Ввод кодов из почты и одноразовых кодов через параметры Actions не поддерживается.

Подтверждение на телефоне разрешает вход в аккаунт. У сессии нет ограничения на один мод. Исполняемый на GitHub код получает пароль. Не передавайте `STEAM_SHARED_SECRET` для основного аккаунта. Этот секрет позволяет генерировать коды Steam Guard. Если он уже настроен, удалите его из блока `secrets` и используйте явный список секретов вместо `secrets: inherit`. Для публикации закрепите [проверенный SHA коммита](https://docs.github.com/en/actions/reference/security/secure-use) вместо `@main` и ограничьте доступ к изменениям workflow.

2. Создание конфига деплоя

В любом удобном месте внутри репозитория необходимо создать файл формата `.yml` со следующим содержимым:
```yaml
appid: "331470"                    # ID игры в Steam - для "Бесконечного лета" это 331470
publishedfileid: "null"            # ID мода - null или ID опубликованного предмета
visibility: "2"                    # Видимость - 0: публичный, 1: для друзей, 2: для себя
title: "Мой мод!"                  # Название предмета
changenote: "Добавили новый текст" # Описание изменений
previewfile: "deploy/avatar.png"   # Аватар предмета
project_name: "project"            # Название мода
without_sources: false             # Загрузить без исходников (*.rpy исключаются, остаются только *.rpyc)
heroes:                            # Теги "Герои" из встроенного загрузчика ЕЛ
  - "Лена"
  - "Славя"
  - "Ульяна"
  - "Мику"
  - "Семён"
  - "Маша"
  - "Пионер"
  - "Новый персонаж"
genres:                            # Теги "Жанры"
  - "Фантастика"
  - "Романтика"
  - "Драма"
  - "Приключения"
mod_type:                          # Теги "Тип мода"
  - "С выборами"
tags: []                           # Дополнительные произвольные теги
exclusions:                        # Файлы, которые НЕ БУДУТ загружены в мастерскую
  - ".git"
  - ".github"
  - ".gitattributes"
  - ".vscode"
  - "scripts"
  - "steamcmd"
  - "build"
  - "README.md"
  - "deploy"

```

3. Настройка параметров
* `appid`: ID игры в Steam, предмет для которой будет загружен. Для "Бесконечного лета" нужно установить **331470**
* `publishedfileid`: ID предмета в мастерской. При первой загрузке нужно указать значение `null` для создания нового предмета. При обновлении мода, значение поля нужно поменять на ID созданного предмета, например `3418334944`
* `visibility`: видимость предмета в мастерской.
  * **0**: для всех
  * **1**: только друзьям
  * **2**: для себя
* `title`: название предмета в мастерской
* `changenote`: запасное описание обновления. В первую очередь берётся первый блок `CHANGELOG.md` с числовым заголовком вида `## 1.2.0`, включая заголовок. Если подходящей записи нет, используется `changenote`, а при отсутствии обоих источников описание остаётся пустым.
* `previewfile` задаёт путь к изображению предмета размером до 1 МиБ. Если путь пропущен, скрипт ищет в корне репозитория `preview.jpg`, `preview.jpeg`, `preview.png`, `preview.webp` или `preview.gif` в этом порядке. Превью можно добавить в `exclusions`, чтобы его копия не попала в папку мода.
* `project_name`: название мода, будет использоваться для формирования пути, куда копируются файлы репозитория для проверки. Например, если мод лежит по пути `Everlasting Summer/game/MyMod`, то в качестве значения параметра `project_name` нужно указать `MyMod`
* `without_sources: true` исключает из пакета сценарии `*.rpy`. Если для какого-либо сценария после применения исключений нет парного `*.rpyc`, сборка остановится. По умолчанию исходники сохраняются.
* `heroes`, `genres`, `mod_type` и `tags` задают полный набор тегов предмета. Скрипт объединяет списки и убирает дубликаты. Если при обновлении пропустить все четыре ключа, сохраняются текущие теги. Чтобы снять все обычные теги, оставьте только `tags: []`.

  Русские названия тегов из редактора конвертируются в формат Steam. Например, «Лена» становится `Lena`. Неизвестные теги передаются как есть.

  Полный список поддерживаемых значений (как в редакторе тегов / как уходит в Steam):

  **Герои:** `Алиса` → `Alisa`, `Лена` → `Lena`, `Славя` → `Slavya`, `Ульяна` → `Ulyana`, `Юля` → `Yulya`, `Мику` → `Miku`, `Женя` → `Zhenya`, `Ольга Дмитриевна` → `Olga Dmitrievna`, `Семён` → `Semyon`, `Электроник` → `Electronik`, `Шурик` → `Shurik`, `Маша` → `Masha`, `Виола` → `Viola`, `Пионер` → `Pioneer`, `Новый персонаж` → `New character`.

  **Жанры:** `Фантастика` → `Sci-fi`, `Мистика` → `Mystic`, `Повседневность` → `Slice of life`, `Романтика` → `Romance`, `Комедия` → `Comedy`, `Детектив` → `Mystery`, `Драма` → `Drama`, `Экшн` → `Action`, `Хоррор` → `Horror`, `Трэш` → `Trash`, `Приключения` → `Adventure`, `Триллер` → `Thriller`.

  **Тип мода:** `Линейный` → `Linear`, `С выборами` → `Variative`, `Технический` → `Technical`.

  Порядок тегов и их позиции в битовых масках сверены с `TagDialog` из поставляемой с игрой Linux-версии ES_Content_Uploader 2.2.0. Запятые и переводы строк внутри тегов недопустимы.
* `previous_tags` пригодится для локальной проверки приватного предмета без входа в Steam, например `previous_tags: ["Лена", "Драма"]`. При реальной публикации используется состояние предмета в Steam.
* `exclusions`: список правил исключения rsync. Каждый элемент передаётся отдельно, в том числе пути с пробелами. Папки `.git`, `game_files` и `build` в корне исключаются автоматически.

Для ЕЛ в корне пакета рядом с папкой `<project_name>/` создаётся файл `.tagsHistory`. Старая копия из корня репозитория исключается. Готовые `.rpyc` без исходников сохраняются благодаря [параметру компиляции Ren’Py](https://www.renpy.org/doc/html/cli.html#compile). Превью и README читаются из репозитория мода, даже если они исключены из пакета.

4. Создание файла вызова workflow

В корне репозитория по пути `.github/workflows/` необходимо создать файл, например `deploy.yml` со следующим содержимым:
```yml
name: Deploy to Steam Workshop

on:
  workflow_dispatch:

jobs:
  deploy:
    uses: somepoi/es_mod_workflow/.github/workflows/deploy_to_steam.yml@main
    with:
      steam_config_path: "deploy/config.yml"
      lint_workflow_file: "lint.yml"
      branch: "main"
      check_lint_status: true
      lint_scope: "revision"
    secrets:
      STEAM_USERNAME: "${{ secrets.STEAM_USERNAME }}"
      STEAM_PASSWORD: "${{ secrets.STEAM_PASSWORD }}"
```

5. Проверка перед публикацией

* При `check_lint_status: true` (по умолчанию) токену нужны права `actions: read` и `contents: read`. Укажите в `lint_workflow_file` имя файла в репозитории мода, например `lint.yml`.
* По умолчанию `lint_scope: revision` ищет запуск в ветке `branch` для коммита, который публикуется. В нём должна быть ровно одна успешно завершившаяся задача `basic-lint`. Поддерживаются составные имена, например `lint / basic-lint`. Если проверка ещё идёт, запустите деплой после её завершения.
* Для прежнего поведения используйте `lint_scope: branch`. Тогда учитывается последний запуск ветки, даже если у релиза другой коммит. Если Basic Lint не используется, укажите `check_lint_status: false`.

6. Деплой

Для деплоя необходимо перейти в раздел `Actions` репозитория, слева будет список workflow. Необходимо выбрать то название, которое было указано в `.yml` файле

![image](https://github.com/user-attachments/assets/5e699ded-e8b6-4caa-9e21-18896ea0dd9f)

В правой части экрана можно будет увидеть кнопку `Run workflow`, на которую необходимо кликнуть

![image](https://github.com/user-attachments/assets/acb12306-9e40-4c12-b5a9-b045a7062116)


### ES_Content_Uploader

Совместимость с ESCU включена при каждой отправке. Если вы перешли с версии, где был параметр `publisher`, удалите его из `with`. У аккаунта должен быть доступ к игре и право изменять предмет. Для входа из Actions требуется мобильный Steam Guard.

GitHub выделяет две временные машины. Одна компилирует мод без секретов Steam. Вторая получает готовый пакет и публикует его. Вход в Steam выполняется только на шаге публикации. Используйте доверенные ветки и закрепите проверенную ревизию вызываемого workflow. Артефакт с папкой мода, превью и описанием доступен читателям репозитория в течение суток. Учитывайте это и для приватных предметов, особенно при `without_sources: false`.

**Как проходит публикация**

1. [SteamKit2](https://github.com/SteamRE/SteamKit) входит в Steam и при обновлении читает теги и служебные поля предмета. По ним скрипт формирует `.tagsHistory` в корне пакета рядом с `<project_name>/`. Файл содержит две строки UTF-8 с разделителем CRLF без перевода строки в конце. При смене тегов в описание изменений добавляется блок BBCode с прежним и новым наборами на английском.
2. [SteamCMD](https://partner.steamgames.com/doc/features/workshop/implementation?language=english#SteamCmd) отправляет файлы, превью, основной текст и описание изменений. Новый предмет сначала создаётся приватным. Сохраните напечатанный `publishedfileid` в конфиге до повторного запуска, в том числе при ошибке на следующих шагах. Повтор с `null` может создать дубликат.
3. Через [запрос обновления предмета Steam](https://github.com/SteamDatabase/Protobufs/blob/master/steam/steammessages_clientserver_ucm.proto) обновляются обычные теги и семь полей ESCU. Предыдущий выбор хранится в `PrevCharactersTags`, `PrevGenresTags`, `PrevModTypesTags`, `PrevLikesDislikesTags` и `PrevModerationTags`. Если теги не менялись, сохраняется прежний выбор из масок. Также обновляются время в секундах Unix (`LastTagsTimestampUpdated`) и язык (`SingleLanguage`). Если единый язык не задан, поле `SingleLanguage` удаляется. Переводы обновляются отдельно.
4. Workflow повторно читает теги и семь полей из Steam. Если они не совпали с ожидаемыми, задача завершается ошибкой. Для нового предмета только после этой проверки устанавливается запрошенная видимость. У существующего предмета файлы к этому моменту уже могут измениться. Автоматического отката нет. Проверьте предмет и при необходимости примите [соглашение Мастерской](https://steamcommunity.com/sharedfiles/workshoplegalagreement).

**Языки в конфиге мода**

Для одноязычного предмета добавьте в `deploy/config.yml` строку `single_language: russian`. Основной текст из `title` и README будет отправлен как базовый (`english`) и для выбранного языка. При обновлении без языковых параметров сохраняется значение `SingleLanguage` из Steam. Чтобы сбросить его, укажите `single_language: ""`.

Для нескольких языков задайте `localizations` вместо `single_language`. Основной текст берётся из `title` и README. Каждый перевод отправляется отдельным обновлением после основной загрузки. Описание перевода пишите сразу в BBCode.

```yaml
localizations:
  russian:
    title: "Мой мод"
    description: "[b]Летняя история[/b]"
```

**Проверка без публикации**

Из корня репозитория мода запустите команды ниже. Понадобятся уже скомпилированная папка мода, `rsync`, `yq` от mikefarah (v4), Python с `md2steam` и .NET SDK 10. Для существующего предмета `--dry-run` анонимно читает теги и служебные поля через SteamKit2. При заданном `previous_tags` проверка работает без входа в Steam, используя только указанные теги. Для нового мода подключение к Steam тоже не требуется.

```bash
tools=/path/to/es_mod_workflow
bundle=$(mktemp -d)
STEAM_CONFIG_PATH=deploy/config.yml python3 "$tools/workshop.py" \
  --source "/path/to/Everlasting Summer/game/MyMod" --output "$bundle"
dotnet build "$tools/steam/Workshop.csproj" -c Release -o "$bundle/publisher"
bash "$tools/deploy_to_steam.sh" "$bundle" "$bundle/publisher/Workshop.dll" --dry-run
cat "$bundle/build/.tagsHistory"
```

В `submit.json` можно проверить теги, служебные поля и описание обновления. Для проверки готового артефакта укажите в `bundle` путь к распакованному каталогу с `item.json` и начните с команды `dotnet build`. Запуск `deploy_to_steam.sh` без `--dry-run` выполняет реальную публикацию и требует SteamCMD, `STEAM_USERNAME` и `STEAM_PASSWORD`. Без `STEAM_SHARED_SECRET` вход подтверждается на телефоне.

## Сборка мобильного порта (workflow *build_mobile.yml*)
Workflow конвертирует мод через [ESTool](ESTool/estool-1.001.py) и сохраняет `<project_name>.zip` как артефакт. Архив можно загрузить на MEGA и Google Drive.

Workflow использует три общих Docker-образа, которые собираются в этом репозитории и публикуются в GitHub Container Registry:
* `ghcr.io/<owner>/es_mod_workflow-estool-converter` (ESTool)
* `ghcr.io/<owner>/es_mod_workflow-megacmd` (MEGAcmd)
* `ghcr.io/<owner>/es_mod_workflow-gdrive` (rclone)

Workflow *build_docker_images.yml* автоматически собирает образы при изменении `*.Dockerfile`, `ESTool/**`, `mobile.py` или `autoinit.py` в основной ветке. Все моды используют одни и те же образы. Конкретный мод выбирается параметром `project_name`.

### Добавление workflow *build_mobile.yml* к себе в репозиторий
1. (Опционально) Создание секретов для MEGA

В настройках репозитория - `Settings -> Secrets and variables -> Actions -> Repository secrets` добавить:
* `MEGA_USERNAME`: логин аккаунта MEGA
* `MEGA_PASSWORD`: пароль
* `MEGA_FOLDER`: путь к папке на MEGA, в которую загружать архив (например `/mods/pioneriada`)

Для загрузки на Google Drive добавьте `GDRIVE_SERVICE_ACCOUNT_JSON` (полное содержимое JSON-ключа сервисного аккаунта) и `GDRIVE_FOLDER_ID` (ID папки с правами записи). Вставьте JSON как есть, без base64. Предоставьте сервисному аккаунту доступ на запись к папке Drive. Храните ключ только в GitHub Actions Secrets, не добавляйте его в репозиторий.

2. Создание файла вызова workflow

В корне репозитория мода создаём `.github/workflows/build_mobile.yml`:
```yml
name: Build Mobile Port

on:
  workflow_dispatch:
    inputs:
      upload_to_mega:
        description: "Загрузить архив на MEGA"
        required: false
        type: boolean
        default: false
  release:
    types: [published]

jobs:
  build:
    uses: somepoi/es_mod_workflow/.github/workflows/build_mobile.yml@main
    with:
      project_name: "pioneriada"                                          # ОБЯЗАТЕЛЬНО: название мода
      upload_to_mega: ${{ github.event_name == 'release' || inputs.upload_to_mega }}     # Загружать ли на MEGA
      upload_to_gdrive: false
      image_owner: "somepoi"                           # GHCR-неймспейс с образами (по умолчанию somepoi)
      image_tag: "latest"                              # Тег образов
    secrets:
      MEGA_USERNAME: ${{ secrets.MEGA_USERNAME }}
      MEGA_PASSWORD: ${{ secrets.MEGA_PASSWORD }}
      MEGA_FOLDER:   ${{ secrets.MEGA_FOLDER }}
      GDRIVE_SERVICE_ACCOUNT_JSON: ${{ secrets.GDRIVE_SERVICE_ACCOUNT_JSON }}
      GDRIVE_FOLDER_ID: ${{ secrets.GDRIVE_FOLDER_ID }}
```

Секрет `GDRIVE_SERVICE_ACCOUNT_JSON` должен содержать обычный JSON целиком, включая фигурные скобки и переносы строк. Workflow проверяет JSON и временно сохраняет его в каталоге runner с ограниченными правами доступа. Base64-кодировать ключ не нужно.

Для более защищённого подключения Google Cloud поддерживает Workload Identity Federation (OIDC): GitHub Actions получает краткоживущие учётные данные, поэтому постоянный JSON-ключ не хранится в GitHub Secrets. Это требует отдельной настройки Workload Identity Pool/Provider и IAM в Google Cloud, а также настройки reusable workflow на получение OIDC-токена. Текущий workflow пока принимает сервисный аккаунт JSON и OIDC не настраивает.

3. Параметры workflow

| Параметр | Тип | Обязательный | Назначение |
| --- | --- | --- | --- |
| `project_name` | string | да | Имя папки мода и ZIP. |
| `upload_to_mega` | bool | нет (default `false`) | Загрузить ZIP на MEGA. |
| `upload_to_gdrive` | bool | нет (default `false`) | Загрузить ZIP на Google Drive. |
| `install_autoinit` | bool | нет (default `false`) | `false` определяет зависимость по коду мода или файлу `.autoinit-version`. `true` включает autoinit в любом случае. Встроенная версия имеет приоритет. |
| `image_owner` | string | нет (default `somepoi`) | Владелец GHCR-неймспейса. Поменяйте, если форкнули es_mod_workflow и публикуете образы под своим аккаунтом. |
| `image_tag` | string | нет (default `latest`) | Тег образов. Нужен конвертер с изоляцией autoinit. |
| `artifact_retention_days` | number | нет (default `7`) | Сколько дней хранить артефакт с архивом. |

4. Доступ к образам GHCR

Пакеты `somepoi/es_mod_workflow-estool-converter`, `somepoi/es_mod_workflow-megacmd` и `somepoi/es_mod_workflow-gdrive` публичные. Их можно использовать без отдельного GHCR и без настройки доступа в репозитории мода: GitHub Actions скачивает образы анонимно.

Чтобы проверить или изменить настройки позднее, откройте страницу нужного пакета в Packages у владельца `somepoi`, затем **Package settings**. Видимость меняется через **Change visibility**. GitHub не позволяет снова сделать пакет приватным после публикации. Перед публикацией новых образов проверьте, что в них нет секретов или приватных данных.

### Локальный запуск конвертации

Для первого запуска после обновления дождитесь сборки образов в GHCR и обновите их через `docker compose pull`. Либо соберите локально из корня этого репозитория командой `docker compose -f docker-compose.build.yml build`.

Из папки **мода** выполните одну из команд ниже. Параметр `--project-directory` задаёт каталог мода для относительных путей Compose.

```bash
export PROJECT_NAME=mymod
export COMPOSE_FILE=/path/to/es_mod_workflow/docker-compose.yml
docker compose --project-directory . up converter
docker compose --project-directory . --profile archive up
docker compose --project-directory . --profile upload-mega --profile upload-gdrive up
```

Конвертер заменяет `output/mymod/` свежей копией. Профиль `archive` и оба профиля загрузки используют один архив `output/mymod.zip`. Для MEGA задайте `MEGA_USERNAME`, `MEGA_PASSWORD` и при необходимости `MEGA_FOLDER`. Для Google Drive задайте `GDRIVE_FOLDER_ID` и `GDRIVE_SERVICE_ACCOUNT_FILE` с абсолютным путём к ключу **вне каталога мода**, например `/secure/drive.json`. Для одной конвертации или упаковки эти переменные не нужны.

Если раньше использовали `./sa.json`, перенесите файл за пределы проекта и проверьте состав старых архивов перед распространением.

### Шаблон конфига ESTool

Настройки конвертации заданы в [ESTool/config.template.py](ESTool/config.template.py). Конвертер подставляет имя проекта и имя временной папки Android. Для индивидуальных настроек можно примонтировать готовый `config.py` в `/app/ESTool/config.py:ro`. Сохраните пути к исходной и итоговой папкам из шаблона.

# Важные особенности
1. Описание предмета, который будет загружен, берется из файла README.md в корне репозитория и конвертируется в Steam-формат с использованием библиотеки [`md2steam`](https://pypi.org/project/md2steam/1.0.1/)
2. Если workflow *deploy_to_steam* используется отдельно от *lint_es_mod*, то важно в `deploy.yml` указать значение переменной `check_lint_status` равной `false`

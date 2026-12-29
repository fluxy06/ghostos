<p align="center">
  <img src="docs/assets/ghostos-banner.svg" alt="GhostOS — Independent Systems Research" width="100%">
</p>

<h1 align="center">GhostOS</h1>
<p align="center"><strong>Независимая операционная система нового поколения</strong></p>
<p align="center">
  Rust · x86-64 · Microkernel design · Local AI
</p>
<p align="center">
  <a href="docs/ROADMAP.md">Roadmap</a> ·
  <a href="docs/CONTRACT.md">Architecture</a> ·
  <a href="#reproduce-locally">Reproduce</a> ·
  <a href="THIRD_PARTY.yml">Dependencies</a>
</p>

> [!NOTE]
> **Private R&D · Early development.** Собственное ядро уже загружается в изолированной QEMU. Проект не является готовой ОС, установочным выпуском или открытым исходным кодом.

## Концепция

GhostOS — исследовательский проект независимой настольной ОС с оригинальным ядром на Rust без стандартной библиотеки. Цель — объединить предсказуемое управление ресурсами, простую пользовательскую среду и системную изоляцию, заложив основу для безопасной работы локального ИИ.

| Принцип | Направление развития |
| :--- | :--- |
| **Performance** | Экономное управление памятью, процессором и энергопотреблением. |
| **Experience** | Интуитивный интерфейс, терминал и постепенное развитие совместимости приложений и устройств. |
| **Security** | Минимальное доверенное ядро, отдельные адресные пространства и полномочия на уровне объектов. |
| **Intelligence** | Общая среда локальных моделей вне ядра, ограниченные ресурсы и явные разрешения. |

> Это направления разработки, а не функции, уже реализованные в текущем ядре.

## Проверенный результат M0

**29 декабря 2026 · эталонная сборка [`ef536d8`](https://github.com/fluxy06/ghostos/commit/ef536d8a541ee3c62e6eba4daafcd6e589d319f5)**

| Проверка | Результат |
| :--- | :--- |
| Основная серия | **20/20** холодных запусков |
| Независимая серия | **20/20** после чистой сборки на том же ПК |
| Медиана до метки ядра | 2,858 с / 2,787 с |
| Воспроизводимость | ELF и ISO побайтно совпали |
| Контроль без носителя | 0 загрузок GhostOS; прошивка работала |
| Негативные проверки | Все 7 сценариев отклонены по ожидаемым причинам в каждой серии |
| HOST-тесты | 97 на Windows и те же 97 в WSL2 |

Время измеряется от запуска QEMU до полной контрольной метки, не до рабочего стола. Проверки выполнены на одном физическом ПК. Виртуальная машина не имеет сети, общих папок, проброса устройств и доступа к физическим накопителям. WSL2 служит исключительно средой разработки.

Формальная приёмка M0 и разрешение на распространение не следуют из технического результата. Десять обязательных компонентов в реестре имеют статус `verified`, а не `approved`.

## Архитектура

Текущий путь загрузки:

```text
UEFI / OVMF
    │
    ▼
Limine ──→ ELF x86-64
    │
    ▼
GhostOS kernel (Rust / no_std)
    ├── Initial stack and CPU checks
    ├── Boot protocol and memory map validation
    └── COM1 → BOOT_OK <commit> <build_id>
```

Следующий этап развивает управление физической и виртуальной памятью, изоляцию пользовательских процессов и ограниченный IPC. AI Runtime проектируется как пользовательский сервис, а не часть ядра; доступ к данным и системным действиям не выдаётся модели автоматически.

## Roadmap

| Этап | Область | Состояние |
| :--- | :--- | :--- |
| **M0** | Загрузка ядра и воспроизводимые испытания | Технические проверки пройдены; формальная приёмка отдельно |
| **M1** | Физические страницы, виртуальная память, процессы, IPC | Переход разрешён 29.12.2026 |
| Далее | Виртуальные устройства, файловая система, терминал и графика | План |
| Далее | Среда приложений и локальный ИИ | План |

Подробные критерии: [план разработки](docs/ROADMAP.md) · [протокол M0](docs/api/m0-boot.md) · [проект IPC M1](docs/api/m1-ipc.md).

## Карта проекта

| Раздел | Назначение |
| :--- | :--- |
| [`kernel/`](kernel) | Вход в ядро, обработка данных Limine и проверка карты памяти |
| [`boot/`](boot) | Конфигурация загрузчика |
| [`tools/`](tools) | Сборка, проверки и контроль происхождения компонентов |
| [`host/test/`](host/test) | Независимое наблюдение за QEMU и проверка результатов |
| [`docs/adr/`](docs/adr) | Архитектурные решения |
| [`docs/CONTRACT.md`](docs/CONTRACT.md) | Архитектура, границы ответственности и правила приёмки |
| [`THIRD_PARTY.yml`](THIRD_PARTY.yml) | Реестр сторонних компонентов |
| [`GLOSSARY.md`](GLOSSARY.md) | Терминология проекта |

## Reproduce locally

The canonical checkout is C:\dev\ghostos (main). All tasks share the local root e7c6f6e. The companion worktrees in C:\dev\ghostos-wt are historical branches, not required inputs. Do not remove or reset them. Results, tool staging and the recovery note live outside Git in C:\dev\ghostos-m0.

Use a normal Ubuntu-24.04 WSL2 user with the exact staged installation. These commands do not install dependencies. Choose a new output directory each time. The checkout must be clean; build from the exact tested commit to compare hashes.

```bash
set -eu
py=/home/ivan/.local/opt/ghostos-m0/ubuntu-20261228/usr/bin/python3.12
repo=/mnt/c/dev/ghostos
out=/mnt/c/dev/ghostos-m0/runs/my-new-run
"$py" -I -B "$repo/tools/verify_host.py"
"$py" -I -B "$repo/tools/verify_m0.py"
"$py" -I -B "$repo/tools/build_m0.py" --out "$out/normal"
"$py" -I -B "$repo/host/test/guest_run.py" --manifest "$out/normal/build.json" --out "$out/first"
"$py" -I -B "$repo/host/test/guest_run.py" --manifest "$out/normal/build.json" --out "$out/cold20" --trials 20
"$py" -I -B "$repo/host/test/guest_run.py" --manifest "$out/normal/build.json" --out "$out/no-media" --no-media --timeout 12
```

For the negative matrix, supply a genuine previous normal build from an ancestor commit with the same tool lock. This is separate from the no-media control. Run after building the checkout's HEAD.

```bash
previous=/mnt/c/dev/ghostos-m0/runs/7698d11/normal
"$py" -I -B "$repo/tools/negative_m0.py" --current "$out/normal" --previous "$previous" --out "$out/negative"
```

- HOST tests use synthetic data. Preflight uses a paused QMP process. Neither counts as a boot.
- The builder reads Git blobs, uses a fresh offline Cargo target, checks ELF segments and reads back the ISO. Build ID covers the source commit plus 13 fields. SHA-256 of finished binaries is reported separately.
- A series stops on the first failure. Never retry into the same series. Inspect raw serial, stderr and trial.json in each attempt. A correct no-media control reports control_ok, zero boot successes and no kernel marker.
- The guest trusts the pinned loader's mappings. No IDT, memory allocator, userspace or persistent storage yet. Synthetic host policy and resource models do not implement guest functionality.
- The separate owner review command is `"$py" -I -B "$repo/tools/check_inventory.py" --gate m0`. Exit 1 means unapproved records; exit 2 means invalid input. Neither tool verification nor a guest boot grants formal acceptance. No external upload or release.

## Private research

Исходный код и документация предназначены для внутренней разработки. Доступ к репозиторию не означает разрешение на распространение сторонних компонентов. Образы, журналы и сторонние пакеты хранятся отдельно.

<p align="center"><sub>GHOSTOS · INDEPENDENT SYSTEMS RESEARCH</sub></p>

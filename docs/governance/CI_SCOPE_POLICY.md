# PR CI: выбор проверок по области изменений

**Статус:** обязательная политика Stage 1.

## Принцип

Каждый PR сначала проходит классификацию изменённых путей. CI запускает все проверки, относящиеся к затронутым компонентам, и не запускает сборки независимых компонентов.

Это не снижение требований к качеству: для каждого затронутого компонента его сборка, тесты, контракты и проверки безопасности остаются блокирующими.

## Матрица маршрутизации

| Изменения | Обязательные проверки |
|---|---|
| Только Markdown, `AGENTS.md`, `docs/governance/**` | Проверка diff/whitespace; без сборок приложений |
| `docs/architecture/**` | Проверка архитектурных контрактов; без сборок приложений |
| `docs/design/tokens.json` | Структура design tokens и WCAG; без сборок приложений |
| `docs/design/**` (прочие файлы) | Проверки design и provenance; без сборок приложений |
| `docs/dependencies/**` | Проверка dependency/asset provenance; без сборок приложений |
| `apps/android/**`, Android Gradle toolchain | JVM-only `:app:testDebugUnitTest`, Android APK/AndroidTest APK assembly и проверка dependency fingerprints; без запуска эмулятора |
| `apps/mother-core/**` | Core Lite dependencies, unit tests и wheel |
| `apps/mother-desktop/**` | Desktop tests, frontend build, Tauri compile и Rust unit tests |
| `contracts/**`, `schemas/**`, `api/**` | Все затронутые клиенты и проверки совместимости |
| Python test harness / bot code | Соответствующие Python tests |
| `scripts/verify_dependency_fingerprints.py` | Android и Desktop |
| `scripts/run_unit_tests.py` | Core Lite и Python tests |
| `.github/workflows/**` | Полный Fast CI matrix |
| Неизвестный или не классифицированный путь | Полный Fast CI matrix (fail closed) |

## Гарантии

1. Классификатор `scripts/classify_ci_scope.py` сравнивает точные base/head SHA PR.
2. Пустой diff, ошибка классификации и неизвестный путь выбирают полный набор проверок, а не пропускают их.
3. `required-ci` зависит от успешной классификации, policy checks и Fast CI. Пропуск отдельного компонента допустим только при успешной классификации. Сам reusable-job Fast CI может иметь статус `skipped` лишь когда все три выхода компонентов (`run_android`, `run_core_lite`, `run_desktop`) равны `false`; если выбран хотя бы один компонент, пропущенный Fast CI завершает gate ошибкой.
4. `full-ci` label принудительно запускает Full CI для всех платформ независимо от классификации, в том числе если Fast CI корректно пропущен для PR без затронутых приложений.
5. Ручной запуск Fast CI по умолчанию включает Android, Core Lite и Desktop.
6. Push в `main` и ручной Full CI сохраняют полный контрольный прогон.
7. Изменение правил маршрутизации само запускает полный Fast CI matrix, поскольку workflow-файлы находятся в fail-closed области. `required-ci` сначала получает текущий workflow run напрямую по ID, затем объединяет его с историей запусков; это исключает сбой быстрых документационных PR из-за задержки появления текущего run в paginated Actions API.
8. GitHub Actions только исполняет проверки, инициированные GLAFIRA. Боты не запускают и не оценивают тесты.

## Владелец процесса

Только GLAFIRA определяет нужный набор проверок, отслеживает результаты, читает логи, принимает решение о повторном запуске и готовности PR к слиянию.

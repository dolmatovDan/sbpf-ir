# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Что это

Лифтер байткода смарт-контрактов Solana (sBPF, `.so`-ELF) в собственный IR. Первая часть символьной машины для Solana: здесь только перевод байткода в IR, без модели памяти, солвера и поиска уязвимостей. IR (JSON с версией формата) — контракт с символьной машиной, которая живёт в отдельном проекте на Kotlin, поэтому изменения формата IR ломают потребителя. План работ и статус — чек-лист в `README.md`; формат и семантика IR — `docs/ir.md` (символьная машина строится на usvm, IR подогнан под её `UInterpreter`/`ApplicationGraph`). Готовы загрузка, CFG, типы IR, лифтер, печать, CLI и конкретный раннер (`sbpf-lift run`, формат — `docs/runner.md`): эталонное исполнение контракта на заданной инструкции, с которым будут сравнивать символьную машину. Следующий этап — конкретный интерпретатор IR и дифференциальные тесты против `solana-sbpf`.

Конвейер: `.so` → загрузка ELF, релокации, верификация (`solana-sbpf`) → CFG (`cfg.rs`, свой: `static_analysis::Analysis` в v3 не видит функций, а у первого блока функции теряет ребро в следующий блок) → лифтер → IR. Загрузку и декодирование намеренно не переписываем: `solana-sbpf` — тот же код, что исполняет контракты в сети, анализатор должен видеть программу так же, как валидатор.

Лифтер обязан делать явными все неявные особенности sBPF: расширение результата 32-битных операций (знаком у `add32`/`sub32`/`mul32`, нулями у остальных — так в v0/v3, несмотря на название флага `explicit_sign_extension_of_results`), двухслотовый `lddw`, деление на ноль, знаковые/беззнаковые сравнения, различия версий sBPF. Поддерживаются только v0 (все контракты в мейннете) и v3 (новые деплои), v1/v2/v4 отклоняются при загрузке. Справочник по семантике инструкций — `bn-ebpf-solana` (ссылки в README).

## Структура

- Cargo-воркспейс (edition 2024, Rust 1.99.0 закреплён в `rust-toolchain.toml`).
  - `crates/sbpf-lift` — библиотека. Реэкспортирует `solana_sbpf`.
    - `load.rs` — `Program::load`: проверка ELF и версии, `Executable::from_elf`, `RequisiteVerifier`.
    - `syscalls.rs` — список syscall'ов (agave v4.3.0) и загрузчик, в котором они зарегистрированы.
    - `cfg.rs` — `Cfg`: функции, блоки, переходы, цели вызовов, пометка `noreturn`.
    - `dot.rs` — экспорт CFG в Graphviz DOT.
    - `ir.rs` (+ `ir/json.rs`) — типы IR, `Expr::ty()`, `Module::validate()`; JSON вручную только для `Expr`, остальное — serde derive.
    - `lift.rs` — `lift(&Program, &Cfg) -> ir::Module`: перевод инструкций по таблицам `docs/ir.md`.
    - `print.rs` — `write_ir`: текстовая запись IR как в примере из `docs/ir.md`.
  - `crates/sbpf-run` — раннер: `run`/`run_file` исполняют пример (`example.rs`: `Example` → `Outcome`) через Mollusk 0.16.1 (agave 4.3).
  - `crates/sbpf-lift-cli` — CLI, бинарь называется `sbpf-lift`.
- `solana-sbpf` закреплён точно (`=0.23.0`, `default-features = false`) в `[workspace.dependencies]`: та же версия, что в agave 4.3.0, Mollusk и LiteSVM. Менять только вместе с версией agave (и `mollusk-svm`). Не обновлять и не включать фичи без явной причины. Фичу `jit` включает agave через Mollusk, и при сборке воркспейса она объединяется и для `sbpf-lift`; лифтер JIT не вызывает.
- `tests/examples/<контракт>/*.json` — примеры для раннера, генерирует `tests/examples/gen.py`. Пример на `.v0.so` тесты исполняют и на `.v3.so`; пример на `.v3.so` — программа только под v3 (`asm/jmp32`), исполняется только под v3. Примеры asm-программ для символьной машины — в трёх каталогах: `asm/` (без аккаунтов, все успешные), `asm-accounts/` (аккаунты во входе: чтение раскладки, запись и по примеру на каждое правило runtime: запись в чужие или read-only данные падает в VM, lamports и рента проверяются после `exit`) и `asm-errors/` (ненулевой `r0`, ошибки доступа к памяти и записи в `data_len` и `owner`, которые runtime отвергает после `exit`). Новые каталоги отдельно, чтобы дифференциальные тесты `sbpf-symex`, сканирующие `asm/`, не ломались до поддержки аккаунтов в машине.
- `tests/programs/` — **отдельный** Cargo-воркспейс (исключён из основного): Rust-контракты собираются только через `cargo build-sbf`, не обычным `cargo build`.
  - `native-basic`, `native-cpi`, `anchor-basic` — исходники тестовых контрактов; собранные `.so` лежат в git в `bin/<имя>.<v0|v3>.so`.
  - `asm/<имя>.s` — программы на ассемблере sBPF для символьной машины: регистры, арифметика, переходы и память (`memory`), без вызовов; одна функция, регистр читается только там, где он записан на всех путях от входа (r1, r2, r10 записывает VM), на каждом `exit` записаны r1–r9 (проверяет `asm_programs_shape`). Раннер не отдаёт память, поэтому каждая запись в `memory.s`, `accounts-write.s` и `errors.s` читается обратно в регистр до `exit` (аккаунты раннер отдаёт в `accounts`). `accounts-read` и `accounts-write` читают и пишут поля аккаунтов по константным смещениям от `r1` (раскладка — в комментарии программы), `errors` выбирает ошибку первым байтом `instruction_data`. Программа с переходами (`jump`, `loop`, `errors`, `jmp32` только под v3) должна содержать `branch`, `ja` и провал в блок, без переходов — один блок. `build.sh` собирает их как `asm-<имя>` через clang и ld.lld из platform-tools, линкер-скрипт берётся из target-spec rustc. Мнемоник `le*` и `jset` в ассемблере LLVM нет — они записаны байтами. Константы `lddw`, совпадающие с адресом кода (`text_vaddr + 8·pc`, например `0x100000000` в v3), попадут в `address_taken`, а у asm-программ его быть не должно (`address_taken_follow_terminators`).
  - `mainnet/` — реальные контракты (p-token, ATA, Marinade), все sBPF v0; хеши в `MANIFEST.md`.

## Неочевидные решения

- Неизвестный syscall — предупреждение (`Cfg::unknown_syscalls`), не ошибка. В v3 валидатор его не проверяет (`RequisiteVerifier`). В v0 при деплое его отсекает загрузчик (`reject_broken_elfs`), но у нас эта проверка выключена, чтобы анализировать программы, задеплоенные раньше, и syscall'ы, которых нет в нашем списке.
- `CallTarget::Invalid` — вызов, на котором интерпретатор падает (в v3 `src` не 0/1, либо цель не начало инструкции); у блока нет преемников.
- `Block::noreturn` — эвристика (из функции не достижим `exit`, либо `abort`/`sol_panic_`). Ребро возврата при этом **не удаляется**: границы функций приблизительны, а удалённое ребро означало бы потерю путей.
- Входы функций: точка входа, символы, цели `call` и `Cfg::address_taken` — адреса кода из констант `lddw` и выровненных 8-байтных слов ro-региона вне кода. Без последнего цели `callx` в stripped-программах оказывались внутри чужих функций. Функция без символа, чей адрес вычисляется иначе, всё ещё попадает внутрь предыдущей.
- Лифтер не дублирует CFG: блоки, `noreturn` и цели вызовов берёт из `Cfg`. `next` у вызова — pc следующей инструкции, даже если там начинается другая функция (в CFG такого ребра нет). Если управление может провалиться за конец кода, в последнюю функцию добавляется синтетический блок `start = число слотов` с `trap ExecutionOverrun`.
- Изменение `docs/ir.md` — изменение контракта с Kotlin и согласуется с научным руководителем; найденное расхождение с `solana-sbpf` не исправлять молча.
- Раннер повторяет валидатор, а не умолчания Mollusk: лимит CU 200 000, нарушение ренты — `failure` (`InsufficientFundsForRent`) с исходными аккаунтами, а не паника Mollusk. Трассировку регистров Mollusk включает только в конструкторе `new_debuggable`, который ищет ELF по имени — ему передаётся абсолютный путь без `.so`. Набор фич — `all_enabled`, не мейннет.
- `docs/runner.md`, как и `docs/ir.md`, — контракт с Kotlin.
- Загрузчик лифтера (`syscalls.rs`, `loader`) повторяет `Config` agave там, где это меняет видимую программе картину: `optimize_rodata: false` (в v0 `ro_region` начинается с `0x1_0000_0000`, нули везде, кроме ro-секций (`.text`, `.rodata`, `.data.rel.ro`, `.eh_frame`) по их адресам ELF, как у валидатора; с умолчанием `solana-sbpf` регион начинался бы с первой секции).

## Команды

```sh
cargo build
cargo test                                        # все тесты
cargo test -p sbpf-lift --test load_smoke         # один тестовый файл
cargo test -p sbpf-lift mainnet_programs_load     # один тест
cargo clippy --all-targets
cargo fmt
cargo run -p sbpf-lift-cli -- cfg <file.so>       # функции, блоки, переходы
cargo run -p sbpf-lift-cli -- cfg <file.so> --dot # то же в Graphviz DOT
cargo run -p sbpf-lift-cli -- cfg <file.so> -f entrypoint --dot | dot -Tsvg > f.svg  # одна функция (имя или pc)
cargo run -p sbpf-lift-cli -- lift <file.so> [--pretty] [-o ir.json]   # IR в JSON
cargo run -p sbpf-lift-cli -- ir <file.so> [-f F]                      # IR текстом
cargo run -p sbpf-lift-cli -- run <example.json> [--registers] [--trace]          # исполнить пример через Mollusk
cargo test -p sbpf-run                            # тесты раннера
python3 tests/examples/gen.py                     # пересоздать примеры

tests/programs/build.sh [программа ...]           # пересобрать тестовые контракты под v0 и v3
tests/programs/mainnet/dump.sh                    # перекачать контракты из мейннета (RPC_URL)
```

Тесты читают `.so` из `tests/programs/{bin,mainnet}` относительно `CARGO_MANIFEST_DIR` (помощники в `crates/sbpf-lift/tests/common/mod.rs`). `load_smoke` ожидает ровно 33 файла в `bin/` ((3 контракта + 13 asm) × v0/v3 + `asm-jmp32` только под v3) — при добавлении тестового контракта обновить этот счётчик и список `PROGRAMS` в `build.sh`. Новая asm-программа — ещё `ASM` в `build.sh` (только под v3 — `ASM_V3`, пример в `gen.py` на `.v3.so`), счётчики в `load_smoke` и `asm_programs_shape`, нижняя граница в `all_examples` (`run.rs`), список в `gen.py` и ожидаемые регистры в тесте `asm` (`crates/sbpf-run/tests/run.rs`); пример, который должен упасть, — имя ошибки в тесте `failing_examples` там же. Новый контракт из мейннета — добавить в `programs.txt` и в `MAINNET` в `tests/common/mod.rs`.

CI (`.github/workflows/ci.yml`) собирает с `RUSTFLAGS=-D warnings` и запускает `cargo fmt --all --check`, `cargo clippy --all-targets --locked`, `cargo test --locked`: любое предупреждение или неформатированный код валит сборку.

## Окружение для сборки тестовых контрактов

- Solana CLI (Agave) 4.3.0, platform-tools v1.57. `build.sh` передаёт `--tools-version v1.57` явно: старые platform-tools не знают таргет `sbpfv3`. После сборки скрипт сверяет `e_flags` ELF с версией sBPF.
- Asm-программы собираются clang, ld.lld и rustc из уже установленных platform-tools (`PLATFORM_TOOLS`, по умолчанию `~/.cache/solana/v1.57/platform-tools`; ставит их первый `cargo build-sbf`), спецификацию таргета разбирает `python3`.
- Anchor CLI для сборки не нужен (`anchor-basic` собирается `cargo build-sbf`). `avm install`/`avm use` может переключить Solana на 3.1.10 — вернуть: `agave-install init 4.3.0`.

## Язык

Документация и сообщения коммитов — на русском, комментарии в коде — на английском.

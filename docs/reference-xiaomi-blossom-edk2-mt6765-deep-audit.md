# Углублённый аудит xiaomi-blossom-dev/edk2-mt6765

Дата аудита: 2027-01-02  
Репозиторий: https://github.com/xiaomi-blossom-dev/edk2-mt6765  
Ветка: `master`  
Проверенный HEAD: `debee5b0ff6f504ff2264cee980f95c5293b4fa6`

Это статический аудит исходников и конфигурации. Сборка, CI и запуск на устройстве в рамках этого аудита не выполнялись.

## 1. Что реально собирается

Активный профиль `MT6765Pkg/Devices/roo.dsc` включает общий `MT6765Pkg.dsc`, затем задаёт параметры памяти, стека, UEFI pool и framebuffer. Build script собирает AARCH64/GCC5 DEBUG, соединяет BootShim с `MT6765PKG_UEFI.fd`, gzip-сжимает результат и формирует Android boot image с DTB из `blobs/dtb`.

В FDF присутствуют:
- стандартные ArmGicDxe и TimerDxe;
- USB bus и USB Mass Storage;
- DiskIo, PartitionDxe и FAT;
- Fastboot USB transport/application;
- SimpleFbDxe, LogoDxe;
- ACPI tables и UEFI Shell.

**MSDC/eMMC host controller в FDF отсутствует.** Наличие DiskIo/PartitionDxe/FAT и USB Mass Storage не означает поддержку встроенного eMMC. Это отдельный host controller + EFI_BLOCK_IO_MEDIA/EFI_BLOCK_IO_PROTOCOL. Для Redmi 9A этот репозиторий не является готовым решением MSDC1.

## 2. Memory map и MMU — критические дефекты

В `DeviceMemoryMap.h` указаны:
- HLOS 1: `0x40C50000 + 0x0F3B0000`, конечный адрес `0x50000000`;
- ATF Reserved: `0x47D80000 + 0x00050000`.

ATF Reserved полностью лежит внутри HLOS 1. Оба диапазона проходят через `AddHob()`, после чего оба также добавляются в таблицу MMU. Это конфликт не только меток, но и типов ресурсов/памяти: один диапазон описан как conventional system memory, другой — как reserved memory. Такую карту переносить нельзя.

Дополнительные замечания:
- PCD SystemMemoryBase/Size в `roo.dsc` задаёт единый span `0x40000000 + 0xC0000000`, но реальная таблица дескрипторов не описывает весь span единым непрерывным доступным RAM.
- В карте есть отдельные reserved области TEE, display, SSPM, SCP. Их адреса нельзя считать универсальными для всех MT6765 устройств.
- В таблице не видно runtime-сверки с переданным FDT/DTB или DTBO.

В `MemoryInitPeiLib.c` `InitMmu()` имеет тип VOID. Если `ArmConfigureMmu()` возвращает ошибку, код только пишет DEBUG-сообщение. Затем `MemoryPeim()` возвращает `EFI_SUCCESS`. Проверка статуса в PrePi поэтому не может поймать именно ошибку ArmConfigureMmu. Это fail-open поведение и серьёзный дефект ранней инициализации.

## 3. Ранняя загрузка и CPU topology

`PrePi.c` выполняет раннюю инициализацию, создаёт HOB list и вызывает MemoryPeim. Но корректность HOB зависит от конфликтующей статической карты выше.

В `MT6765PkgLib/MT6765Pkg.c` активен только один элемент `mHiKey960InfoTable`; остальные CPU закомментированы. В MADT также активен только один GICC. Следовательно, это однопроцессорная конфигурация на уровне опубликованной платформенной информации, а не реализация SMP для восьмиядерного MT6765.

В `ModuleEntryPoint.S` CPU index вычисляется из MPIDR с предположением о cluster/core encoding, но фактическая таблица MP advertises только один core. Не переносить этот код как готовую схему запуска вторичных ядер Redmi 9A.

## 4. GIC и Timer ACPI

MADT формируется как GICv3:
- Distributor берётся из PCD;
- Redistributor берётся из PCD;
- GIC version в GIC Distributor structure задана как 3;
- GICR DiscoveryRangeLength в таблице жёстко задана как `0x00100000`.

Последнее значение требует сверки с DTB: в ранее изученном Linux DT для Redmi 9A GICR range был `0x200000`. Не считать 1 MiB правильным размером для Redmi 9A.

В активной ветке MADT один GICC с MPIDR `GET_MPID(0,0)`; остальные записи закомментированы. PCD GIC interface base также нельзя автоматически трактовать как физический CPU interface для GICv3: нужно сверять с EDK2 ArmGicDxe и DTB.

GTDT использует PCD для secure/non-secure/virtual/hypervisor timer IRQ, но сама таблица не подтверждает реальную частоту Generic Timer. Частота 13 MHz должна быть подтверждена источником платформы/DTB и способом программирования CNTFRQ, а не выводиться из наличия GTDT.

## 5. ACPI не является моделью Redmi 9A

`Dsdt.asl` объявляет OEM ID/Table ID `ARMLTD / ARM-JUNO`, содержит Juno-подобную CPU/cluster структуру, большую часть power-management описаний выключает через `#if 0`. Это не ACPI описание Redmi 9A.

`AcpiTables.inf` подключает DSDT, DBG2, FADT, GTDT и MADT. SPCR закомментирован. SSDT для PCI root также исключён. FADT содержит HW_REDUCED_ACPI и PSCI-compliant flags, но это само по себе не доказывает, что все необходимые для Windows платформенные методы реализованы.

Для Windows-порта потребуется собственная согласованная ACPI модель: CPU topology, interrupt controller, timer, UART/debug, GPIO/EINT, storage, SPI/touch и power/PMIC — только в той мере, в какой устройства реально будут доступны Windows. Не копировать Juno DSDT.

## 6. Framebuffer и GOP

Профиль `roo.dsc` задаёт framebuffer:
- base `0x7C2D4800`;
- width/height 720×1440;
- visible width/height 720×1440;
- 32 bpp.

SimpleFbDxe вычисляет stride как width × 4, считает размер буфера как stride × height, объявляет PixelRedGreenBlueReserved8BitPerColor и очищает этот диапазон. Он не читает stride/format из DTB и не инициализирует MediaTek display pipeline. README прямо сообщает, что SimpleFbDxe сломан на MTK framebuffer. Следовательно, PCD параметры не являются доказательством корректного GOP.

## 7. Build/CI и качество интеграции

Build script:
1. запускает сборку BootShim;
2. вызывает EDK2 build с профилем roo.dsc;
3. склеивает BootShim и FD;
4. gzip-сжимает UEFI payload;
5. вызывает mkbootimg с DTB из blobs.

Это подтверждает предполагаемый формат артефакта, но не гарантирует, что DTB соответствует конкретному Redmi 9A, что MMU корректен или что eMMC будет доступен.

В FDF присутствует USB Mass Storage, но нет MSDC/eMMC driver. Также в проекте нет отдельного драйвера MediaTek MSDC host controller.

## 8. Что применимо к Redmi 9A

Можно использовать как ориентир:
- общую организацию EDK2 платформенного пакета;
- схему BootShim + UEFI FD + Android boot image как пример загрузочного контейнера;
- включение стандартных ArmGicDxe и TimerDxe, если PCD/ACPI будут правильно подтверждены;
- структуру FV/FDF и стандартные USB/FAT компоненты как основу.

Нельзя переносить без переработки:
- DeviceMemoryMap.h и логику HOB/MMU;
- GICR length и CPU topology;
- Juno DSDT/MADT шаблон;
- framebuffer base/stride/format;
- предположения о загрузочной цепочке и BootShim адресах;
- любые device-specific PCD.

## 9. Сопоставление с текущим Redmi9A-Windows

В текущем проекте уже есть более строгие заготовки, которых в рассмотренном порте нет:
- DandelionMemoryMapCore + PEI validation;
- тесты memory map и platform audit;
- отдельные GIC/Timer audit DXE;
- SPI3 clock/DMA/FIFO core libraries и unit/integration tests;
- NVT touch core и GPIO/EINT platform work.

Это не означает, что соответствующие устройства уже полностью работают на железе. В частности, SPI3 host controller и MSDC1 host controller остаются отдельными задачами; арифметические/core tests не доказывают MMIO/DMA/IRQ работу.

## Итог

`xiaomi-blossom-dev/edk2-mt6765` полезен как промежуточный EDK2 порт для изучения структуры и загрузочной упаковки. Но его memory map содержит пересечение, ошибка MMU теряется, SMP отключён, ACPI основан на Juno, framebuffer известен как проблемный, а MSDC/eMMC драйвера в FDF нет.

Для Redmi 9A правильнее использовать его как справочник по структуре проекта, а не как базу для копирования платформенной конфигурации. Приоритет — сохранять текущую DTB/FDT-проверку, исправить MMU fail-open в собственном коде и двигаться к подтверждённым устройственным драйверам.

## Источники

- `MT6765Pkg/Devices/roo.dsc`
- `MT6765Pkg/Include/Configuration/DeviceMemoryMap.h`
- `MT6765Pkg/Library/MemoryInitPeiLib/MemoryInitPeiLib.c`
- `MT6765Pkg/PrePi/PrePi.c`
- `MT6765Pkg/Library/MT6765PkgLib/MT6765Pkg.c`
- `MT6765Pkg/AcpiTables/Madt.aslc`
- `MT6765Pkg/AcpiTables/Gtdt.aslc`
- `MT6765Pkg/AcpiTables/Dsdt.asl`
- `MT6765Pkg/AcpiTables/AcpiTables.inf`
- `MT6765Pkg/Drivers/SimpleFbDxe/SimpleFbDxe.c`
- `MT6765Pkg/MT6765Pkg.fdf`
- `build.sh`, `BootShim/BootShim.S`, `README.md`

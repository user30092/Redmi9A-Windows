CROSS_COMPILE ?= aarch64-linux-gnu-
CC             := $(CROSS_COMPILE)gcc
OBJCOPY        := $(CROSS_COMPILE)objcopy
NM             := $(CROSS_COMPILE)nm

BUILD_DIR ?= build
UEFI_BASE ?=
UEFI_SIZE ?=
FB_BASE ?=

ifeq ($(strip $(UEFI_BASE)),)
$(error UEFI_BASE is required; do not assume the reference device address)
endif
ifeq ($(strip $(UEFI_SIZE)),)
$(error UEFI_SIZE is required; specify the exact firmware-volume size)
endif
ifeq ($(strip $(FB_BASE)),)
$(error FB_BASE is required; specify the verified framebuffer address)
endif

ELF := $(BUILD_DIR)/BootShim.elf
BIN := $(BUILD_DIR)/BootShim.bin
OFFSET := $(BUILD_DIR)/payload-offset.txt

.PHONY: all clean
all: $(BIN) $(OFFSET)

$(BUILD_DIR):
	mkdir -p $@

$(ELF): BootShim.S | $(BUILD_DIR)
	$(CC) -c -x assembler-with-cpp -nostdlib -ffreestanding \
		-fno-pic -fno-pie -DUEFI_BASE=$(UEFI_BASE) -DUEFI_SIZE=$(UEFI_SIZE) \
		-DFB_BASE=$(FB_BASE) $< -o $@

$(BIN): $(ELF)
	$(OBJCOPY) -O binary --only-section=.text $< $@

$(OFFSET): $(ELF)
	$(NM) -n $< | awk '$$3 == "_Payload" { print "0x" $$1; found=1 } END { if (!found) exit 1 }' > $@

clean:
	rm -rf $(BUILD_DIR)

# Layout and ARM flags adapted from devkitPro/3ds-examples templates/application.
.SUFFIXES:
.DELETE_ON_ERROR:
.DEFAULT_GOAL := all

ifeq ($(strip $(DEVKITARM)),)
$(error Set DEVKITARM to the devkitARM installation directory)
endif

SMOKE_MAKEFILE := $(abspath $(firstword $(MAKEFILE_LIST)))
include $(DEVKITARM)/3ds_rules

TARGET := cvstodia-m0
BUILD := .smoke-objects
APP_TITLE := Cvstodia3DS M0
APP_DESCRIPTION := Dual-screen homebrew smoke test
APP_AUTHOR := Cvstodia3DS

ARCH := -march=armv6k -mtune=mpcore -mfloat-abi=hard -mtp=soft
CFLAGS := -g -Wall -Wextra -O2 -mword-relocations -ffunction-sections $(ARCH) $(INCLUDE) -D__3DS__
LDFLAGS = -specs=3dsx.specs -g $(ARCH) -Wl,-Map,$(notdir $*.map)
LIBS := -lcitro2d -lcitro3d -lctru -lm

.PHONY: all

ifeq ($(SMOKE_BUILD_INNER),)
export TOPDIR := $(CURDIR)
export OUTPUT := $(CURDIR)/$(TARGET)
export DEPSDIR := $(CURDIR)/$(BUILD)
export VPATH := $(dir $(SMOKE_MAKEFILE))source
export INCLUDE := -I$(CTRULIB)/include
export LIBPATHS := -L$(CTRULIB)/lib
export LD := $(CC)
export OFILES := main.o
export _3DSXFLAGS := --smdh=$(OUTPUT).smdh

all:
	@mkdir -p $(BUILD)
	@$(MAKE) --no-print-directory -C $(BUILD) -f $(SMOKE_MAKEFILE) SMOKE_BUILD_INNER=1
else
all: $(OUTPUT).3dsx
$(OUTPUT).3dsx: $(OUTPUT).elf $(OUTPUT).smdh
$(OUTPUT).elf: $(OFILES)
$(OFILES) $(OUTPUT).elf: $(SMOKE_MAKEFILE)

-include $(DEPSDIR)/main.d
endif

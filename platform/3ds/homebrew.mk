# Layout and ARM flags adapted from devkitPro/3ds-examples templates/application.
.SUFFIXES:
.DELETE_ON_ERROR:
.DEFAULT_GOAL := all

ifeq ($(strip $(DEVKITARM)),)
$(error Set DEVKITARM to the devkitARM installation directory)
endif

APP_MAKEFILE := $(abspath $(firstword $(MAKEFILE_LIST)))
HOME_BREW_RULES := $(abspath $(lastword $(MAKEFILE_LIST)))
include $(DEVKITARM)/3ds_rules

APP_AUTHOR := Cvstodia3DS
ARCH := -march=armv6k -mtune=mpcore -mfloat-abi=hard -mtp=soft
CFLAGS := -g -Wall -Wextra -O2 -mword-relocations -ffunction-sections $(ARCH) $(INCLUDE) -D__3DS__ $(APP_CFLAGS)
LDFLAGS = -specs=3dsx.specs -g $(ARCH) -Wl,-Map,$(notdir $*.map)
LIBS := -lcitro2d -lcitro3d -lctru -lm

.PHONY: all

ifeq ($(HOMEBREW_BUILD_INNER),)
export TOPDIR := $(CURDIR)
export OUTPUT := $(CURDIR)/$(TARGET)
export DEPSDIR := $(CURDIR)/$(BUILD)
export VPATH := $(APP_SOURCES)
export INCLUDE := -I$(CTRULIB)/include $(addprefix -I,$(APP_INCLUDES))
export LIBPATHS := -L$(CTRULIB)/lib
export LD := $(CC)
export OFILES := $(APP_OBJECTS)
export _3DSXFLAGS := --smdh=$(OUTPUT).smdh

all:
	@mkdir -p $(BUILD)
	@$(MAKE) --no-print-directory -C $(BUILD) -f $(APP_MAKEFILE) HOMEBREW_BUILD_INNER=1
else
all: $(OUTPUT).3dsx
$(OUTPUT).3dsx: $(OUTPUT).elf $(OUTPUT).smdh
$(OUTPUT).elf: $(OFILES)
$(OFILES) $(OUTPUT).elf: $(APP_MAKEFILE) $(HOME_BREW_RULES)

-include $(OFILES:%.o=$(DEPSDIR)/%.d)
endif

APP_DIR := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))
ENGINE_DIR := $(abspath $(APP_DIR)../../../engine)
TARGET := cvstodia-m7
BUILD := .m7-objects
APP_TITLE := Cvstodia3DS M7
APP_DESCRIPTION := Local room and independent combat atlases
APP_SOURCES := $(ENGINE_DIR) $(abspath $(APP_DIR)..)
APP_INCLUDES := $(ENGINE_DIR) $(abspath $(APP_DIR)..)
APP_OBJECTS := movement_demo.o actor_atlas.o encounter.o combat.o cvan.o cvco.o cvly.o cvsm.o movement.o player_animation.o room_view.o
APP_CFLAGS := -DCVSTODIA_COMBAT_DEMO -DCVSTODIA_M7_DEMO

include $(APP_DIR)../homebrew.mk

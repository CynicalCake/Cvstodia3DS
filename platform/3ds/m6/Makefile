APP_DIR := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))
ENGINE_DIR := $(abspath $(APP_DIR)../../../engine)
TARGET := cvstodia-m6
BUILD := .m6-objects
APP_TITLE := Cvstodia3DS M6
APP_DESCRIPTION := Cloister and vestibule gameplay test
APP_SOURCES := $(ENGINE_DIR) $(abspath $(APP_DIR)..)
APP_INCLUDES := $(ENGINE_DIR) $(abspath $(APP_DIR)..)
APP_OBJECTS := movement_demo.o actor_atlas.o m6.o combat.o cvan.o cvco.o cvly.o cvsm.o movement.o player_animation.o room_view.o
APP_CFLAGS := -DCVSTODIA_COMBAT_DEMO -DCVSTODIA_M6_DEMO

include $(APP_DIR)../homebrew.mk

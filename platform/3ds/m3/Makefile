APP_DIR := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))
ENGINE_DIR := $(abspath $(APP_DIR)../../../engine)
TARGET := cvstodia-m3
BUILD := .m3-objects
APP_TITLE := Cvstodia3DS M3
APP_DESCRIPTION := Movement and collision test
APP_SOURCES := $(ENGINE_DIR) $(abspath $(APP_DIR)..)
APP_INCLUDES := $(ENGINE_DIR) $(abspath $(APP_DIR)..)
APP_OBJECTS := movement_demo.o actor_atlas.o cvan.o cvco.o cvly.o cvsm.o movement.o player_animation.o room_view.o

include $(APP_DIR)../homebrew.mk

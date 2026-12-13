APP_DIR := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))
ENGINE_DIR := $(abspath $(APP_DIR)../../../engine)
TARGET := cvstodia-m8
BUILD := .m8-objects
APP_TITLE := Cvstodia3DS M8
APP_DESCRIPTION := Tres salas, combate e inventario
APP_SOURCES := $(APP_DIR) $(ENGINE_DIR) $(abspath $(APP_DIR)..)
APP_INCLUDES := $(APP_SOURCES)
APP_OBJECTS := m8_main.o m8_view.o actor_atlas.o room_view.o zone.o m8.o combat.o cvan.o cvco.o cvly.o movement.o player_animation.o

include $(APP_DIR)../homebrew.mk

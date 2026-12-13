APP_DIR := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))
ENGINE_DIR := $(abspath $(APP_DIR)../../../engine)
TARGET := cvstodia-m2
BUILD := .m2-objects
APP_TITLE := Cvstodia3DS M2
APP_DESCRIPTION := Room viewer
APP_SOURCES := $(APP_DIR)source $(ENGINE_DIR) $(abspath $(APP_DIR)..)
APP_INCLUDES := $(ENGINE_DIR) $(abspath $(APP_DIR)..)
APP_OBJECTS := main.o cvly.o room_view.o

include $(APP_DIR)../homebrew.mk

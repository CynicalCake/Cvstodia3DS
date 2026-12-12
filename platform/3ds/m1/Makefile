APP_DIR := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))
ENGINE_DIR := $(abspath $(APP_DIR)../../../engine)
TARGET := cvstodia-m1
BUILD := .m1-objects
APP_TITLE := Cvstodia3DS M1
APP_DESCRIPTION := Sprite and pivot test
APP_SOURCES := $(APP_DIR)source $(ENGINE_DIR)
APP_INCLUDES := $(ENGINE_DIR)
APP_OBJECTS := main.o cvsm.o

include $(APP_DIR)../homebrew.mk

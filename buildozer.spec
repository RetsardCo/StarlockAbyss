[app]

# Application title & fixed Android package identity (NEVER change domain/name so APK updates work in-place!)
title = Starlock Abyss
package.name = starlockabyss
package.domain = com.retsardco

# Source directory and packaging filters
source.dir = .
source.include_exts = py,png,jpg,ogg,json,ttf
source.exclude_dirs = tests, bin, .git, .github, docs, __pycache__, .buildozer, assets/bgm
source.exclude_patterns = save_data.json, *.pyc, *.pyo, *.wav, *.ico

# Version (numeric_version is auto-incremented by GitHub Actions for seamless in-place APK upgrades)
version = 2.6.0
android.numeric_version = 100

# Pure SDL2 Pygame + NumPy stack (ZERO moderngl dependency -> 100% Android 10+ compatible)
requirements = python3,pygame,numpy

# App icon
icon.filename = %(source.dir)s/assets/starlock_abyss_icon.png

# Landscape fullscreen on all Android phones & tablets
orientation = landscape
fullscreen = 1

# Android API 29+ (Android 10 and up) targeting API 34 (Android 14)
android.api = 34
android.minapi = 29
android.ndk = 25b
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
android.allow_backup = True
android.permissions = INTERNET, ACCESS_NETWORK_STATE, ACCESS_WIFI_STATE

# Python-for-Android SDL2 bootstrap
p4a.bootstrap = sdl2
p4a.branch = master

[buildozer]
log_level = 2
warn_on_root = 1

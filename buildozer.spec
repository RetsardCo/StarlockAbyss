[app]

# Application title & fixed Android package identity (NEVER change domain/name so APK updates work in-place!)
title = Starlock Abyss
package.name = starlockabyss
package.domain = com.retsardco

# Source directory and packaging filters
source.dir = .
source.include_exts = py,png,jpg,ogg,json,ttf
source.exclude_dirs = tests, bin, .git, .github, docs, __pycache__, .buildozer
source.exclude_patterns = save_data.json, *.pyc, *.pyo, *.wav, *.ico

# Version (numeric_version is auto-incremented by GitHub Actions for seamless in-place APK upgrades)
version = 2.6.0
android.numeric_version = 100

# Pure SDL2 Pygame + NumPy stack (ZERO moderngl dependency -> 100% Android 10+ compatible)
# pygame==2.1.3: last 2.1.x release whose pre-generated Cython 0.29.30 C sources support Python 3.11
# (pygame 2.1.0's Cython 0.29.24 C fails on Python 3.11+; 2.5+ hits the Android surface SIMD bug).
requirements = python3,pygame==2.1.3,numpy

# App icon
icon.filename = %(source.dir)s/assets/starlock_abyss_icon.png

# Landscape fullscreen on all Android phones & tablets
orientation = landscape
fullscreen = 1

# Android API 29+ (Android 10 and up) targeting API 34 (Android 14)
android.api = 34
android.minapi = 29
android.ndk = 28c
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
android.allow_backup = True
android.permissions = INTERNET, ACCESS_NETWORK_STATE, ACCESS_WIFI_STATE

# Python-for-Android SDL2 bootstrap
# Pinned to the last p4a master commit before the Python 3.14 upgrade: ships Python 3.11.5,
# NumPy 2.3.0 (Meson build, already verified on NDK 28c) and AGP 8.11 / Gradle 8.14.3.
p4a.bootstrap = sdl2
p4a.branch = master
p4a.commit = c02cf781a0d3d232eb4ffbeaf580cc82cf2bd65f

[buildozer]
log_level = 2
warn_on_root = 1

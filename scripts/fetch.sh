#!/bin/sh
# Google's reader and checks, Abseil (to build it), the real files, and three newer Pythons. About 400 MB in data/.
set -e
mkdir -p data/google data/absl data/real
get() { curl -sSfL -m 100 -A crawlrules-research/0.1 -o "$1" "$2"; sleep 1; }
for f in robots_test.cc robots.cc robots.h LICENSE; do get data/google/$f https://raw.githubusercontent.com/google/robotstxt/master/$f; done
get data/absl.tgz https://codeload.github.com/abseil/abseil-cpp/tar.gz/refs/tags/20240116.2
tar xzf data/absl.tgz -C data/absl --strip-components=1
for v in 7.0 8.0.0 9.0.0 10.0.0 11.0.0; do get data/real/drupal-$v.txt https://raw.githubusercontent.com/drupal/drupal/$v/robots.txt; done
[ -d data/real/ai ] || git clone -q https://github.com/ai-robots-txt/ai.robots.txt data/real/ai
UV_PYTHON_INSTALL_DIR=$PWD/data/python uv python install -q --no-bin 3.13.16 3.14.8 3.15.0
sh scripts/build_google.sh

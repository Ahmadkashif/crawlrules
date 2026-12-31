#!/bin/sh
# Builds Google's reader from its own source and Abseil, into data/google/run.
set -e
A=data/absl; G=data/google
g++ -O1 -std=c++17 -I$A -I$G -o $G/run scripts/google.cc $G/robots.cc $(ls $A/absl/strings/*.cc $A/absl/strings/internal/*.cc $A/absl/base/internal/*.cc $A/absl/numeric/*.cc | grep -vE 'test|benchmark|cord|/str_format|/bin/') $A/absl/base/log_severity.cc -lpthread

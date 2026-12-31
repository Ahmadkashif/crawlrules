// Runs Google's own reader over many cases. Input: repeated "<len> <len> <len>\n" and the three strings
// (file, robot, address). Output: one line each, "1 7" for allowed, decided by line 7.
#include <cstdio>
#include <iostream>
#include <string>
#include "robots.h"
int main() {
  size_t a, b, c;
  while (std::cin >> a >> b >> c) {
    std::cin.get();
    std::string f(a, 0), u(b, 0), p(c, 0);
    std::cin.read(&f[0], a); std::cin.read(&u[0], b); std::cin.read(&p[0], c);
    googlebot::RobotsMatcher m;
    bool ok = m.OneAgentAllowedByRobots(f, u, p);
    printf("%d %d\n", ok, m.matching_line());
  }
}

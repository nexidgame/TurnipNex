#!/usr/bin/env python3
# Subject: [PATCH] tu/z: turn the BGRA8 colour swap off by default inside Winlator
"""Turnip-Z port: keep TU_Z_BGRA_SWAP on by default (Eden, other emulators) but
turn it off by default when the driver runs inside Winlator, where the swap
from 09-tu-z-bgra-swap.py / 11-tu-z-bgra-companion.py gives a blue picture.

Runs after 09 and 11. It only changes the default of the TU_Z_BGRA_SWAP option
that those patches added, in every file that has it. Nothing else is touched.

Winlator is detected once, from /proc/self/cmdline and /proc/self/maps: any
line that contains "winlator", "/files/imagefs" or "/files/rootfs" counts.
TU_Z_BGRA_SWAP in the environment still overrides the default either way.

Run from the Mesa source root. Each file is changed completely or not at all.
"""
import sys

NAME = "12-tu-z-bgra-winlator-off.py"
MARKER = "tu_z_is_winlator"
FILES = [
    "src/freedreno/fdl/fd6_format_table.c",
    "src/freedreno/vulkan/tu_pipeline.cc",
    "src/freedreno/vulkan/tu_clear_blit.cc",
]
OLD = 'DEBUG_GET_ONCE_BOOL_OPTION(tu_z_bgra_swap, "TU_Z_BGRA_SWAP", true)\n'
NEW_OPT = ('DEBUG_GET_ONCE_BOOL_OPTION(tu_z_bgra_swap, "TU_Z_BGRA_SWAP", '
           '!tu_z_is_winlator())\n')

HELPER = r'''#include <stdio.h>
#include <string.h>
#include <stdbool.h>

/* TurnipNex: true when the driver runs inside Winlator (or a Winlator mod).
 * Checked once: the process command line and the mapped files are searched
 * for Winlator names. TU_Z_BGRA_SWAP in the environment still overrides it.
 */
static inline bool
tu_z_is_winlator(void)
{
#ifdef __ANDROID__
   static const char *const files[] = { "/proc/self/cmdline", "/proc/self/maps" };
   static const char *const marks[] = { "winlator", "/files/imagefs", "/files/rootfs" };
   char line[512];

   for (unsigned f = 0; f < 2; f++) {
      FILE *fp = fopen(files[f], "r");
      if (!fp)
         continue;
      while (fgets(line, sizeof(line), fp)) {
         for (unsigned m = 0; m < 3; m++) {
            if (strstr(line, marks[m])) {
               fclose(fp);
               return true;
            }
         }
      }
      fclose(fp);
   }
#endif
   return false;
}

'''


def main():
    todo = {}
    for path in FILES:
        try:
            s = open(path, encoding="utf-8").read()
        except OSError:
            continue
        if MARKER in s:
            print(f"{NAME}: already applied")
            return 0
        n = s.count(OLD)
        if n == 1:
            todo[path] = s
        elif n > 1:
            print(f"{NAME}: WARNING option line matched {n}x in {path}; patch skipped")
            return 0
    if not todo:
        print(f"{NAME}: WARNING TU_Z_BGRA_SWAP option not found (09/11 missing or "
              f"changed upstream); patch skipped")
        return 0
    for path, s in todo.items():
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(s.replace(OLD, HELPER + NEW_OPT))
    print(f"{NAME}: applied (TU_Z_BGRA_SWAP default off inside Winlator, "
          f"{len(todo)} file(s))")
    return 0


if __name__ == "__main__":
    sys.exit(main())

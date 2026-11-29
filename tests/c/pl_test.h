#ifndef PL_TEST_H
#define PL_TEST_H
#include <stdio.h>
static int pl_t_fail = 0, pl_t_n = 0;
#define CHECK(c) do { pl_t_n++; if (!(c)) { pl_t_fail++; printf("  FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); } } while (0)
static int pl_test_report(const char *name) {
  printf("%s: %d checks, %d failed\n", name, pl_t_n, pl_t_fail);
  return pl_t_fail ? 1 : 0;
}
#endif

#ifndef BENCH_COMMON_H
#define BENCH_COMMON_H

#include "GraphBLAS.h"

// Both benchmarks use the same input loader, timing and memory measurements.
// A baseline callback returns the time of the first (unfiltered) Kronecker.
// The optimized callback has no separate filtering phase.
typedef GrB_Info (*kron_function)(GrB_Matrix C, GrB_Matrix A, GrB_Matrix B,
                                 GrB_Scalar zero, double start,
                                 double *kron_seconds);

double monotonic_seconds(void);
int run_benchmark(int argc, char **argv, kron_function compute, bool separate_select);

#endif

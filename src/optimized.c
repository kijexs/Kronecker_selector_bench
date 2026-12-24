#include "common.h"

static GrB_Info compute(GrB_Matrix C, GrB_Matrix A, GrB_Matrix B,
                        GrB_Scalar zero, double start, double *kron_seconds)
{
    (void) start;
    (void) kron_seconds;
    return GrB_kronecker_sel(C, NULL, NULL, GrB_EQ_FP64, A, B, NULL,
                            GrB_VALUENE_BOOL, zero);
}

int main(int argc, char **argv)
{
    return run_benchmark(argc, argv, compute, false);
}

#include "common.h"

static GrB_Info compute(GrB_Matrix C, GrB_Matrix A, GrB_Matrix B,
                        GrB_Scalar zero, double start, double *kron_seconds)
{
    GrB_Info info = GrB_kronecker(C, NULL, NULL, GrB_EQ_FP64, A, B, NULL);
    if (info != GrB_SUCCESS) return info;
    info = GrB_Matrix_wait(C, GrB_MATERIALIZE);
    if (info != GrB_SUCCESS) return info;
    *kron_seconds = monotonic_seconds() - start;
    return GrB_Matrix_select_Scalar(C, NULL, NULL, GrB_VALUENE_BOOL, C, zero, NULL);
}

int main(int argc, char **argv)
{
    return run_benchmark(argc, argv, compute, true);
}

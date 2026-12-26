# Kronecker product with a selector

Произведение Кронекера используется в алгоритмах контекстно-свободной достижимости (CFPQ), применяемых, в частности, для статического анализа программ. При вычислении пересечения графа и рекурсивного автомата многие элементы произведения отбрасываются. Интеграция селектора позволяет не выделять память под эти элементы результата.

## Эксперимент

На матрицах из CFPQ для графов `avrora`, `eclipse`, `luindex`, `lusearch` и `sunflow` сравниваются:

- стандартный `GrB_kronecker` с последующим `GrB_select`;
- модифицированный `GrB_kronecker_sel`.

Обе реализации используют `GrB_EQ_FP64` и сохраняют только истинные значения. Измеряется суммарное время вычисления и фильтрации, а также пиковый RSS. Для каждой пары матриц выполняются два прогрева и 40 замеров с JIT и без JIT. Время загрузки матриц не учитывается.

## Результаты

- [Ускорение и сокращение памяти (JIT)](results/run_1/plots/jit/03_ratios.pdf)
- [Ускорение и сокращение памяти (без JIT)](results/run_1/plots/generic/03_ratios.pdf)
- [Влияние JIT](results/run_1/plots/06_jit_comparison.pdf)

## Запуск

```bash
git clone --recurse-submodules https://github.com/kijexs/Kronecker_selector_bench.git
cd Kronecker_selector_bench
```

Скачайте [входные матрицы и метаданные](https://drive.google.com/drive/folders/1fwZii07506EdDsPOFHTnGAnWYzvmJlG2) в `kron_mat/`. Требуются Linux, GCC, CMake, Ninja, Make и Python 3 с venv.

```bash
make
```

Исходные замеры и графики сохраняются в `results/run_N/`. Для повторного построения графиков: `make plot RUN_DIR=results/run_1`.

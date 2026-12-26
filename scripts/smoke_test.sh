#!/usr/bin/env bash
# Smoke test: everything that the tools installed on this machine can run.
#   python tests -> HLS C simulation (g++) -> Verilog simulation (Icarus) -> lint and random test (Verilator)
#   -> netlists (Yosys) -> demos -> model files (ONNX, HDF5) -> results page (Node) -> MATLAB/Octave
# Missing tools are reported and skipped; any failing check makes the script fail.
#
#   ./scripts/smoke_test.sh           # all of it, some minutes
#   ./scripts/smoke_test.sh quick     # less than a minute: main tests, three vector sets, one netlist, one demo
set -u
cd "$(dirname "$0")/.."
PY=${PYTHON:-python3}
quick=${1:-}
pass=(); fail=(); skip=()

run() {   # name, command...
    local name=$1; shift
    echo "=== $name"
    "$@"
    case $? in
        0) pass+=("$name") ;;
        77) skip+=("$name") ;;
        *) fail+=("$name") ;;
    esac
}
have() { command -v "$1" >/dev/null; }

if [ "$quick" = quick ]; then
    run "python: models, schedule, trace" "$PY" -m pytest -q python/tests/test_processor.py python/tests/test_schedule.py python/tests/test_trace.py -k "not up_to_date"
else
    run "python: all tests" "$PY" -m pytest -q python/tests
fi
if have "${CXX:-g++}"; then
    run "hls: C simulation of every vector set" "$PY" scripts/run_hls_csim.py
else
    skip+=("hls: no C++ compiler")
fi
if have iverilog; then
    if [ "$quick" = quick ]; then
        run "rtl: three vector sets in Icarus Verilog" "$PY" scripts/run_rtl.py --variant compact,banks --only dct8_t1_w14,dct8_t1_w8ss,dct2d_t1_w10
    else
        run "rtl: every vector set in Icarus Verilog, compact and multi-port memory" "$PY" scripts/run_rtl.py --variant compact,banks
    fi
else
    skip+=("rtl: Icarus Verilog is not installed")
fi
if have verilator; then
    run "rtl: lint of 20 configurations (Verilator)" "$PY" scripts/lint_rtl.py
    run "rtl: random blocks, gaps, pauses and resets, both memories side by side (Verilator)" "$PY" experiments/rtl_stress.py --quick
else
    skip+=("rtl: Verilator is not installed")
fi
if have yosys && have iverilog; then
    if [ "$quick" = quick ]; then
        run "netlist: one vector set through the synthesised circuit (Yosys)" "$PY" scripts/run_netlist.py --only dct8_t1_w14
    else
        run "netlist: every vector set through the synthesised circuit (Yosys)" "$PY" scripts/run_netlist.py
    fi
else
    skip+=("netlist: Yosys or Icarus Verilog is not installed")
fi
if [ "$quick" = quick ]; then
    run "demo: one block, clock by clock" "$PY" demo/01_one_block.py
else
    run "demos" "$PY" demo/run_all.py
fi
if "$PY" -c "import onnx, h5py" 2>/dev/null; then
    run "models: every vector set through the ONNX graphs, files up to date" "$PY" scripts/make_models.py --check
else
    skip+=("models: the packages onnx and h5py are not installed")
fi
if have node; then
    run "results page: checks in Node" node artifact/tests/selfcheck.js artifact/index.html
else
    skip+=("results page: Node is not installed")
fi
if [ "$quick" = quick ]; then
    :
elif have octave; then
    run "matlab: run_tests (Octave)" octave --no-gui --eval "addpath('matlab'); run_tests"
elif have matlab; then
    run "matlab: run_tests" matlab -batch "addpath('matlab'); run_tests"
else
    skip+=("matlab: neither Octave nor MATLAB is installed")
fi

echo
for s in "${pass[@]+"${pass[@]}"}"; do echo "PASS  $s"; done
for s in "${skip[@]+"${skip[@]}"}"; do echo "SKIP  $s"; done
for s in "${fail[@]+"${fail[@]}"}"; do echo "FAIL  $s"; done
[ ${#fail[@]} -eq 0 ]

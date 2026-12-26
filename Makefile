# Common tasks.  Python 3.9+ with the packages of python/pyproject.toml; other tools only where a target needs them.
PY ?= python3
export PYTHONPATH := $(CURDIR)/python

.PHONY: all test smoke python rtl lint netlist hls matlab demo experiments experiments-quick emit vectors figures animations films hero models models-check report artifact artifact-check check clean

all: test

test: python hls rtl matlab

smoke:                 ## everything the installed tools can run
	./scripts/smoke_test.sh

python:                ## models, schedule, trace, overflow checks; generated files, pictures and texts up to date
	$(PY) -m pytest -q python/tests

rtl:                   ## Icarus Verilog: every vector set, compact and multi-port memory, both adder styles
	$(PY) scripts/run_rtl.py

lint:                  ## Verilator: 20 configurations, warnings are errors
	$(PY) scripts/lint_rtl.py

netlist:               ## Yosys: every vector set through the synthesised netlist, both architectures
	$(PY) scripts/run_netlist.py --arch 1
	$(PY) scripts/run_netlist.py --arch 0

hls:                   ## C simulation of the HLS kernels with g++
	$(PY) scripts/run_hls_csim.py

matlab:                ## MATLAB/Octave model against the vectors
	octave --no-gui --eval "addpath('matlab'); run_tests"

demo:                  ## the self-checking demos, pictures in demo/out/
	$(PY) demo/run_all.py

experiments-quick:     ## short versions of the experiments, nothing is written
	$(PY) experiments/run_all.py --quick

experiments:           ## all experiments; rewrites experiments/results and docs/fpga.md
	$(PY) experiments/run_all.py
	$(PY) scripts/report_fpga.py

emit:                  ## regenerate the Verilog and HLS files that come from the schedule
	cd python && $(PY) -m dct8 emit

vectors:               ## regenerate the golden vectors
	cd python && $(PY) -m dct8 vectors

figures:               ## regenerate figures/ and its index
	$(PY) scripts/make_figures.py

animations:            ## animations/*.svg: memory, flow graph, 8 x 8 block and Artix-7, clock by clock
	$(PY) scripts/make_animations.py

films:                 ## the same as MP4 and GIF (rsvg-convert, ffmpeg; about fifteen minutes)
	$(PY) scripts/make_animations.py --film

hero:                  ## animations/05_photograph (Icarus Verilog) and the preview card figures/social_preview.png
	$(PY) scripts/make_hero.py

models:                ## ONNX graphs and the HDF5 file (models/)
	$(PY) scripts/make_models.py

models-check:          ## the model files equal a rebuild; every vector set through the graphs
	$(PY) scripts/make_models.py --check

report:                ## the generated chapters in docs/: results, clock_by_clock, fpga
	$(PY) scripts/report.py > docs/results.md
	$(PY) scripts/report_clock.py
	$(PY) scripts/report_fpga.py

artifact:              ## recompute the data of the results page (about 70 s), rebuild it, run its JavaScript checks
	$(PY) scripts/make_artifact.py
	node artifact/tests/selfcheck.js artifact/index.html

artifact-check:        ## fail if the committed data or page differ from a fresh run, run the JavaScript checks
	$(PY) scripts/make_artifact.py --check
	node artifact/tests/selfcheck.js artifact/index.html

check: artifact-check  ## compare every generated text and drawing with a fresh run
	$(PY) scripts/report.py | diff -q - docs/results.md
	$(PY) scripts/report_clock.py --check
	$(PY) scripts/report_fpga.py --check
	$(PY) scripts/make_animations.py --check

clean:
	rm -rf build demo/out python/.pytest_cache python/*.egg-info

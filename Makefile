.PHONY: test lint typecheck eval clean install tb-compile tb-run csim csynth csim_csynth cosim parse hls-clean

# --- Python tooling ---

test:
	python -m pytest tests/ -v

lint:
	python -m ruff check src/

typecheck:
	python -m mypy src/ --ignore-missing-imports

eval:
	python eval/score.py

install:
	pip install -e ".[dev]"

clean:
	rm -rf __pycache__ .mypy_cache .ruff_cache .pytest_cache
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	rm -f results/output.json

# --- HLS targets (Phase 4) ---

VITIS_HLS ?= vitis_hls
PROJ_NAME = aes_hls_prj
SOLUTION = solution1
TOP_FUNC = aes_encrypt_128
PART = xcu200-fsgd2104-2-e
CLOCK = 3.33
REPORT_XML = $(PROJ_NAME)/$(SOLUTION)/syn/report/$(TOP_FUNC)_csynth.xml

csim:
	HLS_CSIM=1 HLS_CSYNTH=0 HLS_COSIM=0 $(VITIS_HLS) -f hls/run_hls.tcl

csynth:
	HLS_CSIM=0 HLS_CSYNTH=1 HLS_COSIM=0 $(VITIS_HLS) -f hls/run_hls.tcl

csim_csynth:
	HLS_CSIM=1 HLS_CSYNTH=1 HLS_COSIM=0 $(VITIS_HLS) -f hls/run_hls.tcl

cosim:
	HLS_CSIM=0 HLS_CSYNTH=0 HLS_COSIM=1 $(VITIS_HLS) -f hls/run_hls.tcl

parse: $(REPORT_XML)
	python scripts/parse_report.py $(REPORT_XML)

tb-compile:
	g++ -std=c++14 -I./hls hls/tb_aes128.cpp hls/aes128.cpp -o tb_test

tb-run: tb-compile
	./tb_test

hls-clean:
	rm -rf $(PROJ_NAME) vitis_hls.log vivado_hls.log

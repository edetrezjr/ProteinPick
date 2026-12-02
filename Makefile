CXX = c++
CXXFLAGS = -std=c++17 -O2 -Wall -Wextra -Wpedantic -Wconversion -Wshadow
PYTHON = python3
CORE = src/food.cpp
APP = $(CORE) src/benchmark.cpp src/main.cpp

.PHONY: all run test benchmark prepare sanitize clean
all: build/proteinpick

build:
	mkdir -p build

build/proteinpick: $(APP) src/food.hpp src/benchmark.hpp | build
	$(CXX) $(CXXFLAGS) $(APP) -o $@

build/tests: tests/test_food.cpp $(CORE) src/food.hpp | build
	$(CXX) $(CXXFLAGS) -Isrc $(CORE) tests/test_food.cpp -o $@

run: all
	./build/proteinpick

test: all build/tests
	./build/tests
	$(PYTHON) -m unittest discover -s tests -p 'test_*.py' -v

benchmark: all
	$(PYTHON) scripts/benchmark.py --compiler "$(CXX)" --flags "$(CXXFLAGS)"

prepare:
	$(PYTHON) scripts/prepare_data.py --download

sanitize: | build
	$(CXX) -std=c++17 -O1 -g -Wall -Wextra -Wpedantic -fsanitize=address,undefined -fno-omit-frame-pointer -Isrc $(CORE) tests/test_food.cpp -o build/tests-sanitize
	./build/tests-sanitize

clean:
	rm -rf build

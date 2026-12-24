# Host tests for the fog horn controller (no Pico needed)
#   make            run all tests
#   make sanitize   with AddressSanitizer and UndefinedBehaviorSanitizer
#   make m32        as 32-bit code, like the RP2040 (needs gcc-multilib)
#   make coverage   line coverage report, fails below COVERAGE_MIN percent (needs gcovr)
#   make cppcheck   static analysis (needs cppcheck)
CC           ?= cc
CFLAGS       ?= -std=c99 -Wall -Wextra -Wpedantic -Wshadow -Wconversion -Werror -O2
EXTRA        ?=
COVERAGE_MIN ?= 90
SRC          := ../src
STUBS        := stubs

.PHONY: test sanitize m32 coverage cppcheck clean

test: test_sequencer test_app
	./test_sequencer
	./test_app

test_sequencer: test_sequencer.c $(SRC)/sequencer.c $(SRC)/sequencer.h
	$(CC) $(CFLAGS) $(EXTRA) -o $@ test_sequencer.c $(SRC)/sequencer.c

test_app: test_app.c $(SRC)/app.c $(SRC)/app.h $(SRC)/sequencer.c $(STUBS)/pico_stub.c
	$(CC) $(CFLAGS) $(EXTRA) -I$(STUBS) -o $@ test_app.c $(SRC)/app.c $(SRC)/sequencer.c $(STUBS)/pico_stub.c

sanitize: clean
	$(MAKE) test EXTRA="-g -O1 -fsanitize=address,undefined -fno-sanitize-recover=all"

m32: clean
	$(MAKE) test EXTRA="-m32"

coverage: clean
	$(MAKE) test CC=gcc EXTRA="-O0 --coverage"
	gcovr --root .. --filter '../src/' --fail-under-line $(COVERAGE_MIN) --print-summary .

cppcheck:
	cppcheck --std=c99 --enable=warning,style,performance,portability --error-exitcode=1 \
	  --inline-suppr --suppress=missingIncludeSystem -I$(SRC) -I$(STUBS) $(SRC) test_sequencer.c test_app.c

clean:
	rm -f test_sequencer test_app *.gcda *.gcno *.gcov

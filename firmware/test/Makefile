# Host unit tests for the sequencer (no Pico needed): make -C test
CC      ?= cc
CFLAGS  ?= -std=c99 -Wall -Wextra -Wpedantic -Werror -O2

.PHONY: test clean
test: test_sequencer
	./test_sequencer

test_sequencer: test_sequencer.c ../src/sequencer.c ../src/sequencer.h
	$(CC) $(CFLAGS) -o $@ test_sequencer.c ../src/sequencer.c

clean:
	rm -f test_sequencer

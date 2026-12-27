# Adding a chapter

1. **The experiment** goes in `lab/NAME.sh`. It clones its project at a fixed
   commit (`lab/common.sh`). Save what it prints as `lab/out/NAME.txt`, and add
   NAME to `LABS` in the `Makefile`. Do not edit output by hand, and keep out of
   it whatever differs from run to run, such as timings.
2. **The page** goes in `doc/NAME.md`, with an entry in `doc/SUMMARY.md`. It says
   what question is asked, and has the headings "The experiment", "What it still
   misses" and "Change one thing".
3. `make test` and `make outputs` pass.

State only what the output shows. If a technique found nothing, say so.

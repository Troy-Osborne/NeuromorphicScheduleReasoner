# Continuous symbolic experiments

From the repository root, initialize a local SQLite file and start a worker with Python 3.10 or later.

    python -m modal.experiment_stream lab.db init real complex quaternion.multiply text bits graph --shuffle --seed 17
    python -m modal.experiment_stream lab.db run

In another terminal on the same machine, push a batch or inspect the stream.

    python -m modal.experiment_stream lab.db push quaternion.multiply real.inverse
    python -m modal.experiment_stream lab.db status
    python -m modal.experiment_stream lab.db counterexamples --limit 5
    python -m modal.experiment_stream lab.db latest
    python -m modal.experiment_stream lab.db model

New pushes run at the next case boundary. The latest push takes priority, and tasks within a push retain their order. The original mix refills on exhaustion. Omit --shuffle to preserve order, or repeat a selector to give it more turns. Each selector resumes its own input sequence. A family selector and its operation-specific selector can cover the same symbolic case; count distinct (task, case) pairs in the evidence for coverage.

Ctrl+C stops the worker. Restart with the same run command. One SQLite transaction records a case and removes the pending item together. Results stay in the results table. The default interval is one second; use e.g. run --limit 100 --interval 0 for a bounded batch. The database grows with each case. Start a new file after changing the evaluator source.

Numeric selectors cover real, complex, quaternion, octonion and sedenion coefficients in the recursive Cayley–Dickson basis. A family cycles through add, minus, difference (signed subtraction), multiply, negate, inverse and square. Append an operation to specialize, e.g. complex.square. The first pair is a basis probe, followed by diagonal enumeration of integer coefficient vectors. Results retain exact rational coordinates. The inverse is the conjugate divided by squared norm; zero produces an unknown comparison. A two-sided reciprocal does not imply arbitrary cancellation in sedenions.

Each case constructs a root with a closed compare relation to two successors. In each successor the proposition equals_reference compares its output with the reference output. Box checks every successor; diamond checks for a witness. Null represents unknown. For unary operations the swap changes the operand. The graph task reverses a directed edge, text round-trips UTF-8, and bits reverses a Boolean vector. model exports the latest frame for modal/modal_logic.pl and its evaluate/4 predicate. For example, query evaluate(Model,root,box(compare,atom(equals_reference)),Truth) with the exported term as Model.

These are local, non-neural reference measurements. The worker runs while its host process is alive. To inject work from another machine, run the push command on the worker host through your existing access to it. Sensor observations and actuator commands are future integrations.

The counterexamples command scans newest cases first and returns the full saved evidence for false box verdicts. Unknown outcomes are retained in the database and excluded from that query.
